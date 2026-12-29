"""On-demand read-only standard SNMP monitoring diagnostics.

Shared read-only reader for diagnostics and independently scheduled monitoring.
RFC 2863 (IF-MIB), RFC 3635 (EtherLike-MIB), RFC 3418 (SNMPv2-MIB),
RFC 4188 (BRIDGE-MIB).
"""
from __future__ import annotations

import asyncio
from collections.abc import Mapping
from datetime import datetime, timezone
import ipaddress
from time import monotonic

from ..device import normalize_mac
from .bridge_ports import resolve_bridge_ports
from .snmp_columns import JOINT_COLUMNS, async_read_bulk_column, count_column_event

SYS_UPTIME = "1.3.6.1.2.1.1.3.0"
IF_TABLE = "1.3.6.1.2.1.2.2.1"
IFX_TABLE = "1.3.6.1.2.1.31.1.1.1"
ETHER_TABLE = "1.3.6.1.2.1.10.7.2.1"
BRIDGE_PORT_IF_INDEX = "1.3.6.1.2.1.17.1.4.1.2"
MAX_INTERFACES = 128
MAX_ROWS = 256
COLUMN_TIMEOUT = 4
SCAN_TIMEOUT = 30
MAX_PARALLEL_COLUMNS = 3

# field -> (OID, data type). Octet/packet counters remain decimal strings
# in the response: JSON clients cannot represent all uint64 values exactly.
COLUMNS = {
    "if_name": (f"{IFX_TABLE}.1", "text"),
    "if_description": (f"{IF_TABLE}.2", "text"),
    "if_alias": (f"{IFX_TABLE}.18", "text"),
    "if_type": (f"{IF_TABLE}.3", "positive"),
    "if_admin_status": (f"{IF_TABLE}.7", "admin"),
    "if_oper_status": (f"{IF_TABLE}.8", "oper"),
    "if_last_change_ticks": (f"{IF_TABLE}.9", "uint32"),
    "if_connector_present": (f"{IFX_TABLE}.17", "connector"),
    "if_high_speed_mbps": (f"{IFX_TABLE}.15", "uint32"),
    "if_speed_bps": (f"{IF_TABLE}.5", "uint32"),
    "if_hc_in_octets": (f"{IFX_TABLE}.6", "counter64"),
    "if_hc_out_octets": (f"{IFX_TABLE}.10", "counter64"),
    "if_in_octets": (f"{IF_TABLE}.10", "counter32"),
    "if_out_octets": (f"{IF_TABLE}.16", "counter32"),
    "if_in_errors": (f"{IF_TABLE}.14", "counter32"),
    "if_out_errors": (f"{IF_TABLE}.20", "counter32"),
    "if_in_discards": (f"{IF_TABLE}.13", "counter32"),
    "if_out_discards": (f"{IF_TABLE}.19", "counter32"),
    "if_counter_discontinuity_ticks": (f"{IFX_TABLE}.19", "uint32"),
    "dot3_fcs_errors": (f"{ETHER_TABLE}.3", "counter32"),
    "dot3_duplex_status": (f"{ETHER_TABLE}.19", "duplex"),
}
ENUMS = {
    "admin": {1: "up", 2: "down", 3: "testing"},
    "oper": {1: "up", 2: "down", 3: "testing", 4: "unknown", 5: "dormant",
             6: "not_present", 7: "lower_layer_down"},
    "duplex": {1: "unknown", 2: "half", 3: "full"},
    "connector": {1: True, 2: False},
}
EXCEPTIONS = {"NoSuchObject", "NoSuchInstance", "EndOfMibView"}


def parse_value(raw, kind):
    """Preserve zero and exact counter values, omit invalid and exception values."""
    if raw is None or type(raw) is bool or type(raw).__name__ in EXCEPTIONS:
        return None
    if kind == "text":
        value = str(raw).strip()
        if (not value or value.lower() in {"unknown", "none", "n/a", "not available"}
                or any(ord(char) < 32 for char in value)):
            return None
        return value[:256]
    # PySNMP supplies ASN.1 Integer/TimeTicks/Counter types. int() works
    # directly and does not depend on MIB display formatting.
    if isinstance(raw, (str, int)):
        value = str(raw)
        if not value.isascii() or not value.isdecimal() or len(value) > 20:
            return None
        number = int(value)
    else:
        if isinstance(raw, (float, bytes, bytearray)):
            return None
        try:
            number = int(raw)
        except (ValueError, TypeError, OverflowError):
            return None
    if not 0 <= number < 2 ** (64 if kind == "counter64" else 32):
        return None
    if kind == "positive":
        return number if number > 0 else None
    if kind in ENUMS:
        return ENUMS[kind].get(number)
    return str(number) if kind.startswith("counter") else number


