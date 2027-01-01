"""Map-ready presentation of existing Network Insight observations.

No new topology evidence is created here. Existing central connection
resolvers select associations; layout rows only position those associations.
"""
from __future__ import annotations

from collections import defaultdict, deque
from datetime import datetime, timezone
from ipaddress import ip_address
from math import ceil, isfinite

from .connection_details import ConnectionIndex, connection_details
from .device import normalize_mac
from .wlan_connection_metadata import connection_metadata
from .wlan_device_attributes import wlan_details_attribute
from .wlan_metric_sensors import WLAN_METRICS, metric_observation
from .lan_port_metadata import lan_port_reading, avm_lan_metrics
from .network_health_view import assess_wlan_signal
from .map_icons import select_map_icon


def _signal(rows):
    """Provide an icon grade, not a fabricated measured signal percentage."""
    for field in ("wifi_signal_strength", "repeater_tr064_wifi_signal_strength",
                  "wifi_mesh_signal_rx_raw", "mesh_rx_rcpi_raw"):
        for row in rows:
            if row.get("field") != field:
                continue
            value = row.get("value")
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                continue
            if not isfinite(value):
                continue
            derived = field in ("wifi_mesh_signal_rx_raw", "mesh_rx_rcpi_raw")
            if derived:
                if not -120 <= value < 0:
                    continue
                # Preserve the old icon scale as a display grade only.
                grade = max(0, min(100, 2 * (100 + value)))
            else:
                if not 0 <= value <= 100:
                    continue
                grade = value
            return {
                "bars": ceil(grade / 25),
                "quality": "good" if grade >= 70 else "fair" if grade >= 40 else "poor",
                "observation": dict(row), "derived_grade": derived,
            }
    return None



# Repeater polling is normally every 300 seconds. Allow one missed cycle
# and a host scan; never use an indefinitely retained repeater snapshot.
REPEATER_SIGNAL_MAX_AGE = 660
# Mesh observations must also be recent; retained snapshots are not live data.
MESH_SIGNAL_MAX_AGE = 660


def build_wlan_peer_sources(hosts):
    """Index uniquely owned, valid IP addresses for this host snapshot.

    Preserve exact host keys and ip_address equality (including IPv6).
    Duplicate ownership is ambiguous, not a reason to choose a peer.
    """
    addresses = {}
    owners = defaultdict(list)
    for mac, host in hosts.items():
        try:
            address = ip_address((host or {}).get("ip_address"))
        except (ValueError, TypeError):
            continue
        addresses[mac] = address
        owners[address].append(mac)
    return {mac: f"tr064_repeater:{address}" for mac, address in addresses.items()
            if owners[address] == [mac]}


def _verified_mesh_signal(rows, canonical, aliases, now):
    """Classify only the latest unambiguous Mesh sample for the selected AP."""
    samples = defaultdict(list)
    for row in rows:
        if row.get("source") != "avm_mesh_radio":
            continue
        try:
            stamp = datetime.fromisoformat(row.get("observed_at"))
            if stamp.utcoffset() is None:
                return None
        except (TypeError, ValueError):
            return None
        samples[stamp].append(row)
    if not samples:
        return None
    latest = max(samples)
    if not 0 <= (now - latest).total_seconds() <= MESH_SIGNAL_MAX_AGE:
        return None
    sample = samples[latest]
    radios = {normalize_mac(row.get("value")) for row in sample
              if row.get("field") == "mesh_connected_ap_interface_mac"}
    if len(radios) != 1 or None in radios:
        return None
    radio = next(iter(radios))
    if normalize_mac(aliases.get(radio, radio)) != canonical:
        return None
    for field, expected in (
        ("mesh_connected_ap_interface_ref_matches_link", True),
        ("mesh_connected_ap_interface_type", "WLAN"),
    ):
        values = [row.get("value") for row in sample if row.get("field") == field]
        if not values or any(type(value) is not type(expected) or value != expected
                             for value in values):
            return None
    owners = [row.get("value") for row in sample if row.get("field") == "peer_node_uid"]
    if owners and any(owner != owners[0] for owner in owners):
        return None
    signals = [row for row in sample
               if row.get("field") in ("wifi_mesh_signal_rx_raw", "mesh_rx_rcpi_raw")]
    if not signals:
        return None
    # The two raw RX fields describe the same reading. Do not select one
    # from conflicting or invalid observations in a flattened snapshot.
    values = [row.get("value") for row in signals]
    if any(type(value) not in (int, float) or not isfinite(value)
           or not -120 <= value < 0 or value != values[0] for value in values):
        return None
    return _signal(signals)


