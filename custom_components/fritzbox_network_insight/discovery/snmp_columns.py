"""Bounded read-only GETBULK column transport shared by SNMP readers."""
from __future__ import annotations

import asyncio
from contextvars import ContextVar
from time import monotonic

COLUMN_STATS = ContextVar("snmp_column_stats", default=None)


def count_column_event(name):
    stats = COLUMN_STATS.get()
    if stats is not None:
        stats[name] = stats.get(name, 0) + 1

EXCEPTION_VALUES = {"NoSuchObject", "NoSuchInstance", "EndOfMibView"}


async def async_read_bulk_column(engine, user, target, base, *, timeout, max_rows):
    """Return original OID/value pairs only after a successful bounded walk."""
    async def read():
        from pysnmp.hlapi.v3arch.asyncio import (
            ContextData, ObjectIdentity, ObjectType, bulk_walk_cmd,
        )
        rows = []
        async for error, status, _, bindings in bulk_walk_cmd(
            engine, user, target, ContextData(), 0, 12,
            ObjectType(ObjectIdentity(base)), lexicographicMode=False,
            lookupMib=False,
        ):
            if error or status:
                return [], "snmp_error"
            for oid, value in bindings:
                if not str(oid).lstrip(".").startswith(base + "."):
                    return rows, "ok" if rows else "empty"
                if type(value).__name__ in EXCEPTION_VALUES:
                    continue
                rows.append((oid, value))
                if len(rows) > max_rows:
                    return [], "row_limit"
        return rows, "ok" if rows else "empty"

    try:
        return await asyncio.wait_for(read(), timeout)
    except TimeoutError:
        return [], "timeout"
    except Exception:
        return [], "snmp_error"


async def async_read_prefer_bulk(engine, user, target, base, *, timeout, max_rows, fallback, bulk_reader=None):
    """Try bulk, then legacy GETNEXT within the original total time budget.

    The fallback keeps the caller's legacy limits and result semantics.
    Never combine partial bulk rows with another walk.
    """
    started = monotonic()
    reader = bulk_reader or async_read_bulk_column
    rows, status = await reader(
        engine, user, target, base, timeout=min(2.0, timeout / 2), max_rows=max_rows)
    if status == "ok":
        return [(str(oid).lstrip(".")[len(base) + 1:], str(value))
                for oid, value in rows], "ok"
    remaining = timeout - (monotonic() - started)
    if remaining <= 0:
        return None, "timeout"
    count_column_event("topology_getnext_fallbacks")
    return await fallback(remaining)


# Only these tables have identical meanings in both consumers.
JOINT_COLUMNS = frozenset({
    "1.3.6.1.2.1.31.1.1.1.1", "1.3.6.1.2.1.31.1.1.1.15",
    "1.3.6.1.2.1.2.2.1.5", "1.3.6.1.2.1.2.2.1.8",
    "1.3.6.1.2.1.17.1.4.1.2",
})


class JointColumns:
    """Single-use, same-session reads; never persisted or shared across hosts."""

    def __init__(self):
        self._tasks = {}
        self.sample_times = {}
        self.reused = set()
        self.read_durations = {}
        self.read_results = {}

    async def read(self, engine, user, target, base, *, timeout, max_rows):
        if base not in JOINT_COLUMNS:
            return await async_read_bulk_column(
                engine, user, target, base, timeout=timeout, max_rows=max_rows)

        async def sample():
            before = monotonic()
            rows, status = await async_read_bulk_column(
                engine, user, target, base, timeout=1.5, max_rows=255)
            after = monotonic()
            self.read_durations[base] = round(after - before, 3)
            self.read_results[base] = status
            if status == "ok":
                self.sample_times[base] = (before + after) / 2
            return rows, status

        task = self._tasks.get(base)
        if task is None:
            task = self._tasks[base] = asyncio.create_task(sample())
        else:
            self.reused.add(base)
        rows, status = await asyncio.shield(task)
        if status == "ok" and len(rows) <= max_rows:
            return rows, status
        return [], status if status != "ok" else "row_limit"

    async def close(self):
        for task in self._tasks.values():
            if not task.done():
                task.cancel()
        await asyncio.gather(*self._tasks.values(), return_exceptions=True)
