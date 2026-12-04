"""Read-only, bounded BRIDGE-MIB forwarding database observations.

A learned MAC is reachable via a bridge port; it is NOT necessarily directly
attached. This module intentionally creates no topology edges.
"""
from __future__ import annotations

import asyncio
from time import monotonic
from typing import Any

Q_FDB_PORT = "1.3.6.1.2.1.17.7.1.2.2.1.2"
Q_FDB_STATUS = "1.3.6.1.2.1.17.7.1.2.2.1.3"
FDB_PORT = "1.3.6.1.2.1.17.4.3.1.2"
FDB_STATUS = "1.3.6.1.2.1.17.4.3.1.3"
BRIDGE_PORT_IFINDEX = "1.3.6.1.2.1.17.1.4.1.2"
IF_NAME = "1.3.6.1.2.1.31.1.1.1.1"
MAX_ROWS = 512
MAX_RESULTS = 128
READ_TIMEOUT = 3.0


def mac_from_oid_suffix(suffix: str) -> str | None:
    """FDB indices are six decimal octets, not textual MAC values."""
    parts = suffix.split(".")
    if len(parts) != 6 or not all(part.isdecimal() for part in parts):
        return None
    numbers = [int(part) for part in parts]
    if any(part > 255 for part in numbers):
        return None
    return ":".join(f"{part:02X}" for part in numbers)


def is_learned_status(value: str | None) -> bool:
    """Accept numeric or MIB-enumerated representations of learned(3)."""
    if value is None:
        return False
    normalized = str(value).strip().lower()
    return normalized in {"3", "learned", "learned(3)", "3(learned)"}


def status_summary(
    port_rows: list[tuple[str, str]],
    status_rows: list[tuple[str, str]],
) -> dict[str, int]:
    """Count filtering outcomes without exposing device MAC addresses."""
    statuses = dict(status_rows)
    summary = {"status_missing": 0, "status_learned": 0, "status_other": 0}
    if not status_rows:
        return summary
    for suffix, _ in port_rows:
        value = statuses.get(suffix)
        if value is None:
            summary["status_missing"] += 1
        elif is_learned_status(value):
            summary["status_learned"] += 1
        else:
            summary["status_other"] += 1
    return summary


def correlate_fdb(
    port_rows: list[tuple[str, str]],
    status_rows: list[tuple[str, str]],
    bridge_rows: list[tuple[str, str]],
    name_rows: list[tuple[str, str]],
) -> list[dict[str, str]]:
    """Map dynamic learned MACs to bridge ports and optional interfaces."""
    statuses = dict(status_rows)
    bridge = dict(bridge_rows)
    names = dict(name_rows)
    results: list[dict[str, str]] = []
    seen: set[str] = set()
    for suffix, bridge_port in port_rows:
        mac = mac_from_oid_suffix(suffix)
        if mac is None or mac in seen or not bridge_port.isdecimal():
            continue
        # dot1dTpFdbStatus: 3 = learned. Exclude self/static/invalid.
        if statuses and not is_learned_status(statuses.get(suffix)):
            continue
        seen.add(mac)
        if_index = bridge.get(bridge_port, "")
        results.append({
            "mac": mac,
            "bridge_port": bridge_port,
            "if_index": if_index,
            "interface_name": names.get(if_index, "")[:128],
            "evidence": "bridge_mib_dynamic_fdb",
            "connection": "reachable_via_port",
        })
        if len(results) >= MAX_RESULTS:
            break
    return results


def correlate_q_fdb(
    port_rows: list[tuple[str, str]],
    status_rows: list[tuple[str, str]],
    bridge_rows: list[tuple[str, str]],
    name_rows: list[tuple[str, str]],
) -> list[dict[str, str]]:
    """Decode VLAN + MAC from Q-BRIDGE-MIB and resolve bridge ports."""
    statuses = dict(status_rows)
    bridge = dict(bridge_rows)
    names = dict(name_rows)
    results: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for suffix, port in port_rows:
        parts = suffix.split(".")
        if len(parts) != 7 or not parts[0].isdecimal():
            continue
        vlan = parts[0]
        mac = mac_from_oid_suffix(".".join(parts[1:]))
        if mac is None or not port.isdecimal() or int(port) == 0:
            continue
        if statuses and not is_learned_status(statuses.get(suffix)):
            continue
        if (vlan, mac) in seen:
            continue
        seen.add((vlan, mac))
        if_index = bridge.get(port, "")
        results.append({
            "mac": mac, "vlan_id": vlan, "bridge_port": port,
            "if_index": if_index, "interface_name": names.get(if_index, "")[:128],
            "evidence": "q_bridge_mib_vlan_fdb",
            "connection": "reachable_via_port",
        })
        if len(results) >= MAX_RESULTS:
            break
    return results


