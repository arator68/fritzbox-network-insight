"""Freshness policy for periodic observations, evaluated on existing publications."""
from datetime import datetime

# Existing scheduler periods: const.DEFAULT_SCAN_INTERVAL, mesh_refresh.REGULAR_INTERVAL,
# coordinator._schedule_optional_refreshes and _async_refresh_snmp_topology.
# Health-only warning policy; does not drive scheduling.
PERIODS = {"tr064": 60, "mesh": 900, "snmp": 300, "fdb": 300,
           "wlan": 300, "tplink": 900}
GRACE_SECONDS = 60


def timestamp(value):
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value)
        return dt if dt.utcoffset() is not None else None
    except (ValueError, OverflowError):
        return None


def build_freshness(hosts, records, enabled_snmp, now):
    """Assess last successful data per eligible target, not a global latest time.

    No observation is not a failure. Empty optional results are neutral.
    A pending request never refreshes the age of the last usable observation.
    """
    items = []
    for source, period in PERIODS.items():
        limit = 2 * period + GRACE_SECONDS
        if source in {"snmp", "fdb"}:
            targets = sorted(mac for mac in enabled_snmp if mac in hosts
                             and (source != "fdb" or hosts[mac].get("device_type") == "switch"))
        else:
            targets = ["router"]
        for target in targets:
            row = records.get(source, {}).get(target, {})
            result = row.get("result")
            last = row.get("last_success")
            stamp = timestamp(last)
            age = (now - stamp).total_seconds() if stamp is not None and now is not None else None
            if age is not None and age < 0:
                age = None
            # Empty WLAN/TP-Link results clear observations; no stale data claim.
            empty = source in {"wlan", "tplink"} and result == "no_observations"
            if empty:
                status = "unknown"
            elif age is not None and age > limit:
                status = "stale"
            elif result == "pending":
                status = "pending"
            elif age is not None:
                status = "fresh"
            else:
                status = "unknown"
            host = hosts.get(target, {})
            items.append({"source": source, "target": target,
                          "name": host.get("display_name") or host.get("name") or target,
                          "status": status, "pending": result == "pending",
                          "result": result if isinstance(result, str) and result in {
                              "success", "pending", "failed", "no_response", "no_observations",
                              "discarded", "incomplete", "not_accepted", "mac_not_verified"} else "unknown",
                          "empty": empty, "last_success": last if age is not None else None,
                          "interval_seconds": period, "limit_seconds": limit})
    return {"total": len(items), **{status: sum(x["status"] == status for x in items)
            for status in ("fresh", "stale", "pending", "unknown")}, "items": items}