def _assess_with_mesh_fallback(rows, mesh_rows, canonical, aliases, now):
    signal = assess_wlan_signal(rows, _signal)
    if signal is not None:
        return signal
    rejected = _signal(rows)
    if (rejected is None or rejected["derived_grade"]
            or rejected["observation"]["value"] != 0):
        return None
    # Only an unconfirmed zero can be replaced, and only by a recent,
    # independently verified reading of the same connected AP.
    return _verified_mesh_signal(mesh_rows, canonical, aliases, now)


def select_wlan_signal(rows, metadata, hosts, mesh, *, now=None, peer_sources=None):
    """Use a verified Mesh peer's current TR-064 sample when available.

    Resolve only explicit MAC aliases and a unique current IP. Never pick
    the strongest signal, infer an AP from a name, or overwrite raw rows.
    Only an unconfirmed zero permits a verified, current Mesh fallback.
    """
    peer = metadata.get("peer") or {}
    if peer.get("source") == "avm_mesh":
        raw = normalize_mac(peer.get("peer_mac"))
        aliases = mesh.get("aliases") or {}
        canonical = normalize_mac(aliases.get(raw, raw))
        sources = peer_sources if peer_sources is not None else build_wlan_peer_sources(hosts)
        source = sources.get(canonical)
        if source is not None:
            current = now or datetime.now(timezone.utc)
            matched = [row for row in rows if row.get("source") == source]
            if matched:
                fresh = []
                for row in matched:
                    try:
                        stamp = datetime.fromisoformat(row.get("observed_at"))
                        if stamp.utcoffset() is not None and 0 <= (current - stamp).total_seconds() <= REPEATER_SIGNAL_MAX_AGE:
                            fresh.append(row)
                    except (TypeError, ValueError):
                        continue
                # A zero with no same-read positive rate is unknown.
                # Never replace it with an older or unrelated AP value.
                return _assess_with_mesh_fallback(fresh, rows, canonical, aliases, current)
            # With a known peer, do not promote another addressed
            # repeater's measurement when this peer has no sample.
            rows = [row for row in rows
                    if not str(row.get("source") or "").startswith("tr064_repeater:")]
            return _assess_with_mesh_fallback(rows, rows, canonical, aliases, current)
    return assess_wlan_signal(rows, _signal)


def _layout_rows(component_ids, edges, routers):
    """Layout only: all supplied edges survive, including cycles/cross-links."""
    neighbors = defaultdict(set)
    for edge in edges:
        a, b = edge["source"], edge["target"]
        neighbors[a].add(b)
        neighbors[b].add(a)
    rows = defaultdict(list)
    visited = set()
    for root in [*routers, *component_ids]:
        if root in visited:
            continue
        visited.add(root)
        queue = deque([(root, 0)])
        while queue:
            node, level = queue.popleft()
            rows[level].append(node)
            for peer in sorted(neighbors[node]):
                if peer not in visited:
                    visited.add(peer)
                    queue.append((peer, level + 1))
    return [rows[level] for level in sorted(rows)]


