"""On-demand read-only RFC 2819 history capability and sample diagnostics."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from .snmp_columns import async_read_bulk_column
from .switch_monitoring import _read_monitoring, select_target, parse_value
from ..device import normalize_mac

CONTROL = "1.3.6.1.2.1.16.2.1.1"
HISTORY = "1.3.6.1.2.1.16.2.2.1"
IF_INDEX = "1.3.6.1.2.1.2.2.1.1."
CONTROL_FIELDS = {
    "data_source": (2, "oid"), "buckets_requested": (3, "positive"),
    "buckets_granted": (4, "uint32"), "interval_seconds": (5, "positive"),
    "status": (7, "positive"),
}
HISTORY_FIELDS = {
    "interval_start_ticks": (3, "uint32"), "octets_counter32": (5, "counter32"),
    "packets_counter32": (6, "counter32"), "utilization_raw": (15, "uint32"),
}
MAX_CONTROL_ROWS = 128
MAX_HISTORY_ROWS = 512
PREVIEW_ROWS = 5


def parse_rows(base, raw, kind, dimensions):
    """Strictly join exact OID indices; duplicates invalidate that column."""
    result = {}
    seen = set()
    for oid, value in raw:
        oid = str(oid).lstrip(".")
        if not oid.startswith(base + "."):
            continue
        parts = oid[len(base)+1:].split(".")
        if len(parts) != dimensions or not all(
                p.isascii() and p.isdecimal() and len(p) <= 10 for p in parts):
            continue
        key = tuple(int(p) for p in parts)
        if not 1 <= key[0] <= 65535 or any(not 1 <= k <= 2147483647 for k in key):
            continue
        if key in seen:
            return {}, "ambiguous"
        seen.add(key)
        if kind == "oid":
            parsed = str(value).lstrip(".")
            if not all(p.isascii() and p.isdecimal() and len(p) <= 10 for p in parsed.split(".")):
                continue
        else:
            parsed = parse_value(value, kind)
        if parsed is not None:
            result[key] = parsed
    return result, "ok" if result else "no_valid_values"


def history_points(samples, interval):
    """Prepare graph data without assuming counter wrap or absolute wall time."""
    valid_interval = type(interval) is int and 1 <= interval <= 3600
    points = []
    for pos, sample in enumerate(samples):
        # A rate needs corroborated interval spacing; a missing neighbour
        # or changed interval is not evidence for the configured duration.
        neighbors = []
        if pos:
            neighbors.append((samples[pos - 1], sample))
        if pos + 1 < len(samples):
            neighbors.append((sample, samples[pos + 1]))
        matching = valid_interval and any(
            b["sample_index"] - a["sample_index"] == 1
            and (b["interval_start_ticks"] - a["interval_start_ticks"]) % (2**32) == interval * 100
            for a, b in neighbors)
        octets = sample.get("octets_counter32")
        util = sample.get("utilization_raw")
        points.append({
            "sample_index": sample["sample_index"],
            "minimum_rate_mbps": round(int(octets) * 8 / interval / 1_000_000, 6)
                if matching and octets is not None else None,
            "utilization_percent": util / 100 if type(util) is int and 0 <= util <= 10000 else None,
        })
    return points


async def collect_rmon(read_column, *, if_index=None):
    statuses = {}
    semaphore = asyncio.Semaphore(3)

    async def collect(prefix, fields, dimensions, limit):
        async def read(field, number, kind):
            base = f"{prefix}.{number}"
            async with semaphore:
                raw, status = await read_column(base, limit)
            values = {}
            if status == "ok":
                values, status = parse_rows(base, raw, kind, dimensions)
            statuses[field] = status
            return field, values
        columns = await asyncio.gather(*(read(field, *spec) for field, spec in fields.items()))
        rows = {}
        for field, values in columns:
            for index, value in values.items():
                rows.setdefault(index, {})[field] = value
        return rows

    controls = await collect(CONTROL, CONTROL_FIELDS, 1, MAX_CONTROL_ROWS)
    result = {"source": "rmon_mib_rfc2819", "observed_at": datetime.now(timezone.utc).isoformat(),
              "columns": statuses, "history_controls": []}
    active = set()
    for (index,), values in sorted(controls.items()):
        row = {"history_index": index, **values}
        source = values.get("data_source", "")
        if source.startswith(IF_INDEX):
            suffix = source[len(IF_INDEX):]
            if suffix.isascii() and suffix.isdecimal() and len(suffix) <= 10 and 0 < int(suffix) < 2**31:
                row["if_index"] = int(suffix)
        if if_index is not None and row.get("if_index") != if_index:
            continue
        if row.get("status") == 1:
            active.add(index)
        result["history_controls"].append(row)
    if not controls:
        result["result"] = "no_readable_history_controls"
        return result
    if not active:
        result["result"] = ("no_history_for_port" if if_index is not None and not result["history_controls"]
                            else "no_valid_history_controls")
        return result
    history = await collect(HISTORY, HISTORY_FIELDS, 2, MAX_HISTORY_ROWS)
    for row in result["history_controls"]:
        index = row["history_index"]
        if index not in active:
            continue
        # Preview only: no wall-clock reconstruction, rate inference, or RX/TX split.
        samples = [{"sample_index": sample, **values}
                   for (control, sample), values in sorted(history.items())
                   if control == index and "interval_start_ticks" in values]
        row["observed_sample_count"] = len(samples)
        row["sample_preview"] = samples[-PREVIEW_ROWS:]
        if if_index is not None:
            row["points"] = history_points(samples, row.get("interval_seconds"))
    result["result"] = ("history_observed" if any(row.get("observed_sample_count", 0)
                                                 for row in result["history_controls"])
                        else "no_readable_history_samples")
    result["observed_at"] = datetime.now(timezone.utc).isoformat()
    return result


async def async_rmon_session(engine, user, target, *, if_index=None):
    async def read(base, limit):
        return await async_read_bulk_column(
            engine, user, target, base, timeout=2, max_rows=limit)
    return await collect_rmon(read, if_index=if_index)


async def async_rmon_diagnostics(coordinators, entry_id, requested_mac, if_index=None):
    if if_index is not None and (type(if_index) is not int or not 1 <= if_index < 2**31):
        return {"result": "invalid_if_index"}
    # A card without an explicit entry can resolve only one unique eligible
    # switch identity across entries. Manual diagnostics retain prior behavior.
    if if_index is not None and not entry_id and len(coordinators) > 1:
        matches = [key for key in coordinators
                   if select_target(coordinators, key, requested_mac)[3] is None]
        if len(matches) != 1:
            return {"result": "invalid_entry"}
        entry_id = matches[0]
    coordinator, ip, settings, error = select_target(coordinators, entry_id, requested_mac)
    if error:
        return {"result": error}
    mac = normalize_mac(requested_mac)
    if (coordinator.data or {}).get(mac, {}).get("device_type") != "switch":
        return {"result": "not_verified_switch"}
    if coordinator._snmp_scan_lock.locked():
        return {"result": "snmp_busy"}
    async with coordinator._snmp_scan_lock:
        try:
            async def session(engine, user, target):
                return await async_rmon_session(engine, user, target, if_index=if_index)

            result = await asyncio.to_thread(lambda: asyncio.run(
                _read_monitoring(ip, settings, session_reader=session, scan_timeout=12)))
        except Exception:
            return {"result": "snmp_error"}
    current, current_ip, current_settings, error = select_target(coordinators, entry_id, requested_mac)
    if (error or current is not coordinator or current_ip != ip or current_settings != settings
            or (coordinator.data or {}).get(mac, {}).get("device_type") != "switch"):
        return {"result": "target_changed"}
    return {"mac": mac, "ip_address": str(ip), **({"if_index": if_index} if if_index is not None else {}), **result}
