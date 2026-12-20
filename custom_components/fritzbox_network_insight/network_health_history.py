"""Bounded, evidence-based warning episodes from existing health publications.

Only transitions change stored records. Missing evidence is not recovery.
All times are detection times, not inferred physical event times.
"""
from datetime import datetime
from math import isfinite

MAX_EPISODES = 500
DISPLAY_EPISODES = 50
CATEGORIES = frozenset({"router_query", "component_offline", "fdb_query",
                        "weak_wifi", "port_health", "freshness",
                        "link_stability", "topology_conflicts", "rmon_utilization", "dns_query"})
STATES = {"active", "unconfirmed", "resolved"}
WLAN_END_REASONS = {"device_offline", "signal_recovered"}
DETAIL_FIELDS = frozenset({"result", "value", "unit", "source", "last_success",
    "if_in_errors", "if_out_errors", "if_in_discards", "if_out_discards",
    "dot3_fcs_errors", "changes", "warning", "latest_percent", "peak_percent",
    "mean_percent", "coverage_seconds", "parents", "devices"})
RESULT_FAILURES = {"failed", "no_response", "incomplete", "not_accepted"}


def _stamp(value):
    if not isinstance(value, str) or len(value) > 40:
        return None
    try:
        dt = datetime.fromisoformat(value)
        return dt if dt.utcoffset() is not None else None
    except (ValueError, OverflowError):
        return None


def _text(value, limit=128):
    return value[:limit] if isinstance(value, str) else ""


def _details(data):
    if not isinstance(data, dict):
        return {}
    result = {}
    for key in DETAIL_FIELDS:
        value = data.get(key)
        if isinstance(value, str):
            result[key] = value[:256]
        elif type(value) in (int, float) and isfinite(value):
            result[key] = value
    return result


def _identity(category, target, qualifier=""):
    return category, target, qualifier


def _key(row):
    return _identity(row["category"], row["target"], row["qualifier"])


def collect_observations(health, signals, *, hosts=None):
    """Project explicit warning/normal evidence; absence remains unknown."""
    observations = {}

    def add(category, target, status, *, qualifier="", name=None, interface=None, details=None, end_reason=None):
        if not isinstance(target, str) or not target or status not in {"warning", "ok"}:
            return
        observations[_identity(category, target, qualifier)] = {
            "category": category, "target": target, "qualifier": qualifier,
            "name": _text(name or target), "interface": _text(interface),
            "status": status, "details": _details(details),
        }
        if category == "weak_wifi" and status == "ok" and end_reason in WLAN_END_REASONS:
            observations[_identity(category, target, qualifier)]["end_reason"] = end_reason

    def query(category, row, target):
        result = row.get("result")
        status = "warning" if result in RESULT_FAILURES else "ok" if result == "success" else None
        add(category, target, status, name=row.get("name"), details={"result": result})

    query("router_query", health.get("router", {}), "router")
    if health.get("host_scan_ok") is True:
        for row in health.get("components", {}).get("items", ()):
            online = row.get("online")
            add("component_offline", row.get("mac"),
                "ok" if online is True else "warning" if online is False else None,
                name=row.get("name"))
        for row in health.get("fdb", {}).get("items", ()):
            query("fdb_query", row, row.get("mac"))
        # The existing publication supplies signals only for online WLAN hosts.
        weak = {row["mac"]: row for row in health.get("wlan", {}).get("items", ())}
        for mac, signal in signals.items():
            value = (signal.get("observation") or {}).get("value")
            quality = signal.get("quality")
            if type(value) not in (int, float) or not isfinite(value):
                continue
            if quality == "poor" and mac in weak:
                row = weak[mac]
                add("weak_wifi", mac, "warning", name=row.get("name"),
                    details={"value": row.get("value"), "unit": row.get("unit")})
            elif quality in {"good", "fair"}:
                add("weak_wifi", mac, "ok", end_reason="signal_recovered")
        # Explicit offline is an end of applicability, not signal recovery.
        # Missing hosts, failed scans and unknown status are not offline evidence.
        for mac, host in (hosts or {}).items():
            if (host.get("status_active", host.get("active")) is False
                    and host.get("seen_in_latest_scan") is not False):
                add("weak_wifi", mac, "ok", end_reason="device_offline")
    for row in health.get("freshness", {}).get("items", ()):
        status = row.get("status")
        add("freshness", row.get("target"), "warning" if status == "stale"
            else "ok" if status == "fresh" and row.get("result") == "success" else None,
            qualifier=row.get("source", ""), name=row.get("name"),
            details={"source": row.get("source"), "last_success": row.get("last_success"),
                     "result": row.get("result")})
    for category in ("port_health", "link_stability", "rmon_utilization"):
        for row in health.get(category, {}).get("items", ()):
            index = row.get("if_index")
            if type(index) is not int or index <= 0:
                continue
            details = {}
            if category == "port_health":
                details = {key: value.get("delta") for key, value in row.get("counters", {}).items()}
            elif category == "link_stability":
                details = {"changes": row.get("changes")}
            else:
                details = {key: row.get(key) for key in
                           ("latest_percent", "peak_percent", "mean_percent", "coverage_seconds")}
            add(category, row.get("mac"), row.get("status"), qualifier=str(index),
                name=row.get("name"), interface=row.get("interface") or f"ifIndex {index}",
                details=details)
    for row in (health.get("dns") or {}).get("items", ()):
        # Only a tested failed resolution is warning evidence. An absent,
        # removed or temporarily unobservable endpoint is not a recovery.
        status = row.get("status")
        add("dns_query", row.get("id"), "warning" if status == "failed"
            else "ok" if status == "success" else None,
            name=row.get("name"), interface=row.get("address"),
            details={"result": row.get("result")})
    topology = health.get("topology_conflicts", {})
    # This is an aggregate warning about currently reported mesh conflicts,
    # not a claim that a particular disconnected client recovered.
    status = topology.get("status")
    add("topology_conflicts", "router", "warning" if status == "warning"
        else "ok" if status in {"ok", "info"} else None,
        details={"warning": topology.get("warning"),
                 "devices": ", ".join(str(row.get("name") or row.get("mac") or "")
                    for row in topology.get("items", ()) if row.get("severity") == "warning")})
    return observations


