"""Per-device connection view derived from the existing combined topology."""
from __future__ import annotations

from typing import Any, Mapping

from .device import normalize_mac


def connection_details(
    mac: str,
    host: Mapping[str, Any],
    snapshot: Mapping[str, Any],
) -> dict[str, Any]:
    """Project combined topology evidence onto one MAC without rescanning."""
    interface = str(host.get("interface_type") or "").strip().lower()
    kind = (
        "wlan" if interface in {"802.11", "wlan", "wifi", "wi-fi"}
        else "lan" if interface in {"ethernet", "lan"}
        else "unknown"
    )
    result: dict[str, Any] = {
        "connection_type": kind,
        "connected_to": None,
        "connected_to_mac": None,
        "connected_to_port": None,
        "connection_evidence": None,
        "connection_count": 0,
        "connections": [],
    }
    target = normalize_mac(mac)
    if target is None:
        return result

    names = {
        normalized: node.get("name") or normalized
        for node in snapshot.get("nodes", [])
        if isinstance(node, Mapping)
        if (normalized := normalize_mac(node.get("mac"))) is not None
    }
    direct: dict[tuple[str, str | None], dict[str, Any]] = {}
    for link in snapshot.get("direct_links", []):
        if kind == "wlan" or not isinstance(link, Mapping) or link.get("connection") != "direct_confirmed":
            continue
        source = normalize_mac(link.get("source_mac"))
        remote = normalize_mac(link.get("target_mac"))
        if source is None or remote is None or source == remote:
            continue
        if target == source:
            peer = remote
            local_port = link.get("source_port_id")
            peer_port = link.get("target_port_id")
        elif target == remote:
            peer = source
            local_port = link.get("target_port_id")
            peer_port = link.get("source_port_id")
        else:
            continue
        local_port = str(local_port) if local_port else None
        direct[(peer, local_port)] = {
            "connected_to": names.get(peer, peer),
            "connected_to_mac": peer,
            "connected_to_port": local_port,
            "peer_port": str(peer_port) if peer_port else None,
            "evidence": "lldp_last_observed",
            "observed_at": link.get("observed_at"),
        }


    connections = sorted(
        direct.values(),
        key=lambda item: (item["connected_to_mac"], item["connected_to_port"] or ""),
    )
    result["connections"] = connections
    result["connection_count"] = len(connections)
    if connections:
        result["connection_evidence"] = (connections[0]["evidence"] if len(connections) == 1 else "multiple_confirmed_sources")
    # FDB only establishes reachability via a switch port, not direct wiring.
    reachable = []
    for link in snapshot.get("reachable_via_port", []):
        if not isinstance(link, Mapping) or link.get("connection") != "reachable_via_port":
            continue
        if normalize_mac(link.get("target_mac")) != target:
            continue
        switch_mac = normalize_mac(link.get("source_mac"))
        if switch_mac is None:
            continue
        reachable.append({
            "switch_mac": switch_mac,
            "interface_name": link.get("interface_name"),
            "evidence": "fdb_reachable_via_port",
        })
    if reachable:
        result["reachable_via_switch_ports"] = reachable

    # AVM reports its own topology; preserve the distinction from LLDP.
    mesh_links = []
    for link in snapshot.get("mesh_links", []):
        if not isinstance(link, Mapping):
            continue
        source = normalize_mac(link.get("source_mac"))
        remote = normalize_mac(link.get("target_mac"))
        if source is None or remote is None or source == remote:
            continue
        if target == source and remote is not None:
            peer = remote
            local_port = link.get("source_interface")
            peer_port = link.get("target_interface")
        elif target == remote and source is not None:
            peer = source
            local_port = link.get("target_interface")
            peer_port = link.get("source_interface")
        else:
            continue
        mesh_links.append({
            "connected_to": names.get(peer, peer),
            "connected_to_mac": peer,
            "connected_to_port": local_port or None,
            "peer_port": peer_port or None,
            "link_type": link.get("link_type"),
            "link_state": link.get("link_state"),
            "evidence": "avm_mesh",
        })
    if mesh_links:
        result["mesh_reported_connections"] = mesh_links
    # Select the logical upstream connection; FDB reachability is not proof of a direct cable.
    # A unique active AVM LAN peer is sufficient when LLDP is absent.
    active_mesh = [
        item for item in mesh_links
        if item["link_state"] == "CONNECTED" and item["link_type"] == "LAN"
    ]
    router_macs = {
        normalize_mac(node.get("mac"))
        for node in snapshot.get("nodes", [])
        if isinstance(node, Mapping)
        and str(node.get("mesh_role") or "").lower() == "master"
    }
    selected = None
    if target not in router_macs and kind != "wlan":
        # Prefer the AVM upstream, using LLDP to refine its port evidence.
        upstream = [item for item in active_mesh
                    if item["connected_to_mac"] in router_macs]
        candidates = upstream or active_mesh
        if len(candidates) == 1:
            selected = candidates[0]
            matching = [item for item in connections
                        if item["connected_to_mac"] == selected["connected_to_mac"]]
            if len(matching) == 1:
                selected = matching[0]
        elif not candidates and len(connections) == 1:
            selected = connections[0]
    # Refine AVM LAN attachment only when the switch is on the same
    # AVM router port and the FDB ingress differs from its uplink.
    if kind == "lan" and selected and selected["evidence"] == "avm_mesh":
        candidates = []
        for entry in reachable:
            switch = entry["switch_mac"]
            port = entry["interface_name"]
            if not port or switch == target or switch == selected["connected_to_mac"]:
                continue
            uplinks = []
            for edge in snapshot.get("mesh_links", []):
                if edge.get("link_type") != "LAN" or edge.get("link_state") != "CONNECTED":
                    continue
                source = normalize_mac(edge.get("source_mac"))
                remote = normalize_mac(edge.get("target_mac"))
                if source == switch and remote == selected["connected_to_mac"]:
                    uplinks.append((edge.get("source_interface"), edge.get("target_interface")))
                elif remote == switch and source == selected["connected_to_mac"]:
                    uplinks.append((edge.get("target_interface"), edge.get("source_interface")))
            if len(uplinks) != 1:
                continue
            uplink, router_port = uplinks[0]
            if not uplink or not router_port or router_port != selected.get("peer_port") or port == uplink:
                continue
            candidates.append((switch, port))
        if len(set(candidates)) == 1:
            switch, port = candidates[0]
            # The AVM/FDB path already established this upstream switch.
            # Preserve stronger LLDP evidence only for the same exact port
            # and an unambiguous direct neighbor. Do not change the parent
            # selection or infer a direct cable from FDB alone.
            matching = [
                item for item in connections
                if item["connected_to_mac"] == switch and item["peer_port"] == port
            ]
            if len(connections) == 1 and len(matching) == 1:
                selected = matching[0]
            else:
                selected = {
                    "connected_to": names.get(switch, switch),
                    "connected_to_mac": switch,
                    "connected_to_port": None,
                    "peer_port": port,
                    "evidence": "fdb_reachable_via_port",
                }
    if selected is not None:
        result.update({
            "connected_to": selected["connected_to"],
            "connected_to_mac": selected["connected_to_mac"],
            "connected_to_port": selected["connected_to_port"],
            "connection_evidence": selected["evidence"],
            "selected_connection": selected,
        })
    return result


class PublishedConnectionViews:
    """One read-only per-MAC projection for a successful publication.

    The combined snapshot is replaced, not mutated, by CombinedTopologyCache.
    Build all views before swapping the published pair. Sensor reads must not
    compare or scan the topology again. Manual publication uses the same path
    even when the host dictionary was updated in place.
    """

    def __init__(self) -> None:
        self._published: tuple[dict[str, Any], dict[str, dict[str, Any]]] = ({}, {})

    def publish(self, hosts: Mapping[str, Mapping[str, Any]], snapshot: dict[str, Any]) -> None:
        views = {mac: connection_details(mac, host, snapshot) for mac, host in hosts.items()}
        self._published = (snapshot, views)

    def view(self, mac: str) -> tuple[dict[str, Any], dict[str, Any]]:
        snapshot, views = self._published
        # A retired or not-yet-published MAC carries no connection evidence.
        return snapshot, views.get(mac, {})
