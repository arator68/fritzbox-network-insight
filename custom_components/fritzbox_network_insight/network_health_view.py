"""Conservative health projection of already observed network data."""
from datetime import datetime
from math import isfinite

SOURCE_NAMES = ("tr064", "mesh", "snmp", "fdb", "live_port", "icmp", "wlan", "tplink")
COMPONENT_TYPES = {"router", "switch", "repeater", "access_point"}
RESULTS = {"success", "pending", "failed", "no_response", "no_observations",
           "discarded", "incomplete", "not_accepted", "mac_not_verified"}


def _stamp(value):
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value)
        return value if dt.utcoffset() is not None else None
    except ValueError:
        return None


def _result(row):
    value = row.get("result")
    return value if isinstance(value, str) and value in RESULTS else "unknown"


def _reading(row):
    result = {"result": _result(row)}
    for key in ("last_attempt", "last_completed", "last_success"):
        if (value := _stamp(row.get(key))) is not None:
            result[key] = value
    duration = row.get("duration_seconds")
    if (type(duration) in (int, float) and isfinite(duration) and duration >= 0):
        result["duration_seconds"] = duration
    return result


def _summary(rows):
    counts = {}
    successes = []
    for row in rows:
        result = _result(row)
        counts[result] = counts.get(result, 0) + 1
        if (stamp := _stamp(row.get("last_success"))) is not None:
            successes.append(stamp)
    return {"count": len(rows), "results": counts,
            "last_success": max(successes, key=datetime.fromisoformat) if successes else None}


PORT_COUNTERS = ("if_in_errors", "if_out_errors", "if_in_discards", "if_out_discards", "dot3_fcs_errors")


def build_port_health(hosts, monitoring, enabled_snmp, scan_ok):
    """Report observed increments, never sum overlapping error counters."""
    items = []
    observed_switches = unknown_switches = 0
    for mac in sorted(enabled_snmp):
        host = hosts.get(mac, {})
        if host.get("device_type") != "switch":
            continue
        snapshot = monitoring.get(mac, {})
        if (not scan_ok or snapshot.get("result") not in {"ok", "partial"}
                or snapshot.get("monitoring_refresh_status") != "observed"
                or not snapshot.get("interfaces")):
            unknown_switches += 1
            continue
        observed_switches += 1
        for index, row in sorted(snapshot["interfaces"].items()):
            if row.get("interface_scope") != "physical_connector":
                continue
            if row.get("if_oper_status") == "down" or row.get("if_admin_status") == "down":
                continue
            counters = {}
            if row.get("if_oper_status") == "up" and row.get("if_admin_status") == "up":
                for field, sample in snapshot.get("port_error_intervals", {}).get(index, {}).items():
                    if field not in PORT_COUNTERS:
                        continue
                    delta, seconds = sample.get("delta"), sample.get("sample_seconds")
                    if (type(delta) is int and 0 <= delta < 2 ** 32
                            and type(seconds) in (int, float) and isfinite(seconds)
                            and 1 <= seconds <= 180):
                        counters[field] = {"delta": delta, "sample_seconds": seconds}
            # FCS is an optional additional counter, not independent of RX errors.
            expected = set(PORT_COUNTERS[:4])
            if row.get("dot3_fcs_errors") is not None:
                expected.add("dot3_fcs_errors")
            complete = expected.issubset(counters)
            status = "warning" if any(v["delta"] > 0 for v in counters.values()) else "ok" if complete else "unknown"
            items.append({"mac": mac, "name": host.get("display_name") or host.get("name") or mac,
                          "if_index": index, "interface": row.get("if_name") or row.get("if_description") or str(index),
                          "status": status, "complete": complete, "counters": counters,
                          "observed_at": _stamp(snapshot.get("completed_at"))})
    return {"total": len(items), "warning": sum(x["status"] == "warning" for x in items),
            "ok": sum(x["status"] == "ok" for x in items),
            "unknown": sum(x["status"] == "unknown" for x in items),
            "partial": sum(not x["complete"] for x in items),
            "observed_switches": observed_switches, "unknown_switches": unknown_switches,
            "items": items}


