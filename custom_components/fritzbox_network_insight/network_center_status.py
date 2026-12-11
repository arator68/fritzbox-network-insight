"""Read-only status projection for the map; no scheduling or sensor changes."""
from collections.abc import Mapping
from datetime import datetime, timezone

from .network_health_freshness import build_freshness, GRACE_SECONDS
from .const import DEFAULT_SCAN_INTERVAL


def build_map_status(hosts, records, enabled_snmp, now):
    """Reuse the health freshness policy and assess each configured target."""
    # Include configured targets not yet discovered: they cannot count as success.
    targets = set(enabled_snmp)
    items = build_freshness(hosts, records, targets, now)["items"]
    snmp = {row["target"]: row for row in items if row["source"] == "snmp"}
    mesh = next(row for row in items if row["source"] == "mesh")

    def state(row):
        result = row.get("result")
        if result in {"failed", "no_response", "incomplete", "not_accepted",
                      "mac_not_verified"}:
            return "failed"
        if row.get("status") == "stale":
            return "stale"
        if result == "pending":
            return "pending"
        if result == "success" and row.get("status") == "fresh":
            return "success"
        return "unknown"

    target_rows = []
    for mac in sorted(targets):
        row = snmp.get(mac, {})
        host = hosts.get(mac, {})
        target_rows.append({
            "name": host.get("display_name") or host.get("name") or mac,
            "state": state(row),
            "result": row.get("result", "unknown"),
        })
    states = [row["state"] for row in target_rows]
    if not states:
        aggregate = "not_configured"
    elif all(s == "success" for s in states):
        aggregate = "success"
    elif all(s == "failed" for s in states):
        aggregate = "failed"
    elif all(s == "stale" for s in states):
        aggregate = "stale"
    elif all(s == "unknown" for s in states):
        aggregate = "unknown"
    elif all(s in {"success", "pending"} for s in states):
        aggregate = "pending"
    else:
        aggregate = "partial"
    stamps = [snmp.get(mac, {}).get("last_success") for mac in targets]
    # Oldest successful target, only if every target has valid evidence.
    from .network_health_freshness import timestamp
    oldest = min(stamps, key=timestamp) if stamps and all(timestamp(s) for s in stamps) else None
    return {
        "snmp": {"state": aggregate, "last_success": oldest,
                 "successful": states.count("success"), "total": len(states),
                 "targets": target_rows},
        "avm": {"state": state(mesh), "last_success": mesh.get("last_success")},
    }


def build_wan_status(metrics, observed_at, now, available):
    """Report router WAN session only, never infer internet reachability."""
    result = {"state": "unknown", "last_success": None}
    if not available or not isinstance(observed_at, datetime) or observed_at.utcoffset() is None:
        return result
    value = (metrics or {}).get("wan_connection_status")
    states = {"connected": "connected", "disconnected": "disconnected",
              "connecting": "pending", "disconnecting": "pending",
              "pendingdisconnect": "pending", "authenticating": "pending",
              "unconfigured": "not_configured"}
    if value not in states:
        return result
    age = (now - observed_at).total_seconds()
    if age < 0:
        return result
    limit = 2 * DEFAULT_SCAN_INTERVAL.total_seconds() + GRACE_SECONDS
    return {"state": "stale" if age > limit else states[value],
            "last_success": observed_at.isoformat()}


def build_wan_traffic(metrics, observed_at, now, available):
    """Project measured router byte rates to decimal Mbit/s, never sum LAN ports."""
    result = {"rx_mbps": None, "tx_mbps": None, "observed_at": None, "state": "unknown"}
    if not available or not isinstance(observed_at, datetime) or observed_at.utcoffset() is None:
        return result
    age = (now - observed_at).total_seconds()
    if age < 0:
        return result
    if age > 2 * DEFAULT_SCAN_INTERVAL.total_seconds() + GRACE_SECONDS:
        return {**result, "state": "stale", "observed_at": observed_at.isoformat()}
    for key, field in (("download_rate", "rx_mbps"), ("upload_rate", "tx_mbps")):
        value = (metrics or {}).get(key)
        if type(value) is int and value >= 0:
            try:
                rate = value * 8 / 1_000_000
            except OverflowError:
                continue
            if rate < float("inf"):
                result[field] = rate
    count = sum(result[key] is not None for key in ("rx_mbps", "tx_mbps"))
    if count:
        result.update(observed_at=observed_at.isoformat(), state="success" if count == 2 else "partial")
    return result


def read_map_status(coordinator):
    configured = coordinator.entry.options.get("snmp_devices", {})
    enabled = {mac for mac, settings in configured.items()
               if isinstance(settings, Mapping) and settings.get("enabled", True)} if isinstance(configured, Mapping) else set()
    now = datetime.now(timezone.utc)
    result = build_map_status(coordinator.data or {}, coordinator.refresh_diagnostics.records,
                              enabled, now)
    monitor = getattr(coordinator, "router_monitoring", None)
    result["wan"] = build_wan_status(
        getattr(monitor, "data", None), getattr(monitor, "wan_status_observed_at", None),
        now, getattr(monitor, "last_update_success", False) is True)
    result["traffic"] = build_wan_traffic(
        getattr(monitor, "data", None), getattr(monitor, "wan_rates_observed_at", None),
        now, getattr(monitor, "last_update_success", False) is True)
    return result
