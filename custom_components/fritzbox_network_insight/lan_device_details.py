"""Join existing FDB reachability with observed switch IF-MIB telemetry.

This enriches device details only. It neither creates nor changes topology edges.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Mapping

from .device import normalize_mac
from .device_details import DeviceDetails, DetailObservation


def _observed_access(details: DeviceDetails) -> tuple[str, str | None]:
    """Classify the endpoint from its own observations, never its FDB path."""
    types = {
        str(item.value).strip().lower()
        for item in details.values("interface_type")
        if isinstance(item.value, str)
    }
    wlan = bool(types & {"802.11", "wlan", "wifi", "wi-fi"})
    ethernet = bool(types & {"ethernet", "lan"})
    if wlan and ethernet:
        return "unknown", None
    if wlan:
        peers = {
            peer
            for item in details.values("mesh_reported_link")
            if isinstance(item.value, Mapping)
            and str(item.value.get("link_type", "")).upper() == "WLAN"
            and str(item.value.get("link_state", "")).upper() == "CONNECTED"
            if (peer := normalize_mac(item.value.get("peer_mac"))) is not None
        }
        return "wlan", next(iter(peers)) if len(peers) == 1 else None
    if ethernet:
        return "ethernet", None
    return "unknown", None


def _timestamp(value):
    try:
        result = datetime.fromisoformat(value)
        return result if result.tzinfo is not None else None
    except (ValueError, TypeError):
        return None


def _live_measurements(hosts):
    readings = {}
    for host in (hosts or {}).values():
        for row in host.get("switch_port_observations", ()):
            if not isinstance(row, Mapping):
                continue
            key = (row.get("switch_mac"), row.get("if_index"), row.get("interface_name"))
            stamp = _timestamp(row.get("observed_at"))
            if stamp is None or row.get("oper_status") not in {
                "up", "down", "testing", "unknown", "dormant", "not_present", "lower_layer_down"
            }:
                continue
            old = readings.get(key)
            if old is None or stamp > _timestamp(old["observed_at"]):
                readings[key] = row
    return readings


def _current_port(port, switch, observed_at, live):
    """Prefer newer exact live IF-MIB state, never manufacture a speed."""
    value = dict(port)
    reading = live.get((switch, port.get("if_index"), port.get("interface_name")))
    old = _timestamp(observed_at)
    if reading and (old is None or _timestamp(reading["observed_at"]) >= old):
        value["oper_status"] = reading["oper_status"]
        value["oper_status_source"] = "ifOperStatus_live"
        value["oper_status_observed_at"] = reading["observed_at"]
        observed_at = reading["observed_at"]
    if value.get("oper_status") in {"down", "not_present", "lower_layer_down"}:
        value.pop("reported_speed_mbps", None)
        value.pop("speed_source", None)
    return value, observed_at


def add_lan_port_details(
    devices: Mapping[str, DeviceDetails],
    discovery_results: Mapping[str, Mapping[str, Any]],
    fdb_observations: Mapping[str, list[Mapping[str, Any]]],
    live_hosts: Mapping[str, Mapping[str, Any]] | None = None,
) -> None:
    """Attach port measurements only when the switch and interface match."""
    live = _live_measurements(live_hosts)
    # Update the switch's derived IF-MIB details too, including LLDP consumers.
    for switch, details in devices.items():
        items = details.values("snmp_port_telemetry")
        if items:
            refreshed = []
            for item in items:
                if isinstance(item.value, Mapping):
                    value, stamp = _current_port(item.value, switch, item.observed_at, live)
                    refreshed.append(DetailObservation(value, item.source, stamp))
                else:
                    refreshed.append(item)
            details.observations["snmp_port_telemetry"] = refreshed
    # Rebuild this derived source on every invocation, retaining other sources.
    for details in devices.values():
        remaining = [item for item in details.values("lan_switch_port")
                     if item.source != "snmp_v3_if_mib+fdb"]
        if remaining:
            details.observations["lan_switch_port"] = remaining
        else:
            details.observations.pop("lan_switch_port", None)
    for switch_mac, discovery in discovery_results.items():
        source = normalize_mac(switch_mac)
        if source is None or discovery.get("port_telemetry_status") != "ok":
            continue
        try:
            ports = json.loads(discovery.get("port_telemetry", "[]"))
        except (TypeError, ValueError):
            continue
        if not isinstance(ports, list):
            continue
        by_index = {
            str(port["if_index"]): port
            for port in ports
            if isinstance(port, dict)
            and isinstance(port.get("if_index"), int)
            and isinstance(port.get("interface_name"), str)
        }
        for observation in fdb_observations.get(source, ()):
            if not isinstance(observation, Mapping):
                continue
            if observation.get("connection") != "reachable_via_port":
                continue
            target = normalize_mac(observation.get("target_mac"))
            if target is None or target not in devices:
                continue
            port = by_index.get(str(observation.get("if_index") or ""))
            if port is None:
                continue
            # Match the interface identity from the same FDB observation.
            name = observation.get("interface_name")
            if name and name != port["interface_name"]:
                continue
            port, observed_at = _current_port(port, source,
                discovery.get("port_telemetry_observed_at", discovery.get("last_run")), live)
            access, access_peer = _observed_access(devices[target])
            value = {
                "switch_mac": source,
                "if_index": port["if_index"],
                "interface_name": port["interface_name"],
                "bridge_port": observation.get("bridge_port"),
                "vlan_id": observation.get("vlan_id"),
                "connection": "reachable_via_port",
                "evidence": "fdb",
                "endpoint_access": access,
                "direct_connection": "unknown",
            }
            if access_peer is not None:
                value["wlan_peer_mac"] = access_peer
            # This is the speed of the switch interface, never the endpoint.
            for key in ("reported_speed_mbps", "speed_source", "oper_status",
                        "oper_status_source", "oper_status_observed_at"):
                if key in port:
                    value["switch_port_" + key] = port[key]
            devices[target].add(
                "lan_switch_port",
                value,
                source="snmp_v3_if_mib+fdb",
                observed_at=observed_at,
            )
