"""Read standard host resources and printer identity diagnostics."""
from __future__ import annotations

import asyncio
import json
from typing import Any

HOST_BASE = "1.3.6.1.2.1.25.3.2.1"
PRINTER_BASE = "1.3.6.1.2.1.43.5.1.1"


async def async_read_standard_identity(engine: Any, user: Any, target: Any) -> dict[str, str]:
    from pysnmp.hlapi.v3arch.asyncio import ContextData, ObjectIdentity, ObjectType, walk_cmd

    async def read(base, columns, prefix):
        rows = {}
        status = "empty"
        async def collect():
            count = 0
            for column, name in columns.items():
                root = f"{base}.{column}"
                async for error, err_status, _, bindings in walk_cmd(
                    engine, user, target, ContextData(),
                    ObjectType(ObjectIdentity(root)), lexicographicMode=False,
                ):
                    if error or err_status:
                        return "snmp_error"
                    for oid, value in bindings:
                        key = str(oid)
                        if not key.startswith(root + "."):
                            break
                        if value.__class__.__name__ in {"NoSuchObject", "NoSuchInstance", "EndOfMibView"}:
                            continue
                        count += 1
                        if count > 256:
                            return "row_limit"
                        index = key[len(root) + 1:]
                        rows.setdefault(index, {})[name] = str(value)
            return "ok" if rows else "empty"
        try:
            status = await asyncio.wait_for(collect(), timeout=6)
        except asyncio.TimeoutError:
            status = "timeout"
        except Exception:
            status = "error"
        return {prefix + "_status": status, prefix + "_rows": json.dumps(rows, ensure_ascii=False)}

    host, printer = await asyncio.gather(
        read(HOST_BASE, {2: "device_type_oid", 3: "description", 4: "device_id_oid"}, "host_resources_mib"),
        read(PRINTER_BASE, {16: "printer_name", 17: "serial_number"}, "printer_mib"),
    )
    return {**host, **printer}