def _device_connection_metrics(mac, online, connection, wlan, rows, snapshot, details,
                               *, wlan_metrics=None):
    """Reuse the sensor readers; preserve values, units and measurement evidence."""
    result = {}
    if online is not True:
        return result
    kind = connection["connection_type"]
    selected = connection.get("selected_connection")
    if kind == "wlan":
        if wlan.get("band"):
            result["band"] = dict(wlan["band"])
        for key in ("channel", "channel_width", "signal_strength", "rx_rate", "tx_rate"):
            observation = (metric_observation(rows, key) if wlan_metrics is None
                           else wlan_metrics.get(key))
            if observation is None or not isfinite(observation["value"]):
                continue
            unit = WLAN_METRICS[key][2]
            if key == "signal_strength" and observation.get("source_field") == "mesh_rx_rcpi_raw":
                unit = "dBm"
            result[key] = {**observation, "unit": unit}
    elif kind == "lan" or (kind == "unknown" and selected and selected.get("evidence") == "lldp_last_observed"):
        result.update(avm_lan_metrics(mac, connection, snapshot, details))
        for key in ("switch_port", "port_speed"):
            value, attrs = lan_port_reading(mac, key, selected, snapshot, details)
            if value is not None:
                result[key] = {"value": value, **attrs,
                               "unit": "Mbit/s" if key == "port_speed" else None}
    return result


_IDENTITY_FIELDS = (
    "device_manufacturer", "device_model", "device_model_id",
    "device_hardware_version", "device_software_version", "mac_vendor",
)


def _identity_sources(host, node):
    """Project only explicit field-level provenance for displayed identity values.

    A device classification, raw registry candidate or matching MAC vendor
    does not establish the source of a different identity field.
    """
    registry_sources = host.get("registry_identity_sources")
    if not isinstance(registry_sources, dict):
        registry_sources = {}
    result = {}
    for field in _IDENTITY_FIELDS:
        value = node.get(field)
        if not isinstance(value, str) or value.strip().casefold() in {
            "", "unknown", "unbekannt", "unavailable", "none", "n/a", "not available",
        }:
            continue
        raw_field = field
        if field == "device_software_version" and not host.get(field):
            raw_field = "device_firmware_version"
        record = registry_sources.get(raw_field)
        if isinstance(record, dict) and record.get("source") == "ha_registry":
            domains = record.get("integrations")
            if isinstance(domains, (list, tuple)):
                names = sorted({d.strip() for d in domains if isinstance(d, str) and d.strip()})
                if names:
                    result[field] = "ha_registry · " + ", ".join(names)
                    continue
        source = host.get(raw_field + "_source")
        if raw_field == "device_firmware_version":
            source = host.get("device_firmware_source") or source
        if isinstance(source, str) and source.strip():
            result[field] = source.strip()
    return result


def _component_detail_views(nodes, groups):
    """Show only the selected component and its already assigned end devices.

    Other infrastructure components remain in the overview. No new topology
    resolution takes place; endpoint evidence is preserved.
    """
    def batches(ids):
        return [ids[i:i + 4] for i in range(0, len(ids), 4)]

    result = {}
    for mac, group in groups.items():
        local_edges = []
        device_ids = list(group["device_ids"])
        for device_mac in device_ids:
            peer = nodes[device_mac]["peer"]
            # The group was already selected by the central resolver. Preserve
            # its original evidence rather than upgrading reachability to LLDP.
            if peer and peer["mac"] == mac:
                local_edges.append({
                    "source": mac, "target": device_mac,
                    "evidence": peer["evidence"], "medium": peer["medium"],
                    "physical_link_confirmed": peer["physical_link_confirmed"],
                })
        result[mac] = {
            "node_ids": [mac, *device_ids],
            "edges": local_edges,
            "layout_rows": [[mac], *batches(device_ids)],
        }
    return result


def _full_map_view(nodes, components, component_edges, detail_views, routers,
                   unassigned, offline):
    """Project the existing resolver results for a complete map.

    Unassigned/offline end devices are shown without fabricated links.
    The row batches are only visual placement, never topology resolution.
    """
    edges = [*component_edges]
    assigned = []
    for component in components:
        detail = detail_views[component]
        assigned.extend(detail["node_ids"][1:])
        edges.extend(detail["edges"])

    # Keep connected devices near their already assigned components. Limit
    # row width so a large single WLAN group is still reasonably navigable.
    rows = []
    for row in _layout_rows([*components, *assigned], edges, routers):
        rows.extend(row[i:i + 12] for i in range(0, len(row), 12))
    for ids in (unassigned, offline):
        rows.extend(ids[i:i + 8] for i in range(0, len(ids), 8))

    return {
        "node_ids": list(nodes),
        "edges": edges,
        "layout_rows": rows,
        "offline_ids": [mac for mac, node in nodes.items() if node["online"] is False],
    }


