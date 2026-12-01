"""Read physical device identity without inferring topology."""
from __future__ import annotations

import asyncio
import json
from typing import Any

BASE = "1.3.6.1.2.1.47.1.1.1.1"
FIELDS = {8: "device_hardware_version", 9: "device_firmware_version",
          10: "device_software_version", 11: "device_serial_number",
          12: "device_manufacturer", 13: "device_model"}


def parse_identity(rows: dict[int, dict[str, str]]) -> dict[str, str]:
    """Accept only one unambiguous top-level chassis."""
    roots = [index for index, parent in rows.get(4, {}).items()
             if parent == "0" and rows.get(5, {}).get(index) == "3"]
    if len(roots) != 1:
        return {}
    index = roots[0]
    result = {}
    for column, field in FIELDS.items():
        value = rows.get(column, {}).get(index, "").strip()
        if value and value.lower() not in {"unknown", "n/a", "none", "not available"}:
            result[field] = value
    return result


async def async_read_entity_identity(engine: Any, user: Any, target: Any) -> dict[str, str]:
    """Optional bounded read; unsupported MIBs do not fail SNMP discovery."""
    from pysnmp.hlapi.v3arch.asyncio import ContextData, ObjectIdentity, ObjectType, walk_cmd

    def report(status, rows, count):
        identity = parse_identity(rows) if status == "ok" else {}
        return {**identity, "entity_mib_status": status if status != "ok" else ("identified" if identity else "no_unique_identity"),
                "entity_mib_row_count": str(count),
                "entity_mib_classes": json.dumps(rows.get(5, {})),
                "entity_mib_parents": json.dumps(rows.get(4, {}))}

    async def read():
        rows: dict[int, dict[str, str]] = {}
        count = 0
        async for error, status, _, bindings in walk_cmd(
            engine, user, target, ContextData(),
            ObjectType(ObjectIdentity(BASE)), lexicographicMode=False,
        ):
            if error or status:
                return report("snmp_error", rows, count)
            for oid, value in bindings:
                key = str(oid)
                if not key.startswith(BASE + "."):
                    return report("ok" if count else "empty", rows, count)
                count += 1
                if count > 2048:
                    return report("row_limit", rows, count)
                suffix = key[len(BASE) + 1:].split(".")
                if len(suffix) != 2 or not all(x.isdecimal() for x in suffix):
                    continue
                column, index = suffix
                if int(column) in {4, 5, *FIELDS} and value.__class__.__name__ not in {
                    "NoSuchObject", "NoSuchInstance", "EndOfMibView"
                }:
                    rows.setdefault(int(column), {})[index] = str(value)
        return report("ok" if count else "empty", rows, count)

    try:
        return await asyncio.wait_for(read(), timeout=6)
    except asyncio.TimeoutError:
        return report("timeout", {}, 0)
    except Exception:
        return report("error", {}, 0)
