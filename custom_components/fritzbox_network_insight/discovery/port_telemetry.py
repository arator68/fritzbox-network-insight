"""Read-only standard IF-MIB port telemetry, separate from topology inference."""
from __future__ import annotations

import json
from typing import Any

IF_NAME = "1.3.6.1.2.1.31.1.1.1.1"
IF_HIGH_SPEED = "1.3.6.1.2.1.31.1.1.1.15"
IF_SPEED = "1.3.6.1.2.1.2.2.1.5"
IF_OPER_STATUS = "1.3.6.1.2.1.2.2.1.8"

MAX_PORTS = 128
MAX_ROWS = 256
READ_TIMEOUT = 6.0


def parse_port_telemetry(
    names: list[tuple[str, str]],
    high_speeds: list[tuple[str, str]],
    speeds: list[tuple[str, str]],
    statuses: list[tuple[str, str]],
) -> list[dict[str, Any]]:
    """Return only observed IF-MIB values; no guessed duplex or endpoints."""
    name_map = dict(names)
    high_map = dict(high_speeds)
    speed_map = dict(speeds)
    status_map = dict(statuses)
    ports: list[dict[str, Any]] = []
    for index in sorted(name_map, key=lambda x: (not x.isdecimal(), int(x) if x.isdecimal() else x)):
        if not index.isdecimal() or int(index) <= 0:
            continue
        name = name_map[index][:128]
        if not name:
            continue
        port: dict[str, Any] = {"if_index": int(index), "interface_name": name}
        try:
            high = int(high_map.get(index, ""))
        except ValueError:
            high = 0
        try:
            legacy = int(speed_map.get(index, ""))
        except ValueError:
            legacy = 0
        if high > 0:
            port["reported_speed_mbps"] = high
            port["speed_source"] = "ifHighSpeed"
        elif 0 < legacy < 4294967295:
            port["reported_speed_mbps"] = round(legacy / 1_000_000, 3)
            port["speed_source"] = "ifSpeed"
        status = status_map.get(index)
        if status in {"1", "2", "3", "4", "5", "6", "7"}:
            port["oper_status"] = {
                "1": "up", "2": "down", "3": "testing",
                "4": "unknown", "5": "dormant", "6": "not_present",
                "7": "lower_layer_down",
            }[status]
        ports.append(port)
        if len(ports) >= MAX_PORTS:
            break
    return ports


async def async_walk_port_column(engine: Any, user: Any, target: Any, base: str, *, timeout: float = READ_TIMEOUT, bulk_reader=None) -> tuple[list[tuple[str, str]] | None, str]:
    import asyncio
    from pysnmp.hlapi.v3arch.asyncio import ContextData, ObjectIdentity, ObjectType, walk_cmd

    async def read() -> list[tuple[str, str]]:
        rows: list[tuple[str, str]] = []
        async for error, status, _, var_binds in walk_cmd(
            engine, user, target, ContextData(),
            ObjectType(ObjectIdentity(base)), lexicographicMode=False,
        ):
            if error or status:
                raise RuntimeError("snmp_error")
            for oid, value in var_binds:
                key = str(oid)
                if not key.startswith(base + "."):
                    return rows
                rows.append((key[len(base) + 1:], str(value)))
                if len(rows) >= MAX_ROWS:
                    raise OverflowError("row_limit")
        return rows

    async def fallback(remaining):
        try:
            rows = await asyncio.wait_for(read(), timeout=remaining)
            return rows, "ok" if rows else "empty"
        except OverflowError:
            return None, "incomplete"
        except asyncio.TimeoutError:
            return None, "timeout"
        except Exception:
            return None, "snmp_error"

    from .snmp_columns import async_read_prefer_bulk

    return await async_read_prefer_bulk(
        engine, user, target, base, timeout=timeout, max_rows=MAX_ROWS - 1,
        fallback=fallback, bulk_reader=bulk_reader)

async def async_read_if_names(engine: Any, user: Any, target: Any, *, bulk_reader=None):
    """Read shared interface identity in the shorter FDB timeout budget."""
    return await async_walk_port_column(engine, user, target, IF_NAME, timeout=3.0, bulk_reader=bulk_reader)


