"""Bounded, read-only LLDP-MIB walk through an authenticated SNMPv3 session.

Only actual LLDP advertisements are reported; no inferred topology links.
"""
from __future__ import annotations

import asyncio
from collections import defaultdict
import re
from time import monotonic
from typing import Any

# LLDP-MIB: remote entry index = timeMark.localPortNum.remoteIndex
REMOTE_BASE = "1.0.8802.1.1.2.1.4.1.1"
LOCAL_PORT_ID = "1.0.8802.1.1.2.1.3.7.1.3"
REMOTE_FIELDS = {
    4: "chassis_id_subtype",
    5: "chassis_id",
    6: "port_id_subtype",
    7: "port_id",
    8: "port_description",
    9: "system_name",
}
MAX_ROWS = 64  # Local port IDs only; remote limits count neighbors per column.
MAX_NEIGHBORS = 16
WALK_TIMEOUT = 10.0
_MAC_TEXT = re.compile(
    r"(?:[0-9a-f]{12}|0x[0-9a-f]{12}|"
    r"[0-9a-f]{2}(?::[0-9a-f]{2}){5}|"
    r"[0-9a-f]{2}(?:-[0-9a-f]{2}){5}|"
    r"[0-9a-f]{4}(?:\.[0-9a-f]{4}){2})", re.IGNORECASE,
)


class _IncompleteWalk(Exception):
    """The bounded walk cannot establish a complete neighbor snapshot."""


class _SnmpError(Exception):
    """A transport or SNMP protocol error, not an empty table."""


def _mac_id(value: Any) -> str | None:
    """Decode LLDP MAC identifiers before an OCTET STRING becomes text."""
    as_octets = getattr(value, "asOctets", None)
    if callable(as_octets):
        value = as_octets()
    if isinstance(value, bytes):
        if len(value) == 6:
            return ":".join(f"{part:02X}" for part in value)
        try:
            value = value.decode("ascii")
        except UnicodeDecodeError:
            return None
    if not isinstance(value, str):
        return None
    value = value.strip()
    if not _MAC_TEXT.fullmatch(value):
        return None
    compact = value.lower().removeprefix("0x").replace(":", "").replace("-", "").replace(".", "")
    return ":".join(compact[i:i + 2].upper() for i in range(0, 12, 2))