def sanitize_records(value):
    """Keep only bounded, schema-checked data belonging to this store."""
    if not isinstance(value, list):
        return []
    records = []
    open_keys = set()
    for row in value[:MAX_EPISODES]:
        if not isinstance(row, dict):
            continue
        category, state = row.get("category"), row.get("state")
        target, qualifier = row.get("target"), row.get("qualifier")
        start, changed = _stamp(row.get("started_at")), _stamp(row.get("changed_at"))
        if (not isinstance(category, str) or not isinstance(state, str)
                or category not in CATEGORIES or state not in STATES
                or not isinstance(target, str) or not 0 < len(target) <= 128
                or not isinstance(qualifier, str) or len(qualifier) > 64
                or start is None or changed is None or changed < start):
            continue
        key = _identity(category, target, qualifier)
        if state != "resolved":
            if key in open_keys:
                continue
            open_keys.add(key)
        gap = row.get("gap") is not False
        records.append({"category": category, "target": target, "qualifier": qualifier,
                        "name": _text(row.get("name") or target), "interface": _text(row.get("interface")),
                        "state": state, "started_at": start.isoformat(),
                        "changed_at": changed.isoformat(), "gap": gap,
                        "details": _details(row.get("details"))})
        reason = row.get("end_reason")
        if (category == "weak_wifi" and state == "resolved"
                and isinstance(reason, str) and reason in WLAN_END_REASONS):
            records[-1]["end_reason"] = reason
    return records


class HealthHistory:
    """One bounded persistent episode per warning identity and detection period."""
    def __init__(self, records=None):
        self.records = sanitize_records(records)
        self.dirty = False
        # A previous runtime cannot prove what happened while HA was stopped.
        for row in self.records:
            if row["state"] != "resolved" and (row["state"] != "unconfirmed" or not row["gap"]):
                row.update(state="unconfirmed", gap=True)
                self.dirty = True

    def observe(self, observations, now):
        stamp = now.isoformat()
        changed = False
        opened = {_key(row): row for row in self.records if row["state"] != "resolved"}
        for key, row in opened.items():
            observation = observations.get(key, {})
            evidence = observation.get("status")
            state = "active" if evidence == "warning" else "resolved" if evidence == "ok" else "unconfirmed"
            if state == row["state"] or now < _stamp(row["changed_at"]):
                continue
            row.update(state=state, changed_at=stamp, gap=row["gap"] or state == "unconfirmed")
            reason = observation.get("end_reason")
            if (row["category"] == "weak_wifi" and state == "resolved"
                    and isinstance(reason, str) and reason in WLAN_END_REASONS):
                row["end_reason"] = reason
            changed = True
        open_count = sum(row["state"] != "resolved" for row in self.records)
        for key, observation in observations.items():
            if observation["status"] != "warning" or key in opened or open_count >= MAX_EPISODES:
                continue
            self.records.append({k: observation[k] for k in
                ("category", "target", "qualifier", "name", "interface", "details")}
                | {"state": "active", "started_at": stamp, "changed_at": stamp, "gap": False})
            open_count += 1
            changed = True
        if changed:
            # Keep all open episodes; use remaining capacity for newest resolved episodes.
            active = [row for row in self.records if row["state"] != "resolved"]
            resolved = sorted((row for row in self.records if row["state"] == "resolved"),
                              key=lambda row: _stamp(row["changed_at"]), reverse=True)
            self.records = active + resolved[:MAX_EPISODES-len(active)]
        self.dirty = self.dirty or changed
        return changed

    def snapshot(self):
        ordered = sorted(self.records, key=lambda row: _stamp(row["changed_at"]), reverse=True)
        items = []
        for row in ordered[:DISPLAY_EPISODES]:
            item = {**row}
            if row["state"] == "resolved" and not row["gap"]:
                item["duration_seconds"] = int((_stamp(row["changed_at"]) -
                                                 _stamp(row["started_at"])).total_seconds())
            items.append(item)
        counts = {state: sum(row["state"] == state for row in self.records) for state in STATES}
        return {**counts, "total": len(self.records), "limit": MAX_EPISODES,
                "display_limit": DISPLAY_EPISODES,
                "capacity_reached": counts["active"] + counts["unconfirmed"] >= MAX_EPISODES,
                "items": items}
