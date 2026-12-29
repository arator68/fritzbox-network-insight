"""Resolve a logical AVM LAN segment without merging MAC identities.

AVM may report a FA:CE:... placeholder for a shared LAN segment. A
placeholder is not a switch's hardware MAC. Only a uniquely anchored
segment with one independently classified switch can suggest logical
parentage. Neither the segment nor its representative proves a cable or
a switch port. Keep the original Mesh observations unchanged.
"""
from __future__ import annotations

import re
from collections import defaultdict
from itertools import chain
from typing import Any, Mapping

from .lldp_matcher import normalize_mac


def _role(node):
    return str(node.get("mesh_role") or "").strip().lower()


def _is_placeholder(mac, node):
    # The prefix alone is not sufficient: an independently identified host
    # or a host with a real management IP must not be reinterpreted.
    return (
        mac.startswith("FA:CE:")
        and _role(node) in {"", "unknown"}
        and not node.get("device_type")
        and not node.get("device_type_source")
        and not str(node.get("ip_address") or "").strip()
    )


def resolve_avm_segments(
    nodes: Mapping[str, Mapping[str, Any]],
    mesh_links: list[dict[str, Any]],
    direct_links: list[dict[str, Any]],
    reachable: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Suggest parents within a single explicitly reported LAN segment.

    All inputs are read-only. Work from the full Mesh link list, before
    pairwise deduplication can hide contradictory router port observations.
    """
    placeholders = {mac for mac, node in nodes.items() if _is_placeholder(mac, node)}
    if not placeholders:
        return {}

    # This is a fallback for segments without independent port evidence.
    # Do not replace LLDP or FDB observations, including observations
    # involving the candidate representative itself.
    observed = {
        mac for row in chain(direct_links, reachable)
        for field in ("source_mac", "target_mac")
        if (mac := normalize_mac(row.get(field)))
    }
    active = defaultdict(set)
    for row in mesh_links:
        if not isinstance(row, Mapping) or row.get("link_state") != "CONNECTED":
            continue
        a, b = normalize_mac(row.get("source_mac")), normalize_mac(row.get("target_mac"))
        if not a or not b or a == b:
            continue
        kind = str(row.get("link_type") or "").upper()
        local, peer = (str(row.get(field) or "").strip()
                       for field in ("source_interface", "target_interface"))
        learned = row.get("learned_via_lldp") is True
        active[a].add((b, kind, local, peer, learned))
        active[b].add((a, kind, peer, local, learned))

    def member_has_only_segment(mac, segment):
        node = nodes.get(mac, {})
        interface = str(node.get("interface_type") or "").strip().lower()
        if interface not in {"", "ethernet", "lan"}:
            return False
        if node.get("known_host") is not True or mac in observed:
            return False
        lan = []
        for peer, medium, local, remote, _ in active[mac]:
            if medium == "LAN":
                lan.append(peer)
                continue
            # Explicit downstream WLAN clients of a wired repeater are
            # not another upstream. Unknown or actual uplinks are conflicts.
            if not (
                medium == "WLAN"
                and node.get("device_type") in {"repeater", "access_point"}
                and local.upper().startswith("AP:")
                and (not remote or remote.upper().startswith("UPLINK:"))
                and _role(nodes.get(peer, {})) != "master"
            ):
                return False
        return len(lan) == 1 and lan[0] == segment

    paths = {}
    for segment in sorted(placeholders - observed):
        links = active[segment]
        if not links or any(medium != "LAN" or peer in placeholders
                            for peer, medium, *_ in links):
            continue
        routers = [row for row in links if (
            _role(nodes.get(row[0], {})) == "master"
            or nodes.get(row[0], {}).get("device_type") == "router"
        )]
        if len(routers) != 1:
            continue
        router, _, _, router_port, learned = routers[0]
        if (_role(nodes.get(router, {})) != "master" or not learned
                or not re.fullmatch(r"LAN[: ]+\d+", router_port, re.I)):
            continue

        # A switch must have its own explicit segment membership and
        # independent classification. A switch somewhere else on the
        # network, a matching vendor, or a similar MAC are not evidence.
        switches = {row[0] for row in links
                    if nodes.get(row[0], {}).get("device_type") == "switch"}
        if len(switches) != 1:
            continue
        switch = next(iter(switches))
        if not member_has_only_segment(switch, segment):
            continue

        paths[switch] = {
            "segment_mac": segment, "parent_mac": router,
            "parent_port": router_port,
        }
        for member, *_ in links:
            if member in {router, switch} or not member_has_only_segment(member, segment):
                continue
            paths[member] = {
                "segment_mac": segment, "parent_mac": switch,
                "parent_port": None,
            }
    return paths