async def async_read_fdb(engine: Any, user: Any, target: Any, *, shared_names=None, bulk_reader=None) -> dict[str, Any]:
    """Walk standard MIBs with strict bounds; failures are not empty success."""
    from pysnmp.hlapi.v3arch.asyncio import (
        ContextData, ObjectIdentity, ObjectType, walk_cmd,
    )

    from .snmp_columns import (
        EXCEPTION_VALUES, async_read_bulk_column, async_read_prefer_bulk,
    )

    started = monotonic()
    columns = {}

    async def read_column(base, label):
        before = monotonic()
        diagnostic = {}

        async def bulk(engine, user, target, base, *, timeout, max_rows):
            reader = bulk_reader or async_read_bulk_column
            rows, status = await reader(engine, user, target, base,
                                        timeout=timeout, max_rows=max_rows)
            diagnostic["bulk"] = status
            return rows, status

        async def fallback(remaining):
            async def read():
                rows = []
                async for error, status, _, bindings in walk_cmd(
                    engine, user, target, ContextData(),
                    ObjectType(ObjectIdentity(base)), lexicographicMode=False,
                ):
                    if error or status:
                        return None, "snmp_error"
                    for oid, value in bindings:
                        text = str(oid).lstrip(".")
                        if not text.startswith(base + "."):
                            return rows, "ok" if rows else "empty"
                        if type(value).__name__ in EXCEPTION_VALUES:
                            continue
                        rows.append((text[len(base) + 1:], str(value)))
                        if len(rows) >= MAX_ROWS:
                            return None, "row_limit"
                return rows, "ok" if rows else "empty"

            # A row-limit is not an unsupported table. Never accept a partial
            # result from either transport or silently downgrade its scope.
            if diagnostic.get("bulk") == "row_limit":
                return None, "row_limit"
            try:
                result = await asyncio.wait_for(read(), timeout=remaining)
            except TimeoutError:
                result = (None, "timeout")
            except Exception:
                result = (None, "snmp_error")
            diagnostic["getnext"] = result[1]
            return result

        rows, status = await async_read_prefer_bulk(
            engine, user, target, base, timeout=READ_TIMEOUT,
            max_rows=MAX_ROWS - 1, fallback=fallback, bulk_reader=bulk)
        columns[label] = {**diagnostic, "status": status, "rows": len(rows or []),
                          "duration_ms": round((monotonic() - before) * 1000)}
        return rows

    async def read_names():
        if shared_names is None:
            return await read_column(IF_NAME, "if_name")
        before = monotonic()
        rows, status = await shared_names
        if status == "incomplete":
            # FDB historically supports more rows than port telemetry.
            return await read_column(IF_NAME, "if_name")
        columns["if_name"] = {"status": status, "method": "shared",
                              "rows": len(rows or []),
                              "duration_ms": round((monotonic() - before) * 1000)}
        return rows if status == "ok" else None

    def diagnostics():
        return {"duration_ms": round((monotonic() - started) * 1000),
                "columns": dict(columns)}

    def unavailable(status="unavailable"):
        return {"status": status, "source": "none", "entries": [], "count": 0,
                "raw_port_count": 0, "raw_status_count": 0,
                "status_summary": {}, "truncated": status == "incomplete",
                "diagnostics": diagnostics()}

    q_ports, q_statuses, bridge_rows, name_rows = await asyncio.gather(
        read_column(Q_FDB_PORT, "q_fdb_port"),
        read_column(Q_FDB_STATUS, "q_fdb_status"),
        read_column(BRIDGE_PORT_IFINDEX, "bridge_port_ifindex"),
        read_names(),
    )
    bridge = bridge_rows or []
    names = name_rows or []

    if columns["q_fdb_port"]["status"] == "row_limit":
        return unavailable("incomplete")
    if q_ports:
        if columns["q_fdb_status"]["status"] == "row_limit":
            return unavailable("incomplete")
        # Prefer the VLAN-aware standard FDB when available.
        observations = correlate_q_fdb(
            q_ports, q_statuses or [], bridge, names
        )
        source = "q_bridge_mib_vlan_fdb"
        raw_count = len(q_ports)
        status_count = len(q_statuses or [])
        truncated = raw_count >= MAX_ROWS or len(observations) >= MAX_RESULTS
        summary = status_summary(q_ports, q_statuses or [])
        return {
            "status": "ok",
            "source": source,
            "entries": observations,
            "count": len(observations),
            "raw_port_count": raw_count,
            "raw_status_count": status_count,
            "status_summary": summary,
            "truncated": truncated,
            "diagnostics": diagnostics(),
        }

    # Older switches may only implement the non-VLAN BRIDGE-MIB table.
    ports, statuses = await asyncio.gather(
        read_column(FDB_PORT, "fdb_port"),
        read_column(FDB_STATUS, "fdb_status"),
    )
    if any(columns[key]["status"] == "row_limit" for key in ("fdb_port", "fdb_status")):
        return unavailable("incomplete")
    if ports is None and q_ports is None:
        return unavailable()

    observations = correlate_fdb(ports or [], statuses or [], bridge, names)
    raw_count = len(ports or [])
    return {
        "status": "ok" if raw_count else "empty",
        "source": "bridge_mib_fdb" if ports is not None else "q_bridge_mib_vlan_fdb",
        "entries": observations,
        "count": len(observations),
        "raw_port_count": raw_count,
        "raw_status_count": len(statuses or []),
        "status_summary": status_summary(ports or [], statuses or []),
        "truncated": raw_count >= MAX_ROWS or len(observations) >= MAX_RESULTS,
        "diagnostics": diagnostics(),
    }
