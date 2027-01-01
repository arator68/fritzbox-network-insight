"""Resolve logical paths through already known, observed SNMP switches.

This is a read-only refinement of an established attachment. FDB alone never
creates a confirmed physical link. The projection index is shared by all
devices in the batch; no polling or persisted data is added.
"""
from __future__ import annotations


def _lldp_direction_agrees(index, parent, peer, ingress, uplink):
    """Reject mapped LLDP ports that disagree with either FDB direction."""
    for source, remote, link in index.direct.get(parent, ()):
        if {source, remote} != {parent, peer}:
            continue
        for switch, expected in ((parent, ingress), (peer, uplink)):
            local = link if source == switch else {"source_port_id": link.get("target_port_id")}
            matches, _ = index._port_candidates(local, index.fdb_ports.get(switch, ()))
            if matches and matches != {expected}:
                return False
    return True


def resolve_cascaded_fdb(index, switch, client, port, upstream):
    """Find a unique deepest logical FDB attachment from an established path.

    A switch seeing both another known switch and the client on the same
    port is a transit candidate, not proof of a link. The other switch
    must see the established upstream switch or router on a different
    port than the client. If both are observed they must agree. LLDP may
    corroborate but must not contradict that direction. Compare only
    observed, uniquely mapped interfaces.
    """
    if switch not in index.switch_macs or index._unique_fdb_port(switch, client) != port:
        return None
    candidates = {
        peer: index._unique_fdb_port(peer, client)
        for peer, _ in index.reachable.get(client, ())
        if peer in index.switch_macs and peer not in {client, upstream}
    }
    candidates = {peer: label for peer, label in candidates.items() if label}
    if len(candidates) < 2:
        return None

    def children(parent):
        ingress = candidates[parent]
        neighbors = index._port_neighbors(parent, ingress) - {client}
        for peer, endpoint in candidates.items():
            if peer == parent or (neighbors and neighbors != {peer}):
                continue
            # A uniquely matched LLDP neighbor can substitute for the
            # parent's missing learned switch MAC, but not contradict it.
            toward_peer = index.fdb_interfaces.get((parent, peer), set())
            if toward_peer != {ingress}:
                if toward_peer or neighbors != {peer} or not any(
                    source == parent and remote == peer
                    and index._port_candidates(link, index.fdb_ports[parent])[0] == {ingress}
                    for source, remote, link in index.direct.get(parent, ())
                ):
                    continue
            # Switch management MACs need not appear in every FDB. A
            # learned MAC of the already established upstream router
            # can independently identify the direction toward it.
            toward_upstream = (
                index.fdb_interfaces.get((peer, parent), set())
                | index.fdb_interfaces.get((peer, upstream), set())
            )
            if len(toward_upstream) != 1:
                continue
            toward_parent = next(iter(toward_upstream))
            if not toward_parent or toward_parent == endpoint:
                continue
            # A mapped LLDP link between the two known switches must
            # agree with their FDB directions. Unmapped LLDP does not
            # establish a port and cannot substitute for FDB.
            if not _lldp_direction_agrees(index, parent, peer, ingress, toward_parent):
                continue
            # Do not join explicitly disjoint client VLAN observations.
            left = index.fdb_vlans.get((parent, client), set())
            right = index.fdb_vlans.get((peer, client), set())
            if left and right and not left.intersection(right):
                continue
            peer_neighbors = index._port_neighbors(peer, toward_parent)
            if peer_neighbors and parent not in peer_neighbors:
                # An LLDP neighbor may be an intermediate switch on the
                # path to parent. Only accept that if it is independently
                # observed on the parent's ingress and on this uplink.
                if len(peer_neighbors) != 1:
                    continue
                intermediate = next(iter(peer_neighbors))
                if (intermediate not in candidates
                        or index._unique_fdb_port(parent, intermediate) != ingress
                        or index._unique_fdb_port(peer, intermediate) != toward_parent):
                    continue
            yield peer

    # A chain can expose several transitive candidates on the first port.
    # Traverse all of them and only accept one common terminal switch.
    # Avoid recursion and reject cycles rather than invent a direction.
    graph = {}
    pending = [switch]
    while pending:
        parent = pending.pop()
        if parent in graph:
            continue
        graph[parent] = set(children(parent))
        pending.extend(graph[parent] - graph.keys())
    if len(graph) < 2:
        return None
    remaining = {peer: set(edges) for peer, edges in graph.items()}
    leaves = {peer for peer, edges in remaining.items() if not edges}
    if len(leaves) != 1:
        return None
    leaf = next(iter(leaves))
    # Remove sinks until all vertices are consumed. A residual cycle is
    # contradictory evidence, even if it also has an exit to the leaf.
    while remaining:
        sinks = {peer for peer, edges in remaining.items() if not edges}
        if not sinks:
            return None
        for peer in sinks:
            del remaining[peer]
        for edges in remaining.values():
            edges.difference_update(sinks)
    leaf_port = candidates[leaf]
    if index._port_neighbors(leaf, leaf_port) - {client}:
        return None
    # Stronger client LLDP must agree with the selected switch/port.
    for source, remote, link in index.direct.get(client, ()):
        if (remote if source == client else source) != leaf:
            return None
        local = link if source == leaf else {"source_port_id": link.get("target_port_id")}
        matches, _ = index._port_candidates(local, index.fdb_ports[leaf])
        if matches and matches != {leaf_port}:
            return None
    return leaf, leaf_port, set(graph) - {switch}