async def async_read_lldp(
    engine: Any, user: Any, target: Any,
    diagnostics: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    """Read only needed LLDP columns, keeping the original total deadline."""
    from pysnmp.hlapi.v3arch.asyncio import (
        ContextData, ObjectIdentity, ObjectType, walk_cmd,
    )
    try:
        from pysnmp.hlapi.v3arch.asyncio import bulk_walk_cmd
    except ImportError:
        bulk_walk_cmd = None

    started = monotonic()
    phase = "local_ports"
    phase_started = started
    prefer_bulk = bulk_walk_cmd is not None
    if diagnostics is not None:
        diagnostics.update(status="running", local_ports_status="not_started", remote_status="not_started")

    async def _walk(base: str, max_rows: int, *, bulk: bool) -> dict[str, Any]:
        args = (engine, user, target, ContextData())
        obj = ObjectType(ObjectIdentity(base))
        options = {"lexicographicMode": False, "lookupMib": False}
        if bulk:
            stream = bulk_walk_cmd(*args, 0, 12, obj, **options)
        else:
            stream = walk_cmd(*args, obj, **options)
        rows: dict[str, Any] = {}
        try:
            async for error, status, _, var_binds in stream:
                if error or status:
                    raise _SnmpError
                for oid, value in var_binds:
                    if type(value).__name__ == "EndOfMibView":
                        return rows
                    if type(value).__name__ in {"NoSuchObject", "NoSuchInstance"}:
                        raise _SnmpError
                    oid_text = str(oid).lstrip(".")
                    if not oid_text.startswith(base + "."):
                        return rows
                    index = oid_text[len(base) + 1:]
                    if index in rows or len(rows) >= max_rows:
                        raise _IncompleteWalk
                    rows[index] = value
        finally:
            await stream.aclose()
        return rows

    async def _column(base: str, max_rows: int) -> dict[str, Any]:
        nonlocal prefer_bulk
        if prefer_bulk:
            remaining = WALK_TIMEOUT - (monotonic() - started)
            if remaining <= 0:
                raise TimeoutError
            try:
                rows = await asyncio.wait_for(
                    _walk(base, max_rows, bulk=True),
                    timeout=min(2.0, remaining / 2),
                )
                if rows:
                    return rows
            except _IncompleteWalk:
                # The limit was reached; a second walk cannot fix truncation.
                raise
            except Exception:
                # A switch may not implement GETBULK correctly. Do not mix
                # partial bulk rows with GETNEXT or retry bulk on every column.
                prefer_bulk = False
            else:
                # An empty bulk response may indicate broken GETBULK support,
                # not an empty LLDP table. Confirm before removing old links.
                rows = await _walk(base, max_rows, bulk=False)
                if rows:
                    prefer_bulk = False
                return rows
        return await _walk(base, max_rows, bulk=False)

    async def _read() -> list[dict[str, str]]:
        local_ports: dict[str, str] = {}
        nonlocal phase, phase_started
        for index, value in (await _column(LOCAL_PORT_ID, MAX_ROWS)).items():
            if not index.isascii() or not index.isdecimal() or int(index) < 1:
                raise _IncompleteWalk
            local_ports[str(int(index))] = str(value)[:128]

        if diagnostics is not None:
            diagnostics["local_ports_status"] = "ok" if local_ports else "empty"
            diagnostics["local_ports_count"] = len(local_ports)
            diagnostics["local_ports_duration_ms"] = round((monotonic() - phase_started) * 1000)
        phase = "remote"
        phase_started = monotonic()
        # Keep the entire index until all columns have been read. Inconsistent
        # time marks must never join fields from different advertisements.
        remote: dict[tuple[int, int, int], dict[str, Any]] = defaultdict(dict)
        for column, field in REMOTE_FIELDS.items():
            for index, value in (await _column(f"{REMOTE_BASE}.{column}", MAX_NEIGHBORS)).items():
                parts = index.split(".")
                if len(parts) != 3 or not all(p.isascii() and p.isdecimal() for p in parts):
                    raise _IncompleteWalk
                time_mark, port, remote_index = map(int, parts)
                if port < 1 or remote_index < 1:
                    raise _IncompleteWalk
                key = (time_mark, port, remote_index)
                fields = remote[key]
                if field in fields:
                    raise _IncompleteWalk
                fields[field] = value
                if len(remote) > MAX_NEIGHBORS:
                    raise _IncompleteWalk

        if diagnostics is not None:
            diagnostics["remote_status"] = "ok" if remote else "empty"
            diagnostics["remote_rows_count"] = len(remote)
            diagnostics["remote_duration_ms"] = round((monotonic() - phase_started) * 1000)
        neighbors = []
        seen: set[tuple[int, int]] = set()
        for (_, port, remote_index), fields in sorted(
            remote.items(), key=lambda item: (item[0][1], item[0][2], item[0][0])
        ):
            if (port, remote_index) in seen:
                raise _IncompleteWalk
            seen.add((port, remote_index))
            subtype = str(fields.get("chassis_id_subtype", "")).strip()
            if subtype not in {"1", "2", "3", "4", "5", "6", "7"} or "chassis_id" not in fields:
                raise _IncompleteWalk
            if subtype == "4":
                chassis = _mac_id(fields["chassis_id"])
            else:
                chassis = str(fields["chassis_id"])[:256]
            if not chassis:
                raise _IncompleteWalk
            # A MAC-shaped textual ID with a different subtype is not a MAC
            # advertisement. The matcher still requires chassis subtype 4.
            fields["chassis_id_subtype"] = subtype
            fields["chassis_id"] = chassis
            if str(fields.get("port_id_subtype", "")).strip() == "3" and "port_id" in fields:
                port_mac = _mac_id(fields["port_id"])
                if port_mac is not None:
                    fields["port_id"] = port_mac
            neighbors.append({
                "local_port_number": str(port),
                "local_port_id": local_ports.get(str(port), ""),
                "remote_index": str(remote_index),
                **{field: str(value)[:256] for field, value in fields.items()},
            })
        return neighbors

    try:
        neighbors = await asyncio.wait_for(_read(), timeout=WALK_TIMEOUT)
        if diagnostics is not None:
            diagnostics["status"] = "ok" if neighbors else "empty"
        return neighbors
    except _IncompleteWalk:
        if diagnostics is not None:
            diagnostics["status"] = "incomplete"
            diagnostics["failed_phase"] = phase
            diagnostics[f"{phase}_status" if phase == "remote" else "local_ports_status"] = "incomplete"
        return []
    except TimeoutError:
        if diagnostics is not None:
            diagnostics["status"] = "timeout"
            diagnostics["failed_phase"] = phase
            diagnostics[f"{phase}_status" if phase == "remote" else "local_ports_status"] = "timeout"
        return []
    except Exception:
        if diagnostics is not None:
            diagnostics["status"] = "snmp_error"
            diagnostics["failed_phase"] = phase
            diagnostics[f"{phase}_status" if phase == "remote" else "local_ports_status"] = "snmp_error"
        return []
    finally:
        if diagnostics is not None:
            diagnostics["duration_ms"] = round((monotonic() - started) * 1000)
            if phase == "remote" and "remote_duration_ms" not in diagnostics:
                diagnostics["remote_duration_ms"] = round((monotonic() - phase_started) * 1000)
            elif phase == "local_ports" and "local_ports_duration_ms" not in diagnostics:
                diagnostics["local_ports_duration_ms"] = round((monotonic() - phase_started) * 1000)