def parse_column(base, kind, bindings):
    """Accept only exact one-index OIDs; duplicate indices invalidate the column."""
    output = {}
    seen = set()
    for oid, raw in bindings:
        oid = str(oid).lstrip(".")
        if not oid.startswith(base + "."):
            continue
        suffix = oid[len(base) + 1:]
        if not suffix.isascii() or not suffix.isdecimal() or len(suffix) > 10:
            continue
        index = int(suffix)
        if not 0 < index < 2 ** 31:
            continue
        if index in seen:
            return {}, "ambiguous"
        seen.add(index)
        value = parse_value(raw, kind)
        if value is not None:
            output[index] = value
    return output, "ok" if output else "no_valid_values"


def assemble_interfaces(columns):
    """Join values by observed ifIndex, never by position or name guesses."""
    indices = set(columns.get("if_name", {})) | set(columns.get("if_description", {}))
    if len(indices) > MAX_INTERFACES:
        return [], "interface_limit"
    if not indices:
        return [], "no_interface_identity"
    result = []
    for index in sorted(indices):
        row = {"if_index": index}
        for field in COLUMNS:
            if index in columns.get(field, {}):
                row[field] = columns[field][index]
        result.append(row)
    return result, "ok"


async def collect_standard_monitoring(read_scalar, read_column, *, columns_ready=None, shared_sample_times=None):
    """Build one timestamped snapshot with independent per-column outcomes."""
    started = datetime.now(timezone.utc).isoformat()
    uptime_started = monotonic()
    uptime, uptime_status = await read_scalar(SYS_UPTIME)
    uptime_sample = monotonic()
    if columns_ready is not None:
        columns_ready.set()
    sample_times = {}
    values = {}
    statuses = {"sys_up_time": uptime_status}
    semaphore = asyncio.Semaphore(MAX_PARALLEL_COLUMNS)

    async def probe(field, base, kind):
        async with semaphore:
            before = monotonic()
            raw, status = await read_column(base)
            after = monotonic()
        if status == "ok":
            sample_times[field] = (shared_sample_times or {}).get(base, (before + after) / 2)
            values[field], status = parse_column(base, kind, raw)
        statuses[field] = status

    # BRIDGE-MIB is keyed by bridge-port number, not ifIndex. Keep it
    # separate from IF-MIB columns and use only exact reported values.
    await asyncio.gather(
        *(probe(field, *spec) for field, spec in COLUMNS.items()),
        probe("bridge_port_if_index", BRIDGE_PORT_IF_INDEX, "positive"),
    )
    end_uptime, end_status = await read_scalar(SYS_UPTIME)
    end_sample = monotonic()
    statuses["sys_up_time_end"] = end_status
    rows, interface_status = assemble_interfaces(values)
    if statuses.get("bridge_port_if_index") == "ok":
        exact, aliases = resolve_bridge_ports(
            values.get("bridge_port_if_index", {}).items(),
            values.get("if_name", {}).items(),
        )
        for row in rows:
            index = str(row["if_index"])
            ports = sorted(int(port) for port, mapped in {**aliases, **exact}.items()
                           if mapped == index and int(port) <= 65535)
            if ports:
                row["bridge_port_numbers"] = ports
            # Keep high raw self-indexed bridge numbers separately for the
            # evidence check; they are not numbered physical connectors.
            raw = sorted(int(port) for port, mapped in exact.items()
                         if mapped == index and int(port) > 65535)
            if raw:
                row["bridge_port_raw_indices"] = raw
    result = {
        "result": "ok" if rows else "partial" if uptime is not None else "unavailable",
        "source": "snmp_v3_standard_mibs",
        "started_at": started,
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "interface_status": interface_status,
        "interface_count": len(rows),
        "columns": statuses,
        "interfaces": rows,
        "_sample_times": sample_times,
        "_uptime_sample": (uptime_started + uptime_sample) / 2,
        "_uptime_end_sample": end_sample,
        "_uptime_end_ticks": end_uptime,
    }
    if uptime is not None:
        result["snmp_agent_uptime_ticks"] = uptime
        result["snmp_agent_uptime_seconds"] = uptime / 100
    return result