async def async_read_port_telemetry(engine: Any, user: Any, target: Any, *, shared_names=None, bulk_reader=None) -> dict[str, Any]:
    """Read IF-MIB with explicit, non-sensitive failure classifications."""
    import asyncio

    async def walk(base):
        return await async_walk_port_column(engine, user, target, base, bulk_reader=bulk_reader)

    # The essential name column is read first. This also avoids four
    # simultaneous walks competing with the already-running FDB reads.
    if shared_names is None:
        names, name_status = await walk(IF_NAME)
    else:
        names, name_status = await shared_names
        # The independent telemetry reader retains its longer timeout and
        # its existing failure/row-limit semantics if the common read fails.
        if name_status != "ok":
            names, name_status = await walk(IF_NAME)
    if not names:
        return {"status": "unavailable", "reason": "ifName_" + name_status, "ports": []}

    high_result, speed_result, status_result = await asyncio.gather(
        walk(IF_HIGH_SPEED), walk(IF_SPEED), walk(IF_OPER_STATUS)
    )
    high, high_status = high_result
    speed, speed_status = speed_result
    statuses, oper_status = status_result
    if len(names) > MAX_PORTS or "incomplete" in (high_status, speed_status, oper_status):
        return {"status": "incomplete", "reason": "row_limit", "ports": []}
    ports = parse_port_telemetry(names, high or [], speed or [], statuses or [])
    return {
        "status": "ok",
        "reason": "ok" if all(s == "ok" for s in (high_status, speed_status, oper_status))
                  else "partial",
        "columns": {
            "ifName": name_status,
            "ifHighSpeed": high_status,
            "ifSpeed": speed_status,
            "ifOperStatus": oper_status,
        },
        "ports": ports,
    }


def _valid_port_snapshot(record: dict[str, Any]) -> bool:
    """Only keep a usable IF-MIB snapshot, not an empty or malformed walk."""
    if record.get("port_telemetry_status") != "ok":
        return False
    try:
        rows = json.loads(record.get("port_telemetry", "null"))
    except (TypeError, ValueError):
        return False
    if not isinstance(rows, list) or not 0 < len(rows) <= MAX_PORTS:
        return False
    indices = set()
    for row in rows:
        if not isinstance(row, dict):
            return False
        index, name = row.get("if_index"), row.get("interface_name")
        if type(index) is not int or index <= 0 or index in indices or not isinstance(name, str) or not name:
            return False
        indices.add(index)
    return True


def merge_port_telemetry(previous, record, attempt, observed_at) -> bool:
    """Retain last-observed IF-MIB values on failure, never refresh their age.

    The latest attempt status is separate from the retained snapshot status.
    Only a usable, non-truncated new snapshot may be persisted or used as fresh
    port evidence. Individual missing measurements in a usable new snapshot
    are not filled from history.
    """
    fresh = _valid_port_snapshot(attempt)
    saved = attempt if fresh else previous if _valid_port_snapshot(previous) else {}
    saved_values = {
        key: value for key, value in saved.items()
        if key in {"port_telemetry", "port_telemetry_status", "port_telemetry_reason",
                   "port_telemetry_columns", "port_telemetry_count"}
    }
    stamp = observed_at if fresh else saved.get("port_telemetry_observed_at") or saved.get("last_run")
    for key in list(record):
        if key == "port_telemetry" or key.startswith("port_telemetry_"):
            record.pop(key)
    record.update(saved_values)
    if saved_values and stamp:
        record["port_telemetry_observed_at"] = stamp
    if "port_telemetry_status" in attempt:
        status = attempt["port_telemetry_status"]
        if status == "ok" and not fresh:
            status = "incomplete"
        record["port_telemetry_attempt_status"] = status
        record["port_telemetry_attempt_at"] = observed_at
        if attempt.get("port_telemetry_reason"):
            record["port_telemetry_attempt_reason"] = attempt["port_telemetry_reason"]
        if not saved_values:
            record["port_telemetry_status"] = status
    elif previous.get("port_telemetry_attempt_status"):
        for key in ("port_telemetry_attempt_status", "port_telemetry_attempt_at",
                    "port_telemetry_attempt_reason"):
            if key in previous:
                record[key] = previous[key]
    return fresh
