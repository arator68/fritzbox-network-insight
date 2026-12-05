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


def build_health_view(hosts, records, signals, *, router, scan_ok, enabled_snmp):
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