def build_network_center(hosts, snapshot, details, mesh, *, entity_ids=None,
                         router_names=None, wlan_views=None):
    """Project a single coordinator snapshot, independent of HA sensor states."""
    raw_hosts = hosts
    hosts = {mac: host for raw, host in raw_hosts.items()
             if (mac := normalize_mac(raw))}
    # The published metadata resolved peers using the original host keys.
    # If normalization changes those keys, use the original map projection path.
    if len(hosts) != len(raw_hosts) or any(mac not in raw_hosts for mac in hosts):
        wlan_views = None
    wlan_views = wlan_views or {}
    snapshot_nodes = {normalize_mac(node.get("mac")): node
                      for node in snapshot.get("nodes", [])}
    aliases = mesh.get("aliases") or {}
    entity_ids = entity_ids or {}
    router_names = router_names or {}
    nodes = {}
    confirmed_connections = {}
    connection_index = ConnectionIndex(snapshot)
    peer_sources = build_wlan_peer_sources(hosts)
    for mac, host in sorted(hosts.items()):
        observed_node = snapshot_nodes.get(mac, {})
        device_type = observed_node.get("device_type") or host.get("device_type")
        kind = str(device_type or "").strip().lower().replace(" ", "_")
        if kind not in {"router", "switch", "repeater", "access_point"}:
            kind = "device"
        active = host.get("status_active", host.get("active"))
        online = active if isinstance(active, bool) else None
        connection = connection_details(mac, host, snapshot, index=connection_index)
        confirmed_connections[mac] = connection["connections"]
        observations = details.get(mac)
        published = wlan_views.get(mac)
        wlan = (published["metadata"] if published is not None else
                connection_metadata(mac, host, observations, hosts, mesh))
        selected = connection.get("selected_connection")
        peer = None
        if connection["connection_type"] == "wlan":
            reported = wlan.get("peer")
            if reported:
                peer = {"mac": reported.get("peer_mac"), "name": reported.get("value"),
                        "evidence": reported.get("source"), "medium": "wlan",
                        "physical_link_confirmed": False}
        elif selected:
            peer = {"mac": selected.get("connected_to_mac"),
                    "name": selected.get("connected_to"), "port": selected.get("peer_port"),
                    "evidence": selected.get("evidence"),
                    "medium": "lan" if (connection["connection_type"] == "lan" or
                                        selected.get("evidence") == "lldp_last_observed") else None,
                    "physical_link_confirmed": selected.get("evidence") == "lldp_last_observed"}
            if selected.get("evidence") == "avm_mesh_segment":
                peer.update(via_segment_mac=selected["via_segment_mac"],
                            connection_scope=selected["connection_scope"])
        if peer:
            raw_peer = normalize_mac(peer["mac"])
            canonical = normalize_mac(aliases.get(raw_peer, raw_peer))
            # Only an explicit MAC/AVM alias is accepted. Never match names.
            peer_mac = canonical if canonical in hosts else raw_peer
            if not peer_mac or peer_mac == mac:
                peer = None
            else:
                peer["mac"] = peer_mac
        rows = (published["rows"] if published is not None else
                wlan_details_attribute(observations, host.get("interface_type")))
        # Sensor metrics require raw TR-064 active=True; the map uses resolved
        # online status. Preserve its own reading path when these differ.
        wlan_metrics = (published["metrics"] if published is not None
                        and host.get("active") is True else None)
        map_icon, map_icon_source = select_map_icon(kind, device_type, host)
        node = {
            "id": mac, "mac": mac, "kind": kind, "device_type": device_type,
            "map_icon": map_icon, "map_icon_source": map_icon_source,
            "name": (router_names.get(mac) or host.get("display_name")
                     or host.get("dns_name") or host.get("name") or mac),
            "online": online, "peer": peer,
            "connection_type": connection["connection_type"],
            "signal": select_wlan_signal(rows, wlan, hosts, mesh, peer_sources=peer_sources) if online is True and connection["connection_type"] == "wlan" else None,
            "connection_metrics": _device_connection_metrics(mac, online, connection, wlan, rows, snapshot, details,
                                                            wlan_metrics=wlan_metrics),
        }
        for field in ("ip_address", "dns_name", "last_verified_dns_name", "display_name_source",
                      "device_manufacturer", "device_model",
                      "device_model_id", "device_software_version", "device_hardware_version",
                      "mac_vendor", "status_source"):
            value = host.get(field)
            if value is not None and value != "":
                node[field] = value
        if "device_software_version" not in node:
            firmware = host.get("device_firmware_version")
            if isinstance(firmware, str) and firmware.strip():
                node["device_software_version"] = firmware
        identity_sources = _identity_sources(host, node)
        if identity_sources:
            node["identity_sources"] = identity_sources
        if entity_ids.get(mac):
            node["status_entity_id"] = entity_ids[mac]
        nodes[mac] = node

    components = [mac for mac, node in nodes.items() if node["kind"] != "device"]
    component_set = set(components)
    groups = {mac: {"component_id": mac, "device_ids": []} for mac in components}
    offline, unassigned = [], []
    # Retain all LLDP-confirmed component relations already exposed by the
    # central resolver, even when it cannot select a single upstream peer.
    # This is not a fallback for assigning end devices to components.
    edges_by_pair = {}
    def add_edge(source, target, evidence, medium, confirmed):
        if source not in component_set or target not in component_set or source == target:
            return
        key = (*sorted((source, target)), medium)
        existing = edges_by_pair.get(key)
        if existing and (existing["physical_link_confirmed"] or not confirmed):
            return
        edges_by_pair[key] = {"source": source, "target": target,
                              "evidence": evidence, "medium": medium,
                              "physical_link_confirmed": confirmed}

    connection_count = 0
    for mac, node in nodes.items():
        peer = node["peer"]
        parent = peer["mac"] if peer else None
        if parent in nodes:
            # Use the same display name as the selected peer node.
            peer["name"] = nodes[parent]["name"]
        if parent in nodes and node["online"] is not False:
            connection_count += 1
        if mac in component_set:
            if parent in component_set:
                add_edge(parent, mac, peer["evidence"], peer["medium"],
                         peer["physical_link_confirmed"])
            for relation in confirmed_connections[mac]:
                if relation.get("evidence") == "lldp_last_observed":
                    add_edge(mac, normalize_mac(relation.get("connected_to_mac")),
                             relation["evidence"], "lan", True)
        elif node["online"] is False:
            offline.append(mac)
        elif parent in groups:
            groups[parent]["device_ids"].append(mac)
        else:
            unassigned.append(mac)
    edges = [edges_by_pair[key] for key in sorted(edges_by_pair, key=str)]
    for mac, group in groups.items():
        group["device_count"] = len(group["device_ids"])
        group["component_neighbor_count"] = len({edge["target"] if edge["source"] == mac else edge["source"]
                                                  for edge in edges
                                                  if mac in (edge["source"], edge["target"])})
    routers = [mac for mac in components if nodes[mac]["kind"] == "router"]
    counts = {kind: sum(n["kind"] == kind for n in nodes.values())
              for kind in ("router", "switch", "repeater", "access_point")}
    detail_views = _component_detail_views(nodes, groups)
    return {
        "schema_version": 1,
        "nodes": list(nodes.values()), "component_ids": components,
        "groups": list(groups.values()), "offline_ids": offline,
        "unassigned_ids": unassigned, "unassigned_count": len(unassigned),
        "component_edges": edges, "layout_rows": _layout_rows(components, edges, routers),
        "detail_views": detail_views,
        "full_view": _full_map_view(nodes, components, edges, detail_views, routers,
                                    unassigned, offline),
        "stats": {"total": len(nodes), "connections": connection_count,
                  "components": len(components),
                  "online": sum(n["online"] is True for n in nodes.values()),
                  "offline": sum(n["online"] is False for n in nodes.values()),
                  **counts},
    }
