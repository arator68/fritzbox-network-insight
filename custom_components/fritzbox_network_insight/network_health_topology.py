"""Read-only projection of existing central topology conflict diagnostics."""


def _name(hosts, mac):
    host = hosts.get(mac, {})
    return host.get("display_name") or host.get("name") or mac


def mesh_is_current(freshness, scan_ok):
    return scan_ok and any(
        item.get("source") == "mesh" and item.get("target") == "router"
        and item.get("status") == "fresh" and item.get("result") == "success"
        for item in freshness.get("items", ()))


def build_topology_health(hosts, graph, freshness, scan_ok, *, unresolved_count=None):
    """Report only existing conflict categories; never resolve new connections."""
    if not mesh_is_current(freshness, scan_ok) or not isinstance(graph, dict):
        return {"status": "unknown", "warning": None, "info": None,
                "unresolved": None, "items": []}
    items = []
    seen = set()
    for conflict in graph.get("conflicts", ()):
        if not isinstance(conflict, dict):
            continue
        reason = conflict.get("reason")
        if reason == "multiple_wlan_parents":
            client = conflict.get("client_mac")
            candidates = conflict.get("candidate_parent_macs", ())
            if not isinstance(client, str) or not isinstance(candidates, (list, tuple)):
                continue
            parents = sorted({mac for mac in candidates if isinstance(mac, str) and mac and mac != client})
            if len(parents) < 2:
                continue
            key = (reason, client, tuple(parents))
            if key in seen:
                continue
            seen.add(key)
            items.append({"reason": reason, "severity": "warning",
                          "mac": client, "name": _name(hosts, client),
                          "parents": [{"mac": mac, "name": _name(hosts, mac)} for mac in parents]})
        elif reason == "unknown_mesh_medium":
            link = conflict.get("link")
            if not isinstance(link, dict) or str(link.get("link_state") or "").upper() != "CONNECTED":
                continue
            source, target = link.get("source_mac"), link.get("target_mac")
            if not isinstance(source, str) or not isinstance(target, str) or source == target:
                continue
            medium = str(link.get("link_type") or "")[:128]
            key = (reason, tuple(sorted((source, target))), medium)
            if key in seen:
                continue
            seen.add(key)
            items.append({"reason": reason, "severity": "info",
                          "mac": source, "name": _name(hosts, source),
                          "peer_mac": target, "peer_name": _name(hosts, target),
                          "reported_medium": medium or None})
    items.sort(key=lambda row: (row["severity"] != "warning", row["name"], row["mac"]))
    warnings = sum(row["severity"] == "warning" for row in items)
    infos = sum(row["severity"] == "info" for row in items)
    unresolved = unresolved_count if type(unresolved_count) is int and unresolved_count >= 0 else None
    status = "warning" if warnings else "info" if infos or unresolved else "ok"
    return {"status": status, "warning": warnings, "info": infos,
            "unresolved": unresolved, "items": items}


class TopologyConflictCache:
    """Reuse the central graph's conflict list until combined evidence changes.

    No graph calculation on every switch monitoring notification; no new
    polling or mutation of the central topology. Port history does not affect
    the existing conflict categories.
    """
    def __init__(self):
        self._snapshot = None
        self._graph = None

    def project(self, coordinator, hosts, freshness, scan_ok):
        if not mesh_is_current(freshness, scan_ok):
            return build_topology_health(hosts, None, freshness, scan_ok)
        snapshot = coordinator.get_combined_topology_snapshot()
        if snapshot is not self._snapshot:
            graph = coordinator.get_internal_topology_graph()
            self._graph = {"conflicts": graph.get("conflicts", ())}
            self._snapshot = snapshot
        return build_topology_health(hosts, self._graph, freshness, scan_ok,
            unresolved_count=snapshot.get("mesh_unresolved_link_count"))
