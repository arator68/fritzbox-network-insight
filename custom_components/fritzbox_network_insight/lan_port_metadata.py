"""Shared read-only LAN port readings for sensors and network map."""
from __future__ import annotations

import re
from typing import Any


def lan_port_reading(mac, field, link, snapshot, device_details) -> tuple[str | int | None, dict[str, Any]]:
    """Use only the selected central connection and matching port observations."""
    # The peer-side LLDP port is usable only if the peer is a switch.
    # LLDP does not itself report port speed.
    if link is not None and link.get("evidence") == "lldp_last_observed":
        peer_mac = link.get("connected_to_mac")
        peer_is_switch = any(
            isinstance(node, dict)
            and str(node.get("mac") or "").upper() == str(peer_mac or "").upper()
            and str(node.get("device_type") or "").lower() == "switch"
            for node in snapshot.get("nodes", [])
        )
        if peer_is_switch:
            peer_port = link.get("peer_port")
            if field == "switch_port" and peer_port:
                match = re.search(r"/([0-9]+)$", str(peer_port))
                return (match.group(1) if match else str(peer_port)), {
                    "switch_mac": peer_mac,
                    "interface_name": peer_port,
                    "evidence": "lldp_last_observed",
                    "direct_connection": "confirmed",
                }
            if field == "port_speed":
                # Join the exact LLDP switch interface to that switch's
                # independently observed IF-MIB port telemetry.
                switch_details = device_details.get(peer_mac)
                matches = (
                    [item.value for item in switch_details.values("snmp_port_telemetry")
                     if isinstance(item.value, dict)
                     and item.value.get("interface_name") == peer_port]
                    if switch_details is not None and peer_port else []
                )
                attrs = {
                    "switch_mac": peer_mac,
                    "interface_name": peer_port,
                    "evidence": "lldp_last_observed",
                    "direct_connection": "confirmed",
                }
                if len(matches) == 1:
                    port = matches[0]
                    speed = port.get("reported_speed_mbps")
                    if isinstance(speed, (int, float)) and not isinstance(speed, bool) and speed > 0:
                        return int(speed), {
                            **attrs, "speed_source": port.get("speed_source"),
                            "oper_status": port.get("oper_status"),
                        }
                return None, attrs

    if link and link.get("evidence") == "fdb_reachable_via_port":
        switch_mac = link.get("connected_to_mac")
        interface = link.get("peer_port")
        details = device_details.get(mac)
        ports = [item.value for item in details.values("lan_switch_port")
                 if isinstance(item.value, dict)
                 and item.value.get("endpoint_access") == "ethernet"
                 and item.value.get("switch_mac") == switch_mac
                 and item.value.get("interface_name") == interface] if details else []
        if len(ports) == 1:
            port = ports[0]
            attrs = {"switch_mac": switch_mac, "interface_name": interface,
                     "evidence": "fdb_reachable_via_port", "direct_connection": "unconfirmed"}
            if field == "switch_port":
                return interface, attrs
            speed = port.get("switch_port_reported_speed_mbps")
            if isinstance(speed, (int, float)) and not isinstance(speed, bool) and speed > 0:
                return int(speed), {**attrs, "speed_source": port.get("switch_port_speed_source")}
    # Reachability alone cannot establish an endpoint port or speed.
    return None, {}



def _positive_uint(value):
    """Accept only actual positive unsigned host-list integers."""
    if isinstance(value, str) and re.fullmatch(r"[0-9]+", value.strip()):
        try:
            value = int(value.strip())
        except ValueError:
            return None
    if isinstance(value, int) and not isinstance(value, bool) and 0 < value <= 4294967295:
        return value
    return None


def avm_lan_metrics(mac, connection, snapshot, device_details):
    """Report AVM host-list LAN fields only for the matching master port.

    These are AVM-reported host-link observations, not proof of a physical
    endpoint cable, switch telemetry, duplex or measured throughput.
    """
    if connection.get("connection_type") != "lan":
        return {}
    link = connection.get("selected_connection")
    if (not link or link.get("evidence") != "avm_mesh"
            or link.get("link_type") != "LAN" or link.get("link_state") != "CONNECTED"):
        return {}
    peer = link.get("connected_to_mac")
    masters = {node.get("mac") for node in snapshot.get("nodes", [])
               if isinstance(node, dict) and str(node.get("mesh_role") or "").lower() == "master"
               and node.get("mac")}
    if masters != {peer} or not peer or peer == mac:
        return {}
    port_match = re.fullmatch(r"LAN[: ]+([0-9]+)", str(link.get("peer_port") or ""), re.I)
    mesh_port = _positive_uint(port_match.group(1)) if port_match else None
    details = device_details.get(mac)
    if details is None or details.mac != mac:
        return {}
    active = [item.value for item in details.values("online") if item.source == "tr064"]
    if len(active) != 1 or active[0] is not True:
        return {}
    def reading(field):
        observations = [item for item in details.values(field) if item.source == "tr064"]
        if len(observations) != 1:
            return None, None
        return _positive_uint(observations[0].value), observations[0].observed_at
    port, port_stamp = reading("tr064_host_port")
    if port is None or port != mesh_port:
        return {}
    result = {
        "avm_lan_port": {"value": port, "unit": None, "source": "tr064",
                         "source_field": "X_AVM-DE_Port", "evidence": "avm_mesh",
                         "router_mac": peer, "observed_at": port_stamp},
    }
    speed, speed_stamp = reading("tr064_host_speed_mbps")
    if speed is not None:
        result["avm_lan_speed"] = {
            "value": speed, "unit": "Mbit/s", "source": "tr064",
            "source_field": "X_AVM-DE_Speed", "evidence": "avm_mesh",
            "router_mac": peer, "observed_at": speed_stamp,
        }
    return result