def build_link_health(hosts, monitoring, enabled_snmp, scan_ok, *, window_seconds, warning_changes):
    """Display observed physical link transitions, not a diagnosis of a bad cable."""
    items = []
    observed_switches = unknown_switches = 0
    for mac in sorted(enabled_snmp):
        host = hosts.get(mac, {})
        if host.get("device_type") != "switch":
            continue
        snapshot = monitoring.get(mac, {})
        if (not scan_ok or snapshot.get("result") not in {"ok", "partial"}
                or snapshot.get("monitoring_refresh_status") != "observed"
                or not snapshot.get("interfaces")):
            unknown_switches += 1
            continue
        observed_switches += 1
        for index, row in sorted(snapshot["interfaces"].items()):
            if (row.get("interface_scope") != "physical_connector"
                    or row.get("if_admin_status") == "down"):
                continue
            link = row.get("if_oper_status")
            link = link if link in {"up", "down"} else None
            observation = snapshot.get("port_link_stability", {}).get(index, {})
            count, elapsed = observation.get("changes"), observation.get("observed_seconds")
            valid = (row.get("if_admin_status") == "up" and link is not None
                     and type(count) is int and count >= 0
                     and type(elapsed) is int and 0 <= elapsed <= window_seconds)
            status = ("warning" if count >= warning_changes else
                      "ok" if elapsed >= window_seconds else "observing") if valid else "unknown"
            items.append({"mac": mac, "name": host.get("display_name") or host.get("name") or mac,
                          "if_index": index, "interface": row.get("if_name") or row.get("if_description") or str(index),
                          "link": link, "status": status, "changes": count if valid else None,
                          "observed_seconds": elapsed if valid else None,
                          "last_change_observed_at": _stamp(observation.get("last_change_observed_at")) if valid else None,
                          "observed_at": _stamp(snapshot.get("completed_at"))})
    return {"total": len(items), "window_seconds": window_seconds, "warning_changes": warning_changes,
            **{status: sum(x["status"] == status for x in items)
               for status in ("warning", "ok", "observing", "unknown")},
            "observed_switches": observed_switches, "unknown_switches": unknown_switches,
            "items": items}


def assess_wlan_signal(rows, classify):
    """Treat zero percent as unconfirmed unless the same read reports a live rate.

    Keep the existing classifier and source ordering. Do not fall back to an
    older or different source when the selected measurement is ambiguous.
    """
    signal = classify(rows)
    if not signal or signal.get("derived_grade"):
        return signal
    observation = signal.get("observation") or {}
    if observation.get("value") != 0:
        return signal
    field = observation.get("field")
    speeds = {
        "wifi_signal_strength": {"wifi_speed_mbps", "wifi_speed_rx_mbps"},
        "repeater_tr064_wifi_signal_strength": {
            "repeater_tr064_wifi_speed_mbps", "repeater_tr064_wifi_speed_rx_mbps"},
    }.get(field, set())
    source = observation.get("source")
    stamp = _stamp(observation.get("observed_at"))
    if not isinstance(source, str) or not source or stamp is None:
        return None
    if any(row.get("field") in speeds and row.get("source") == source
           and row.get("observed_at") == stamp
           and type(row.get("value")) in (int, float)
           and isfinite(row["value"]) and row["value"] > 0 for row in rows):
        return signal
    return None


def build_health_view(hosts, records, signals, *, router, scan_ok, enabled_snmp, monitoring=None):
    """No I/O, no inferred topology, no cumulative success-rate claim.

    Pending/absent data stays unknown; optional ICMP absence is not a network
    failure. All results and signal values describe published observations,
    not a live availability guarantee.
    """
    components, fdb, weak = [], [], []
    wlan_total = wlan_measured = 0
    for mac, host in sorted(hosts.items()):
        kind = "router" if mac == router else str(host.get("device_type") or "").strip().lower().replace(" ", "_")
        active = host.get("status_active", host.get("active"))
        online = active if scan_ok and isinstance(active, bool) else None
        name = host.get("display_name") or host.get("name") or mac
        if kind in COMPONENT_TYPES:
            components.append({"mac": mac, "name": name, "kind": kind, "online": online})
        if kind == "switch" and mac in enabled_snmp:
            fdb.append({"mac": mac, "name": name, **_reading(records.get("fdb", {}).get(mac, {}))})
        interface = str(host.get("interface_type") or "").strip().lower()
        if online is not True or interface not in {"802.11", "wlan", "wifi", "wi-fi"}:
            continue
        wlan_total += 1
        signal = signals.get(mac) or {}
        observation = signal.get("observation") or {}
        quality, value = signal.get("quality"), observation.get("value")
        if quality not in ("good", "fair", "poor") or type(value) not in (int, float) or not isfinite(value):
            continue
        wlan_measured += 1
        if quality == "poor":
            weak.append({"mac": mac, "name": name, "value": value,
                         "unit": "dBm" if signal.get("derived_grade") else "%",
                         "observed_at": _stamp(observation.get("observed_at"))})
    return {
        "schema_version": 1,
        "port_health": build_port_health(hosts, monitoring or {}, enabled_snmp, scan_ok),
        "host_scan_ok": scan_ok is True,
        "router": _reading(records.get("tr064", {}).get("router", {})),
        "components": {"items": components, "total": len(components),
                       "online": sum(row["online"] is True for row in components),
                       "offline": sum(row["online"] is False for row in components),
                       "unknown": sum(row["online"] is None for row in components)},
        "fdb": {"items": fdb, "total": len(fdb),
                "successful": sum(row["result"] == "success" for row in fdb)},
        "wlan": {"online": wlan_total if scan_ok else None,
                 "measured": wlan_measured if scan_ok else None,
                 "poor": len(weak) if scan_ok else None, "items": weak},
        "sources": [{"source": source, **_summary(list(records.get(source, {}).values()))}
                    for source in SOURCE_NAMES],
    }
