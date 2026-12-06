"""On-demand read-only RFC 2819 history capability and sample diagnostics."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from time import monotonic, time

from .snmp_columns import async_read_bulk_column
from .switch_monitoring import SYS_UPTIME, _read_monitoring, select_target, parse_value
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
            "interval_start_ticks": sample["interval_start_ticks"],
            "minimum_rate_mbps": round(int(octets) * 8 / interval / 1_000_000, 6)
                if matching and octets is not None else None,
            "utilization_percent": util / 100 if type(util) is int and 0 <= util <= 10000 else None,
        })
    return points


def summarize_points(points):
    """Only valid observations contribute; missing values never become zero."""
    stats = {}
    for key in ("minimum_rate_mbps", "utilization_percent"):
        values = [point[key] for point in points if point[key] is not None]
        if values:
            stats[key] = {"min": min(values), "mean": sum(values) / len(values),
                          "max": max(values), "count": len(values)}
    return stats


def apply_time_axis(result, before, after, *, before_status=None, after_status=None):
    """Reconstruct estimated UTC sample starts only within a consistent uptime epoch.

    Each anchor is (uptime ticks, UTC midpoint seconds, monotonic midpoint seconds,
    request round-trip seconds). Never infer a TimeTicks rollover or reset.
    Keep strict uptime/epoch checks; isolate uncertain intervals within a valid epoch.
    """
    diagnostics = {
        "before_status": before_status or ("ok" if before is not None else "unavailable"),
        "after_status": after_status or ("ok" if after is not None else "unavailable"),
    }
    result["time_diagnostics"] = diagnostics
    for name, anchor in (("before", before), ("after", after)):
        if anchor is not None:
            ticks, wall, _, rtt = anchor
            diagnostics[name] = {
                "uptime_ticks": ticks,
                "uptime_seconds": ticks / 100,
                "sampled_at": datetime.fromtimestamp(wall, timezone.utc).isoformat(),
                "round_trip_seconds": round(rtt, 6),
            }
    reason = None
    if before is None or after is None:
        reason = "uptime_anchor_missing"
    else:
        a, aw, am, ar = before
        b, bw, bm, br = after
        elapsed = bm - am
        diagnostics.update({
            "elapsed_monotonic_seconds": round(elapsed, 6),
            "elapsed_uptime_seconds": (b-a)/100,
            "uptime_elapsed_difference_seconds": round((b-a)/100-elapsed, 6),
            "wall_clock_difference_seconds": round(bw-aw-elapsed, 6),
            "allowed_uptime_difference_seconds": 1 + (ar+br)/2,
        })
        if b < a:
            reason = "uptime_decreased"
        elif elapsed < 0:
            reason = "monotonic_time_decreased"
        elif ar > 1 or br > 1:
            reason = "uptime_round_trip_too_long"
        elif abs((b-a)/100 - elapsed) > 1 + (ar+br)/2:
            reason = "uptime_elapsed_mismatch"
        elif abs(bw-aw-elapsed) > 1:
            reason = "wall_clock_changed"
    diagnostics["anchor_result"] = reason or "ok"

    for row in result.get("history_controls", []):
        points = row.get("points", [])
        interval = row.get("interval_seconds")
        ticks = [point["interval_start_ticks"] for point in points]
        detail = {"sample_count": len(points), "interval_seconds": interval}
        row["time_diagnostics"] = detail
        if ticks:
            detail.update({"first_sample_index": points[0]["sample_index"],
                           "last_sample_index": points[-1]["sample_index"],
                           "first_interval_start_ticks": ticks[0],
                           "last_interval_start_ticks": ticks[-1]})
            if after is not None:
                detail["last_sample_age_seconds"] = (after[0]-ticks[-1])/100
                detail["first_sample_age_seconds"] = (after[0]-ticks[0])/100
        if reason:
            detail["result"] = reason
            continue
        if not points or type(interval) is not int or not 1 <= interval <= 3600:
            detail["result"] = "missing_samples_or_invalid_interval"
            continue
        detail.update({"minimum_last_sample_age_seconds": interval-1,
                       "maximum_last_sample_age_seconds": 2*interval+15,
                       "maximum_first_sample_age_seconds": (MAX_HISTORY_ROWS+2)*interval})
        mismatch_count = 0
        exact_count = 0
        uncertain = set()
        overlapping = False
        for o, n, previous, current in zip(ticks, ticks[1:], points, points[1:]):
            expected = (current["sample_index"]-previous["sample_index"])*interval*100
            if n-o == expected:
                exact_count += 1
            else:
                mismatch_count += 1
                # A longer spacing may be a pause or a longer measurement.
                # Neither interpretation is proven. Suppress the preceding
                # interval rather than divide by an invented duration.
                uncertain.add(previous["sample_index"])
                if n-o < expected or expected <= 0:
                    overlapping = True
                if "first_spacing_mismatch" not in detail:
                    detail["first_spacing_mismatch"] = {
                        "previous_sample_index": previous["sample_index"],
                        "current_sample_index": current["sample_index"],
                        "actual_ticks": n-o,
                        "expected_ticks": expected,
                    }
        detail["spacing_mismatch_count"] = mismatch_count
        if ticks[-1] > b:
            detail["result"] = "sample_ahead_of_uptime"
        elif b-ticks[-1] > (2*interval+15)*100:
            detail["result"] = "last_sample_too_old"
        elif b-ticks[0] > (MAX_HISTORY_ROWS+2)*interval*100:
            detail["result"] = "first_sample_too_old"
        elif overlapping or (mismatch_count and not exact_count):
            # Do not map overlapping/reversed timestamps, or a wholly
            # uncorroborated series, onto a plausible-looking time axis.
            detail["result"] = "sample_spacing_mismatch"
        else:
            incomplete = b-ticks[-1] < interval*100-100
            if incomplete and len(points) == 1:
                detail["result"] = "last_sample_too_recent"
                continue
            for point in points:
                point["timestamp_ms"] = round((bw-(b-point["interval_start_ticks"])/100)*1000)
                quality = ("completion_unconfirmed" if incomplete and point is points[-1]
                           else "interval_spacing_uncertain" if point["sample_index"] in uncertain
                           else "ok")
                point["time_quality"] = quality
                if quality != "ok":
                    point["minimum_rate_mbps"] = None
                    point["utilization_percent"] = None
            completed = [point for point in points if point["time_quality"] == "ok"]
            if not completed:
                # A timestamp alone must not create a graph of inferred data.
                for point in points:
                    point.pop("timestamp_ms", None)
                row["statistics"] = summarize_points(points)
                detail["result"] = "no_confirmed_intervals"
                continue
            row["time_axis"] = "estimated_sys_uptime"
            row["period_start_ms"] = completed[0]["timestamp_ms"]
            row["period_end_ms"] = min(completed[-1]["timestamp_ms"] + interval*1000,
                                       round(bw*1000))
            row["statistics"] = summarize_points(points)
            detail["uncertain_interval_count"] = len(uncertain)
            detail["unconfirmed_completion_count"] = int(incomplete)
            detail["result"] = "partial" if uncertain or incomplete else "ok"


async def collect_rmon(read_column, *, if_index=None, controls_only=False):
    statuses = {}
    semaphore = asyncio.Semaphore(3)

    async def collect(prefix, fields, dimensions, limit, *, control_index=None,
                      column_statuses=None):
        target_statuses = statuses if column_statuses is None else column_statuses

        async def read(field, number, kind):
            base = f"{prefix}.{number}"
            # Walk only this recording's OID subtree when its index is known.
            # Keep parsing the full two-part history index against the column OID.
            subtree = base if control_index is None else f"{base}.{control_index}"
            async with semaphore:
                raw, status = await read_column(subtree, limit)
            values = {}
            if status == "ok":
                values, status = parse_rows(base, raw, kind, dimensions)
                if control_index is not None:
                    values = {key: value for key, value in values.items()
                              if key[0] == control_index}
                    if not values and status == "ok":
                        status = "no_valid_values"
            target_statuses[field] = status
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
    if controls_only:
        result["result"] = ("controls_observed" if statuses.get("data_source") == "ok"
                            and statuses.get("status") == "ok"
                            else "no_readable_history_controls")
        return result
    if not controls:
        result["result"] = "no_readable_history_controls"
        return result
    if not active:
        result["result"] = ("no_history_for_port" if if_index is not None and not result["history_controls"]
                            else "no_valid_history_controls")
        return result
    # For an unfiltered diagnostic retain the bounded, single table walk.
    # A selected port must not depend on unrelated recordings fitting in it.
    history = (await collect(HISTORY, HISTORY_FIELDS, 2, MAX_HISTORY_ROWS)
               if if_index is None else None)
    scoped_statuses = []
    for row in result["history_controls"]:
        index = row["history_index"]
        if index not in active:
            continue
        if if_index is not None:
            row_statuses = {}
            history = await collect(HISTORY, HISTORY_FIELDS, 2, MAX_HISTORY_ROWS,
                                    control_index=index, column_statuses=row_statuses)
            row["history_columns"] = row_statuses
            scoped_statuses.append(row_statuses)
        # Preserve the raw preview independently of time-axis quality.
        samples = [{"sample_index": sample, **values}
                   for (control, sample), values in sorted(history.items())
                   if control == index and "interval_start_ticks" in values]
        row["observed_sample_count"] = len(samples)
        row["sample_preview"] = samples[-PREVIEW_ROWS:]
        if if_index is not None:
            row["points"] = history_points(samples, row.get("interval_seconds"))
            row["statistics"] = summarize_points(row["points"])
            row["time_axis"] = "sample_index"
    # Preserve the top-level diagnostic contract. Distinct outcomes across
    # recordings are explicit; exact outcomes remain on each recording.
    if scoped_statuses:
        for field in HISTORY_FIELDS:
            outcomes = {columns[field] for columns in scoped_statuses}
            statuses[field] = next(iter(outcomes)) if len(outcomes) == 1 else "mixed"
    result["result"] = ("history_observed" if any(row.get("observed_sample_count", 0)
                                                 for row in result["history_controls"])
                        else "no_readable_history_samples")
    result["observed_at"] = datetime.now(timezone.utc).isoformat()
    return result


async def async_rmon_session(engine, user, target, *, if_index=None, controls_only=False):
    async def read(base, limit):
        return await async_read_bulk_column(
            engine, user, target, base, timeout=2, max_rows=limit)
    if if_index is None or controls_only:
        return await collect_rmon(read, if_index=if_index, controls_only=controls_only)
    from pysnmp.hlapi.v3arch.asyncio import ContextData, ObjectIdentity, ObjectType, get_cmd

    async def anchor():
        try:
            w0, m0 = time(), monotonic()
            error, status, _, bindings = await asyncio.wait_for(
                get_cmd(engine, user, target, ContextData(),
                        ObjectType(ObjectIdentity(SYS_UPTIME)), lookupMib=False), 1)
            w1, m1 = time(), monotonic()
            if error or status:
                return None, "snmp_error"
            if abs((w1-w0)-(m1-m0)) > 0.25:
                return None, "wall_clock_changed"
            for oid, raw in bindings:
                if str(oid).lstrip(".") == SYS_UPTIME:
                    value = parse_value(raw, "uint32")
                    if value is not None:
                        return (value, (w0+w1)/2, (m0+m1)/2, m1-m0), "ok"
                    return None, "invalid_uptime"
            return None, "missing_uptime_oid"
        except TimeoutError:
            return None, "timeout"
        except Exception:
            return None, "snmp_error"

    before, before_status = await anchor()
    result = await collect_rmon(read, if_index=if_index)
    if result.get("result") == "history_observed":
        after, after_status = await anchor()
        apply_time_axis(result, before, after,
                        before_status=before_status, after_status=after_status)
    return result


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
    from .snmp_guard import async_guarded_snmp, SnmpDeferred, SnmpTargetChanged
    host = dict(coordinator.data[mac])
    scan_timeout = 14 if if_index is not None else 12

    async def session(engine, user, target):
        return await async_rmon_session(engine, user, target, if_index=if_index)

    async def operation():
        return await asyncio.to_thread(lambda: asyncio.run(
            _read_monitoring(ip, settings, session_reader=session, scan_timeout=scan_timeout)))

    try:
        result = await async_guarded_snmp(coordinator, mac, host, settings, operation,
            timeout=scan_timeout+2,
            validate=lambda: (coordinator.data or {}).get(mac, {}).get("device_type") == "switch")
    except SnmpDeferred:
        return {"result": "snmp_busy"}
    except SnmpTargetChanged:
        return {"result": "target_changed"}
    except TimeoutError:
        return {"result": "timeout"}
    except Exception:
        return {"result": "snmp_error"}
    current, current_ip, current_settings, error = select_target(coordinators, entry_id, requested_mac)
    if (error or current is not coordinator or current_ip != ip or current_settings != settings
            or (coordinator.data or {}).get(mac, {}).get("device_type") != "switch"):
        return {"result": "target_changed"}
    return {"mac": mac, "ip_address": str(ip), **({"if_index": if_index} if if_index is not None else {}), **result}
