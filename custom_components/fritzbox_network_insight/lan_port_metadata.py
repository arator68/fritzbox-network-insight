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

