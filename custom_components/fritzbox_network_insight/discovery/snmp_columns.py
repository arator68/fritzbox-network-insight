"""Bounded read-only GETBULK column transport shared by SNMP readers."""
from __future__ import annotations

import asyncio
from time import monotonic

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


async def async_read_prefer_bulk(engine, user, target, base, *, timeout, max_rows, fallback):
    """Try bulk, then legacy GETNEXT within the original total time budget.

    The fallback keeps the caller's legacy limits and result semantics.
    Never combine partial bulk rows with another walk.
    """
    started = monotonic()
    rows, status = await async_read_bulk_column(
        engine, user, target, base, timeout=min(2.0, timeout / 2), max_rows=max_rows)
    if status == "ok":
        return [(str(oid).lstrip(".")[len(base) + 1:], str(value))
                for oid, value in rows], "ok"
    remaining = timeout - (monotonic() - started)
    if remaining <= 0:
        return None, "timeout"
    return await fallback(remaining)
