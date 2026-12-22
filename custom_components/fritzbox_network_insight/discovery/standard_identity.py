"""Read standard host resources and printer identity diagnostics."""
from __future__ import annotations

import asyncio
import json
import re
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


def extract_standard_identity(values):
    """Extract metadata independently of device classification."""
    def unique_row(key):
        try:
            rows = json.loads(values.get(key, "{}"))
            return next(iter(rows.values())) if isinstance(rows, dict) and len(rows) == 1 else {}
        except (ValueError, TypeError):
            return {}
    result = {}
    host = unique_row("host_resources_mib_rows")
    printer = unique_row("printer_mib_rows")
    description = host.get("description", "") if isinstance(host, dict) else ""
    system = str(values.get("sys_descr") or "")
    # Only split a short device description when the leading manufacturer
    # token is independently corroborated by the system description.
    parts = description.strip().split(maxsplit=1)
    if len(parts) == 2 and system.startswith(parts[0] + " ") and len(parts[1]) <= 128:
        result["device_manufacturer"], result["device_model"] = parts
    serial = printer.get("serial_number", "") if isinstance(printer, dict) else ""
    if isinstance(serial, str) and serial.strip().lower() not in {"", "unknown", "none", "n/a", "not available"}:
        result["device_serial_number"] = serial.strip()
    # A labelled version is evidence, not an inferred model or hardware revision.
    versions = set(re.findall(r"\bFirmware\s+Ver(?:sion)?\.?\s*[:=]?\s*(\d+(?:\.\d+)+)\b", system, re.IGNORECASE))
    if len(versions) == 1 and result.get("device_model"):
        result["snmp_system_firmware_version"] = versions.pop()
    return result


def merge_snmp_identity(previous, observed):
    """Merge verified metadata; retract a matching, unlabelled legacy version."""
    merged = {**previous, **observed}
    # A partial SNMP identification can refine metadata without declaring a
    # new device type. Preserve only those stronger fields on Easy Smart refresh.
    if previous.get("detected_device_type_source") == "tplink_easy_smart_discovery":
        fields = set(previous.get("tplink_snmp_fields", "").split(",")) - {""}
        fields.update(key for key in ("device_manufacturer", "device_model",
                                     "device_hardware_version", "device_firmware_version")
                      if observed.get(key))
        if fields:
            merged["tplink_snmp_fields"] = ",".join(sorted(fields))
    system_version = observed.get("snmp_system_firmware_version")
    if observed.get("device_firmware_version"):
        merged["device_firmware_source"] = "entity_mib"
    elif (system_version and previous.get("device_firmware_version") == system_version
          and not previous.get("device_firmware_source")):
        merged.pop("device_firmware_version", None)
    return merged