async def async_monitor_session(engine, user, target, *, joint=None, columns_ready=None):
    """Measure counters and uptime inside the caller's authenticated session."""
    from pysnmp.hlapi.v3arch.asyncio import ContextData, ObjectIdentity, ObjectType, get_cmd

    async def scalar(oid):
        try:
            error, status, _, bindings = await asyncio.wait_for(
                get_cmd(engine, user, target, ContextData(), ObjectType(ObjectIdentity(oid)),
                        lookupMib=False), COLUMN_TIMEOUT)
            if error or status:
                return None, "snmp_error"
            for name, value in bindings:
                if str(name).lstrip(".") == oid:
                    parsed = parse_value(value, "uint32")
                    return parsed, "ok" if parsed is not None else "no_valid_values"
            return None, "empty"
        except TimeoutError:
            return None, "timeout"
        except Exception:
            return None, "snmp_error"

    async def column(base):
        if joint is not None and base in JOINT_COLUMNS:
            rows, status = await joint.read(
                engine, user, target, base, timeout=COLUMN_TIMEOUT, max_rows=MAX_ROWS)
            if status == "ok":
                return rows, status
            # Keep independent monitoring compatibility when the shared read fails.
            count_column_event("monitoring_bulk_fallbacks")
        return await async_read_bulk_column(
            engine, user, target, base, timeout=COLUMN_TIMEOUT, max_rows=MAX_ROWS)

    return await collect_standard_monitoring(
        scalar, column, columns_ready=columns_ready,
        shared_sample_times=joint.sample_times if joint is not None else None)


async def _read_monitoring(ip, settings, *, session_reader=None, scan_timeout=SCAN_TIMEOUT):
    from pysnmp.hlapi.v3arch.asyncio import (
        ContextData, ObjectIdentity, ObjectType, SnmpEngine,
        UdpTransportTarget, UsmUserData, get_cmd,
        usmDESPrivProtocol, usmHMACSHAAuthProtocol, usmHMACMD5AuthProtocol,
        usmHMAC192SHA256AuthProtocol, usmAesCfb128Protocol,
    )

    engine = None
    try:
        user = UsmUserData(
            settings["username"], settings["auth_password"], settings["priv_password"],
            authProtocol={"MD5": usmHMACMD5AuthProtocol, "SHA-1": usmHMACSHAAuthProtocol,
                          "SHA256": usmHMAC192SHA256AuthProtocol}[settings.get("auth_protocol", "SHA-1")],
            privProtocol={"DES": usmDESPrivProtocol, "AES-128": usmAesCfb128Protocol}[settings.get("priv_protocol", "DES")],
        )
        target = await UdpTransportTarget.create((str(ip), 161), timeout=2, retries=0)
        engine = SnmpEngine()

        return await asyncio.wait_for(
            (session_reader or async_monitor_session)(engine, user, target), scan_timeout)
    except TimeoutError:
        return {"result": "timeout"}
    except Exception:
        # Never return exception text, configuration data or credentials.
        return {"result": "snmp_error"}
    finally:
        if engine is not None:
            engine.close_dispatcher()


def select_target(coordinators, entry_id, requested_mac):
    """Resolve only a currently known, uniquely addressed, SNMP-enabled host."""
    if entry_id:
        coordinator = coordinators.get(entry_id)
    elif len(coordinators) == 1:
        coordinator = next(iter(coordinators.values()))
    else:
        coordinator = None
    if coordinator is None:
        return None, None, None, "invalid_entry"
    mac = normalize_mac(requested_mac)
    if mac is None:
        return None, None, None, "invalid_mac"
    if not coordinator.last_update_success:
        return None, None, None, "host_scan_failed"
    hosts = coordinator.data or {}
    host = hosts.get(mac, {})
    if host.get("mac") != mac:
        return None, None, None, "unknown_mac"
    configured = coordinator.entry.options.get("snmp_devices", {})
    settings = configured.get(mac) if isinstance(configured, Mapping) else None
    if not isinstance(settings, Mapping) or not settings.get("enabled", True):
        return None, None, None, "snmp_not_enabled"
    try:
        ip = ipaddress.IPv4Address(host.get("ip_address"))
    except (ValueError, TypeError):
        return None, None, None, "invalid_address"
    if (not ip.is_private or ip.is_loopback or ip.is_link_local
            or ip.is_multicast or ip.is_unspecified):
        return None, None, None, "invalid_address"
    if sum(other.get("ip_address") == str(ip) for other in hosts.values()) != 1:
        return None, None, None, "ambiguous_address"
    return coordinator, ip, dict(settings), None


async def async_switch_monitoring_diagnostics(coordinators, entry_id, requested_mac):
    coordinator, ip, settings, error = select_target(coordinators, entry_id, requested_mac)
    if error:
        return {"result": error}
    from .snmp_guard import async_guarded_snmp, SnmpDeferred, SnmpTargetChanged
    mac = normalize_mac(requested_mac)
    host = dict(coordinator.data[mac])
    try:
        result = await async_guarded_snmp(coordinator, mac, host, settings,
            lambda: asyncio.to_thread(lambda: asyncio.run(_read_monitoring(ip, settings))),
            timeout=32)
    except SnmpDeferred:
        return {"result": "snmp_busy"}
    except SnmpTargetChanged:
        return {"result": "target_changed"}
    except TimeoutError:
        return {"result": "timeout"}
    except Exception:
        return {"result": "snmp_error"}
    return {"mac": normalize_mac(requested_mac), "ip_address": str(ip),
            **{key: value for key, value in result.items() if not key.startswith("_")}}
