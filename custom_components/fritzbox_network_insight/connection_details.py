"""Per-device connection view derived from the existing combined topology."""
from __future__ import annotations

import re
from collections import defaultdict
from typing import Any, Mapping

from .device import normalize_mac
from .topology.lldp_matcher import port_name_without_medium
from .topology.cascaded_fdb import resolve_cascaded_fdb


class ConnectionIndex:
    """Index one topology snapshot, preserving observation order and duplicates.

    The index is local to a batch of projections, not a persistent cache.
    Indexes existing evidence and validates LLDP/FDB path candidates.
    """

    def __init__(self, snapshot: Mapping[str, Any]) -> None:
        self.names = {}
        self.router_macs = set()
        self.switch_macs = set()
        self.access_point_macs = set()
        self.fdb_ports = defaultdict(set)
        self.fdb_interfaces = defaultdict(set)
        self.fdb_vlans = defaultdict(set)
        self.direct = defaultdict(list)
        self.reachable = defaultdict(list)
        self.mesh = defaultdict(list)
        self.uplinks = defaultdict(list)
        self.avm_segment_paths = snapshot.get("avm_segment_paths", {})
        for node in snapshot.get("nodes", []):
            if not isinstance(node, Mapping):
                continue
            mac = normalize_mac(node.get("mac"))
            if mac is None:
                continue
            self.names[mac] = node.get("name") or mac
            if node.get("device_type") == "switch":
                self.switch_macs.add(mac)
            if node.get("device_type") in {"repeater", "access_point"}:
                self.access_point_macs.add(mac)
            if str(node.get("mesh_role") or "").lower() == "master":
                self.router_macs.add(mac)
        for link in snapshot.get("direct_links", []):
            if not isinstance(link, Mapping) or link.get("connection") != "direct_confirmed":
                continue
            source = normalize_mac(link.get("source_mac"))
            remote = normalize_mac(link.get("target_mac"))
            if source is None or remote is None or source == remote:
                continue
            item = (source, remote, link)
            self.direct[source].append(item)
            self.direct[remote].append(item)
        for link in snapshot.get("reachable_via_port", []):
            if not isinstance(link, Mapping) or link.get("connection") != "reachable_via_port":
                continue
            target = normalize_mac(link.get("target_mac"))
            source = normalize_mac(link.get("source_mac"))
            if target is not None and source is not None:
                self.reachable[target].append((source, link))
                vlan = link.get("vlan_id")
                if vlan is not None and str(vlan).strip():
                    self.fdb_vlans[(source, target)].add(str(vlan))
                name = link.get("interface_name")
                # Include absent interface labels in the ambiguity check.
                # A partially mapped observation cannot establish uniqueness.
                if isinstance(name, str) and name.strip():
                    self.fdb_ports[source].add(name)
                    self.fdb_interfaces[(source, target)].add(name)
                else:
                    self.fdb_interfaces[(source, target)].add(None)
        for link in snapshot.get("mesh_links", []):
            if not isinstance(link, Mapping):
                continue
            source = normalize_mac(link.get("source_mac"))
            remote = normalize_mac(link.get("target_mac"))
            if source is None or remote is None or source == remote:
                continue
            item = (source, remote, link)
            self.mesh[source].append(item)
            self.mesh[remote].append(item)
            if link.get("link_type") == "LAN" and link.get("link_state") == "CONNECTED":
                local_port = link.get("source_interface")
                peer_port = link.get("target_interface")
                self.uplinks[(source, remote)].append((local_port, peer_port))
                self.uplinks[(remote, source)].append((peer_port, local_port))

    @staticmethod
    def _port_candidates(link, ports):
        """Map local LLDP identifiers to observed FDB interface names."""
        def canonical(value):
            return "".join(str(value or "").casefold().split())

        local_id = canonical(link.get("source_port_id"))
        number = canonical(link.get("source_port_number"))
        named = {port for port in ports if local_id and canonical(port) == local_id}
        numbered = {
            port for port in ports
            if number.isdecimal()
            and (canonical(port) == number or canonical(port_name_without_medium(port)).rsplit("/", 1)[-1] == number)
        }
        # A local LLDP number is not a bridge-port ID. An exact interface
        # label is stronger, but conflicting identifiers remain ambiguous.
        return named | numbered, bool(named)

    def _unique_fdb_port(self, switch, client):
        ports = self.fdb_interfaces.get((switch, client), set())
        if len(ports) == 1:
            return next(iter(ports))
        return None

    def _port_neighbors(self, switch, port):
        """Known LLDP neighbors on a mapped local interface."""
        return {
            remote for source, remote, link in self.direct.get(switch, ())
            if source == switch
            and port in self._port_candidates(link, self.fdb_ports.get(switch, ()))[0]
        }

    def _root_facing_port(self, switch):
        """Use a unique master FDB path, or a confirmed rooted switch neighbor."""
        if switch not in self.switch_macs or len(self.router_macs) != 1:
            return None
        root = next(iter(self.router_macs))
        learned = self.fdb_interfaces.get((switch, root), set())
        if learned:
            port = self._unique_fdb_port(switch, root)
            return port if port and self._lldp_port_agrees(switch, root, port) else None
        # The downstream switch may not have learned the master MAC.
        # A matched LLDP neighbor can anchor the direction if both FDBs
        # independently distinguish the upstream and downstream ports.
        candidates = set()
        for source, remote, _ in self.direct.get(switch, ()):
            peer = remote if source == switch else source
            if peer not in self.switch_macs:
                continue
            peer_root = self._unique_fdb_port(peer, root)
            peer_down = self._unique_fdb_port(peer, switch)
            port = self._unique_fdb_port(switch, peer)
            if (peer_root and peer_down and port and peer_root != peer_down
                    and self._lldp_port_agrees(peer, root, peer_root)
                    and self._lldp_port_agrees(peer, switch, peer_down)
                    and self._lldp_port_agrees(switch, peer, port)):
                candidates.add((peer, port))
        return next(iter(candidates))[1] if len(candidates) == 1 else None

    def switch_peer_direction(self, switch, peer, reported_port):
        """Classify a learned peer relative to a uniquely mapped master port."""
        if switch not in self.switch_macs:
            return None
        uplink = self._root_facing_port(switch)
        port = self._unique_fdb_port(switch, peer)
        if not uplink or not port or not self._lldp_port_agrees(switch, peer, port):
            return None
        matches, _ = self._port_candidates(
            {"source_port_id": reported_port}, self.fdb_ports.get(switch, ()),
        )
        if matches and matches != {port}:
            return None
        return "upstream" if port == uplink else "downstream"

    def _lldp_port_agrees(self, switch, peer, expected):
        for source, remote, link in self.direct.get(switch, ()):
            if (remote if source == switch else source) != peer:
                continue
            local = link if source == switch else {"source_port_id": link.get("target_port_id")}
            matches, _ = self._port_candidates(local, self.fdb_ports.get(switch, ()))
            if matches and matches != {expected}:
                return False
        return True

    def rooted_lldp_upstream(self, switch, connections):
        """Select only a confirmed neighbor on the known master-facing port."""
        uplink = self._root_facing_port(switch)
        if not uplink:
            return None
        candidates = []
        for item in connections:
            peer = item["connected_to_mac"]
            if peer not in self.switch_macs | self.router_macs:
                continue
            learned = self.fdb_interfaces.get((switch, peer), set())
            local_matches, _ = self._port_candidates(
                {"source_port_id": item["connected_to_port"]},
                self.fdb_ports.get(switch, ()),
            )
            if learned and learned != {uplink}:
                continue
            if local_matches and local_matches != {uplink}:
                continue
            if (learned == {uplink} or local_matches == {uplink}) and self._lldp_port_agrees(switch, peer, uplink):
                candidates.append(item)
        return candidates[0] if len(candidates) == 1 else None

    def mesh_cascade_agrees(self, client, root, anchor, downstream, links):
        """Additional LAN peers must belong to the independently resolved path.

        This does not turn an AVM peer into a physical link or override an
        unrelated, duplicate or contradictory association.
        """
        peers = [item["connected_to_mac"] for item in links]
        if (root not in self.router_macs or len(self.router_macs) != 1
                or len(peers) != len(set(peers)) or root not in peers
                or not downstream):
            return False
        path = {anchor} | downstream[2]
        for item in links:
            peer = item["connected_to_mac"]
            if peer == root:
                continue
            if peer not in path:
                return False
            port = self._unique_fdb_port(peer, client)
            if not port:
                return False
            # AVM may report opaque labels; only mapped interfaces can
            # contradict the FDB ingress, not an unknown virtual port.
            matches, _ = self._port_candidates(
                {"source_port_id": item["peer_port"]}, self.fdb_ports.get(peer, ()),
            )
            if matches and matches != {port}:
                return False
        return True

    def lldp_fdb_attachment(self, switch, client, port, upstream, router_port, *, downstream=None):
        """Refine a reported LAN path when AVM does not know the switch.

        Matched LLDP identifies the router-facing interface. FDB only
        identifies reachability away from it; this does not prove a cable.
        """
        if upstream not in self.router_macs or switch not in self.switch_macs:
            return False
        ports = self.fdb_ports.get(switch, set())
        if not port or self.fdb_interfaces.get((switch, client)) != {port}:
            return False
        uplinks = [
            link for source, remote, link in self.direct.get(switch, ())
            if source == switch and remote == upstream
        ]
        if len(uplinks) != 1:
            return False
        link = uplinks[0]
        matches, exact = self._port_candidates(link, ports)
        if len(matches) != 1:
            return False
        uplink = next(iter(matches))
        if port == uplink:
            return False

        learned_router_ports = self.fdb_interfaces.get((switch, upstream), set())
        if learned_router_ports and learned_router_ports != {uplink}:
            return False
        # Without a named interface match, require independent FDB evidence
        # for the router MAC; a numeric suffix alone may be an opaque index.
        if not exact and not learned_router_ports:
            return False

        def avm_lan_port(value):
            match = re.fullmatch(r"LAN\s*:?\s*(\d+)", str(value or "").strip(), re.I)
            return int(match.group(1)) if match else None

        reported = avm_lan_port(router_port)
        lldp_reported = avm_lan_port(link.get("target_port_id"))
        if reported is not None and lldp_reported is not None and reported != lldp_reported:
            return False

        # Do not replace a proven different direct neighbor or flatten a
        # port with a known downstream component into switch-attached clients.
        if any(
            (remote if source == client else source) != (downstream[0] if downstream else switch)
            for source, remote, _ in self.direct.get(client, ())
        ):
            return False
        for source, remote, neighbor in self.direct.get(switch, ()):
            if source != switch or remote in (client, upstream):
                continue
            candidates, _ = self._port_candidates(neighbor, ports)
            if port in candidates and (not downstream or remote not in downstream[2]):
                return False
        return True


