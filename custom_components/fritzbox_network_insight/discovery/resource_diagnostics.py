"""Read-only, on-demand standard SNMP resource capability diagnostics."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from .snmp_columns import EXCEPTION_VALUES, async_read_bulk_column
from .switch_monitoring import _read_monitoring, normalize_mac, select_target

# RFC 2790, RFC 3433 and ENTITY-MIB physical labels. No enterprise OIDs.
WALKS = {
    "processor_load": "1.3.6.1.2.1.25.3.3.1.2",
    "storage_table": "1.3.6.1.2.1.25.2.3.1",
    "physical_sensors": "1.3.6.1.2.1.99.1.1.1",
    "physical_description": "1.3.6.1.2.1.47.1.1.1.1.2",
    "physical_name": "1.3.6.1.2.1.47.1.1.1.1.7",
}
MEMORY_SIZE = "1.3.6.1.2.1.25.2.2.0"
SCAN_TIMEOUT = 20
MAX_ROWS = 256


async def collect_resource_diagnostics(scalar, walk):
    """Report raw indexed observations and individual read outcomes, not estimates."""
    value, status = await scalar(MEMORY_SIZE)
    result = {
        "source": "snmp_v3_standard_resource_mibs",
        "memory_size_kib": {"oid": MEMORY_SIZE, "status": status},
        "tables": {},
    }
    if status == "ok" and type(value) is int and value >= 0:
        result["memory_size_kib"]["value"] = value
    elif status == "ok":
        result["memory_size_kib"]["status"] = "invalid_value"
    for name, base in WALKS.items():
        rows, status = await walk(base)
        table = {"oid": base, "status": status, "rows": {}}
        if status == "ok":
            for oid, raw in rows:
                oid = str(oid).lstrip(".")
                if not oid.startswith(base + ".") or type(raw).__name__ in EXCEPTION_VALUES:
                    continue
                suffix = oid[len(base) + 1:]
                if not suffix or not all(part.isdecimal() for part in suffix.split(".")):
                    continue
                if suffix in table["rows"]:
                    table["status"] = "ambiguous"
                    table["rows"] = {}
                    break
                table["rows"][suffix] = str(raw)[:512]
            if table["status"] == "ok" and not table["rows"]:
                table["status"] = "empty"
        result["tables"][name] = table
    result["observed_at"] = datetime.now(timezone.utc).isoformat()
    result["result"] = "ok" if (
        "value" in result["memory_size_kib"]
        or any(table["rows"] for table in result["tables"].values())
    ) else "no_readable_values"
    return result


async def async_resource_session(engine, user, target):
    from pysnmp.hlapi.v3arch.asyncio import ContextData, ObjectIdentity, ObjectType, get_cmd

    async def scalar(oid):
        try:
            error, status, _, bindings = await asyncio.wait_for(
                get_cmd(engine, user, target, ContextData(),
                        ObjectType(ObjectIdentity(oid)), lookupMib=False), 2)
            if error or status:
                return None, "snmp_error"
            for name, value in bindings:
                if str(name).lstrip(".") != oid:
                    continue
                if type(value).__name__ in EXCEPTION_VALUES:
                    return None, "empty"
                try:
                    parsed = int(str(value))
                except (ValueError, TypeError):
                    return None, "invalid_value"
                return parsed, "ok"
            return None, "empty"
        except TimeoutError:
            return None, "timeout"
        except Exception:
            return None, "snmp_error"

    async def walk(base):
        return await async_read_bulk_column(
            engine, user, target, base, timeout=3, max_rows=MAX_ROWS)

    return await collect_resource_diagnostics(scalar, walk)


async def async_resource_diagnostics(coordinators, entry_id, requested_mac):
    """Use saved SNMPv3 credentials and the existing manual-job admission path."""
    coordinator, ip, settings, error = select_target(coordinators, entry_id, requested_mac)
    if error:
        return {"result": error}
    from .snmp_guard import async_guarded_snmp, SnmpDeferred, SnmpTargetChanged
    mac = normalize_mac(requested_mac)
    host = dict(coordinator.data[mac])
    try:
        result = await async_guarded_snmp(
            coordinator, mac, host, settings,
            lambda: asyncio.to_thread(lambda: asyncio.run(
                _read_monitoring(ip, settings, session_reader=async_resource_session,
                                 scan_timeout=SCAN_TIMEOUT))),
            timeout=SCAN_TIMEOUT + 2,
        )
    except SnmpDeferred:
        return {"result": "snmp_busy"}
    except SnmpTargetChanged:
        return {"result": "target_changed"}
    except TimeoutError:
        return {"result": "timeout"}
    except Exception:
        return {"result": "snmp_error"}
    current, current_ip, current_settings, error = select_target(
        coordinators, entry_id, requested_mac)
    if error or current is not coordinator or current_ip != ip or current_settings != settings:
        return {"result": "target_changed"}
    return {"mac": mac, "ip_address": str(ip), **result}
