"""Read-only status projection for the map; no scheduling or sensor changes."""
from collections.abc import Mapping
from datetime import datetime, timezone

from .network_health_freshness import build_freshness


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


def read_map_status(coordinator):
    configured = coordinator.entry.options.get("snmp_devices", {})
    enabled = {mac for mac, settings in configured.items()
               if isinstance(settings, Mapping) and settings.get("enabled", True)} if isinstance(configured, Mapping) else set()
    return build_map_status(coordinator.data or {}, coordinator.refresh_diagnostics.records,
                            enabled, datetime.now(timezone.utc))
