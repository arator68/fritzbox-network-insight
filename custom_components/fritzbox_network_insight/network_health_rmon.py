"""Conservative health projection of existing RMON cache observations, no I/O."""
from datetime import datetime, timezone
from math import isfinite

HIGH_PERCENT = 80
WINDOW_SECONDS = 300
# Twice the existing 300 s history polling interval plus 60 s tolerance.
HISTORY_MAX_AGE = 660


def _number(value):
    return type(value) in (int, float) and isfinite(value)


def _unknown():
    return {"status": "unknown", "total": 0, "warning": 0, "ok": 0,
            "unknown": 0, "without_controls": 0, "unknown_switches": 0,
            "threshold_percent": HIGH_PERCENT, "window_seconds": WINDOW_SECONDS,
            "items": []}


def assess_control(row, now_ms):
    """Use a contiguous suffix of verified, completed RMON buckets.

    Never fill gaps, combine recordings, extrapolate bucket values or interpret
    an average as the instantaneous utilization within a bucket.
    """
    interval = row.get("interval_seconds")
    if (row.get("status") != 1 or row.get("time_axis") != "estimated_sys_uptime"
            or row.get("time_diagnostics", {}).get("result") not in {"ok", "partial"}
            or row.get("history_columns", {}).get("utilization_raw") != "ok"
            or type(interval) is not int or not 1 <= interval <= 3600):
        return None
    points = row.get("points", ())
    if not isinstance(points, list) or not points:
        return None
    step = interval * 1000
    # The existing time-axis validator identifies the latest confirmed bucket.
    # An unconfirmed trailing bucket is not yet a measurement.
    suffix = []
    for point in reversed(points):
        if not isinstance(point, dict):
            return None
        if not suffix and point.get("time_quality") == "completion_unconfirmed":
            continue
        start, value, index = (point.get("timestamp_ms"), point.get("utilization_percent"),
                               point.get("sample_index"))
        if (point.get("time_quality") != "ok" or type(start) is not int
                or type(index) is not int or not _number(value) or not 0 <= value <= 100):
            break
        if suffix and (suffix[-1]["timestamp_ms"] - start != step
                       or suffix[-1]["sample_index"] - index != 1):
            break
        suffix.append(point)
    if not suffix:
        return None
    end = suffix[0]["timestamp_ms"] + step
    if not 0 <= now_ms - end <= HISTORY_MAX_AGE * 1000:
        return None
    values = []
    for point in suffix:
        values.append(point["utilization_percent"])
        if len(values) >= 2 and len(values) * interval >= WINDOW_SECONDS:
            break
    enough = len(values) >= 2 and len(values) * interval >= WINDOW_SECONDS
    status = ("warning" if all(value >= HIGH_PERCENT for value in values) else "ok") if enough else "unknown"
    return {"status": status, "sample_count": len(values),
            "coverage_seconds": len(values) * interval, "interval_seconds": interval,
            "latest_percent": values[0], "peak_percent": max(values),
            "mean_percent": round(sum(values) / len(values), 2),
            "period_end_ms": end, "history_index": row.get("history_index")}


def build_rmon_health(hosts, monitoring, enabled_snmp, scan_ok, cache, *, now_mono, now_ms,
                      control_max_age):
    """Read cache fields and current target generations without mutating cache."""
    output = _unknown()
    if not scan_ok or cache is None or cache.closed:
        return output
    targets = cache.targets()
    items = []
    for mac in sorted(enabled_snmp):
        host = hosts.get(mac, {})
        if host.get("device_type") != "switch":
            continue
        control = cache.controls.get(mac)
        if (mac not in targets or cache.generations.get(mac) != targets[mac]
                or control is None or not 0 <= now_mono - control[0] < control_max_age
                or cache.attempts.get((mac, None), control[0]) > control[0]):
            output["unknown_switches"] += 1
            continue
        controls = control[1]
        if (controls.get("result") != "controls_observed"
                or controls.get("columns", {}).get("data_source") != "ok"
                or controls.get("columns", {}).get("status") != "ok"):
            output["unknown_switches"] += 1
            continue
        active = {}
        for row in controls.get("history_controls", ()):
            if (row.get("status") == 1 and type(row.get("if_index")) is int
                    and type(row.get("history_index")) is int):
                active.setdefault(row["if_index"], {})[row["history_index"]] = row
        if not active:
            output["without_controls"] += 1
        switch = monitoring.get(mac, {})
        interfaces = switch.get("interfaces", {}) if switch.get("monitoring_refresh_status") == "observed" else {}
        for index, known in sorted(active.items()):
            row = interfaces.get(index, {})
            item = {"mac": mac, "name": host.get("display_name") or host.get("name") or mac,
                    "if_index": index, "interface": row.get("if_name") or row.get("if_description"),
                    "status": "unknown"}
            history = cache.history.get((mac, index))
            if (history is not None and 0 <= now_mono - history[0] <= HISTORY_MAX_AGE
                    and cache.attempts.get((mac, index), history[0]) <= history[0]
                    and history[1].get("result") == "history_observed"
                    and history[1].get("time_diagnostics", {}).get("anchor_result") == "ok"):
                candidates = []
                for recording in history[1].get("history_controls", ()):
                    config = known.get(recording.get("history_index"))
                    if (config is None or recording.get("if_index") != index
                            or recording.get("data_source") != config.get("data_source")
                            or recording.get("interval_seconds") != config.get("interval_seconds")):
                        continue
                    assessment = assess_control(recording, now_ms)
                    if assessment is not None:
                        candidates.append(assessment)
                if candidates:
                    # Prefer assessable recent recordings, then finest resolution.
                    # Never combine or double count multiple controls on one interface.
                    best = max(candidates, key=lambda x: (x["status"] != "unknown",
                               x["period_end_ms"], -x["interval_seconds"], -x["history_index"]))
                    item.update(best)
            items.append(item)
    output.update(items=items, total=len(items))
    for status in ("warning", "ok", "unknown"):
        output[status] = sum(row["status"] == status for row in items)
    output["status"] = ("warning" if output["warning"] else "unknown"
                        if output["unknown"] or output["unknown_switches"] or not items else "ok")
    return output