def connection_details(
    mac: str,
    host: Mapping[str, Any],
    snapshot: Mapping[str, Any],
    *,
    index: ConnectionIndex | None = None,
) -> dict[str, Any]:
    """Project existing topology evidence, optionally using a batch index."""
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

    index = index if index is not None else ConnectionIndex(snapshot)
    names = index.names
    direct: dict[tuple[str, str | None], dict[str, Any]] = {}
    for source, remote, link in (() if kind == "wlan" else index.direct.get(target, ())):
        if target == source:
            peer = remote
            local_port = link.get("source_port_id")
            peer_port = link.get("target_port_id")
        elif target == remote:
            peer = source
            local_port = link.get("target_port_description") if (
                link.get("match_method") == "exact_port_mac"
            ) else link.get("target_port_id")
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
    for switch_mac, link in index.reachable.get(target, ()):
        reachable.append({
            "switch_mac": switch_mac,
            "interface_name": link.get("interface_name"),
            "evidence": "fdb_reachable_via_port",
        })
    if reachable:
        result["reachable_via_switch_ports"] = reachable

    # AVM reports its own topology; preserve the distinction from LLDP.
    mesh_links = []
    for source, remote, link in index.mesh.get(target, ()):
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
    router_macs = index.router_macs
    # An AVM LAN link is bidirectional, not an upstream declaration. A
    # known switch learning a repeater on a different port than the master
    # must not select that repeater as its parent. Keep the raw mesh links.
    downstream_lan = [
        item for item in active_mesh
        if item["connected_to_mac"] in index.access_point_macs
        and index.switch_peer_direction(
            target, item["connected_to_mac"], item["connected_to_port"],
        ) == "downstream"
    ]
    if downstream_lan:
        active_mesh = [item for item in active_mesh if item not in downstream_lan]

    def downstream_wlan(item):
        """An AP-side association is not the repeater's own WLAN uplink."""
        local = str(item.get("connected_to_port") or "").strip().upper()
        peer = str(item.get("peer_port") or "").strip().upper()
        return (
            target in index.access_point_macs
            and item["connected_to_mac"] not in router_macs
            and item["link_type"] == "WLAN"
            and local.startswith("AP:")
            and (not peer or peer.startswith("UPLINK:"))
        )

    # Keep every observed link in the diagnostics. Only exclude explicit
    # downstream AP associations from the upstream-medium ambiguity check.
    # An opaque WLAN link or an actual WLAN uplink still blocks refinement.
    conflicting_mesh_medium = any(
        item["link_state"] == "CONNECTED"
        and item["link_type"] != "LAN"
        and not downstream_wlan(item)
        for item in mesh_links
    )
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
        elif (kind == "lan" and target in index.access_point_macs
              and not conflicting_mesh_medium and not upstream
              and len(candidates) == 2 and len(connections) == 1
              and len(index.direct.get(target, ())) == 1):
            # A mesh report may include a second switch on the repeater's
            # same LAN interface. Refine only with the independently
            # matched LLDP port MAC AND the switch's observed ingress.
            source, remote, link = index.direct[target][0]
            direct_peer = connections[0]
            peer_port = direct_peer["peer_port"]
            if (remote == target and source in index.switch_macs
                    and link.get("match_method") == "exact_port_mac"
                    and peer_port and index._unique_fdb_port(source, target) == peer_port
                    and all(item["connected_to_mac"] in index.switch_macs
                            and item["connected_to_port"] == direct_peer["connected_to_port"]
                            for item in candidates)
                    and len({item["connected_to_mac"] for item in candidates}) == 2
                    and any(item["connected_to_mac"] == source and item["peer_port"] == peer_port
                            for item in candidates)
                    and all(not item["peer_port"] for item in candidates
                            if item["connected_to_mac"] != source)):
                selected = direct_peer
        elif not candidates and downstream_lan:
            selected = index.rooted_lldp_upstream(target, connections)
        elif not candidates and len(connections) == 1:
            selected = connections[0]
    # Refine AVM LAN attachment only when the switch is on the same
    # AVM router port and the FDB ingress differs from its uplink.
    # A missing TR-064 interface must not disable an otherwise unambiguous
    # AVM LAN/FDB refinement. Only infer the medium if that refinement succeeds.
    # An explicit interface or conflicting active mesh medium is not overridden.
    # A repeater can report the master plus the very switch through
    # which the master is reachable. Accept this only after the entire
    # FDB cascade and every additional mesh peer have been validated.
    possible_redundant_mesh = (
        target in index.access_point_macs
        and selected is not None
        and selected["connected_to_mac"] in router_macs
        and len(active_mesh) > 1
    )
    missing_interface_lan = (
        not interface
        and (len(active_mesh) == 1 or possible_redundant_mesh)
        and not conflicting_mesh_medium
    )
    if (kind == "lan" or missing_interface_lan) and selected and selected["evidence"] == "avm_mesh":
        candidates = []
        # AVM may already name a switch as the logical parent instead of
        # the master. Only refine further if FDB also maps its direction
        # toward the known master and the reported client port agrees.
        peer = selected["connected_to_mac"]
        if (peer in index.switch_macs and len(router_macs) == 1
                and len(active_mesh) == 1 and not conflicting_mesh_medium):
            root = next(iter(router_macs))
            ingress = index._unique_fdb_port(peer, target)
            uplink = index._unique_fdb_port(peer, root)
            reported = selected.get("peer_port")
            port_matches, _ = index._port_candidates(
                {"source_port_id": reported, "source_port_number": reported},
                index.fdb_ports.get(peer, ()),
            )
            if ingress and uplink and uplink != ingress and (not reported or port_matches == {ingress}):
                downstream = resolve_cascaded_fdb(index, peer, target, ingress, root)
                if downstream:
                    candidates.append(downstream[:2])
        for entry in reachable:
            switch = entry["switch_mac"]
            port = entry["interface_name"]
            if not port or switch == target or switch == selected["connected_to_mac"]:
                continue
            downstream = (
                resolve_cascaded_fdb(index, switch, target, port, selected["connected_to_mac"])
                if (len(active_mesh) == 1 or possible_redundant_mesh)
                and not conflicting_mesh_medium else None
            )
            verified_mesh_path = len(active_mesh) == 1 or (
                possible_redundant_mesh and index.mesh_cascade_agrees(
                    target, selected["connected_to_mac"], switch, downstream, active_mesh,
                )
            )
            if possible_redundant_mesh and not verified_mesh_path:
                continue
            uplinks = index.uplinks.get((switch, selected["connected_to_mac"]), ())
            if uplinks:
                # Preserve the existing AVM/FDB path and its ambiguity checks.
                if len(uplinks) != 1:
                    continue
                uplink, router_port = uplinks[0]
                if not uplink or not router_port or router_port != selected.get("peer_port") or port == uplink:
                    continue
            else:
                # A non-AVM switch may have no reported Mesh LAN link at all.
                # A matched LLDP uplink also establishes a path to the router.
                if not verified_mesh_path or conflicting_mesh_medium:
                    continue
                if not index.lldp_fdb_attachment(
                    switch, target, port, selected["connected_to_mac"], selected.get("peer_port"),
                    downstream=downstream,
                ):
                    continue
            candidates.append(downstream[:2] if downstream else (switch, port))
        if len(set(candidates)) == 1:
            if missing_interface_lan:
                result["connection_type"] = "lan"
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
    # An explicitly reported virtual AVM segment may have one independently
    # classified switch as its logical representative. Project its logical path, not its identity.
    # Never present the segment membership as a confirmed physical link.
    segment_path = index.avm_segment_paths.get(target)
    if (
        segment_path
        and (kind == "lan" or not interface)
        and selected
        and selected["evidence"] == "avm_mesh"
        and selected["connected_to_mac"] == segment_path["segment_mac"]
    ):
        parent = segment_path["parent_mac"]
        selected = {
            "connected_to": names.get(parent, parent),
            "connected_to_mac": parent,
            "connected_to_port": None,
            "peer_port": segment_path["parent_port"],
            "evidence": "avm_mesh_segment",
            "via_segment_mac": segment_path["segment_mac"],
            "connection_scope": "logical_segment_inferred",
        }
        result["connection_type"] = "lan"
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
        index = ConnectionIndex(snapshot)
        views = {mac: connection_details(mac, host, snapshot, index=index)
                 for mac, host in hosts.items()}
        self._published = (snapshot, views)

    def view(self, mac: str) -> tuple[dict[str, Any], dict[str, Any]]:
        snapshot, views = self._published
        # A retired or not-yet-published MAC carries no connection evidence.
        return snapshot, views.get(mac, {})
