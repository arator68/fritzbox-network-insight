"""Read-only TP-Link resource capability probe, not model-specific."""
from .snmp_columns import EXCEPTION_VALUES

ENTERPRISE = "1.3.6.1.4.1.11863"
# https://www.tp-link.com/us/support/faq/1330/
CPU_BASE = ENTERPRISE + ".6.4.1.1.1.1"
WALKS = {
    "cpu_5_seconds": CPU_BASE + ".2",
    "cpu_1_minute": CPU_BASE + ".3",
    "cpu_5_minutes": CPU_BASE + ".4",
    "memory_utilization": ENTERPRISE + ".6.4.1.2.1.1.2",
}
MONITORING_KINDS = ("cpu_5_minutes", "memory_utilization")
# TPLINK-SYSMONITOR-MIB: OCTET STRING, no assumed unit or format.
TEMPERATURE = ENTERPRISE + ".6.4.1.3.0"


def matches_enterprise(oid):
    oid = str(oid).lstrip(".")
    return (oid.startswith(ENTERPRISE + ".")
            and all(part.isascii() and part.isdecimal() for part in oid.split(".")))


async def collect_resources(scalar, walk, *, monitoring_only=False):
    """Preserve per-unit raw evidence, with validated percentage values."""
    tables = {}
    for name, base in WALKS.items():
        if monitoring_only and name not in MONITORING_KINDS:
            continue
        rows, status = await walk(base)
        table = {"oid": base, "status": status, "rows": {}, "values_percent": {}}
        if status == "ok":
            for oid, raw in rows:
                oid = str(oid).lstrip(".")
                if not oid.startswith(base + ".") or type(raw).__name__ in EXCEPTION_VALUES:
                    continue
                index = oid[len(base) + 1:]
                if not index.isascii() or not index.isdecimal():
                    continue
                if index in table["rows"]:
                    table.update(status="ambiguous", rows={}, values_percent={})
                    break
                value = str(raw)[:512]
                table["rows"][index] = value
                if value.isascii() and value.isdecimal() and len(value) <= 3:
                    percent = int(value)
                    if 0 <= percent <= 100:
                        table["values_percent"][index] = percent
            if table["status"] == "ok":
                if not table["rows"]:
                    table["status"] = "empty"
                elif len(table["values_percent"]) != len(table["rows"]):
                    table["status"] = ("partial_invalid_values" if table["values_percent"]
                                       else "invalid_values")
        tables[name] = table
    if monitoring_only:
        return {
            "provider": "tplink", "mib": "TPLINK-SYSMONITOR-MIB",
            "tables": tables,
            "result": ("ok" if any(t["values_percent"] for t in tables.values())
                       else "no_readable_values"),
        }
    raw, status = await scalar(TEMPERATURE)
    temperature = {"oid": TEMPERATURE, "status": status}
    if status == "ok":
        if raw is not None and type(raw).__name__ not in EXCEPTION_VALUES and str(raw):
            temperature["raw_value"] = str(raw)[:512]
        else:
            temperature["status"] = "empty"
    return {
        "provider": "tplink",
        "mib": "TPLINK-SYSMONITOR-MIB",
        "tables": tables,
        "temperature": temperature,
        "result": ("ok" if any(t["values_percent"] for t in tables.values())
                   or "raw_value" in temperature else "no_readable_values"),
    }
