"""Vendor-neutral switch role detection from corroborating SNMP observations.

sysObjectID is a product identifier, sysName a configurable name. Neither
establishes a device class or an exact model without independent evidence.
"""
from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

SWITCH_SOURCE = "snmp_switch_evidence"
_SWITCH = re.compile(r"\b(?:ethernet\s+)?switch(?:es)?\b", re.IGNORECASE)
_OTHER_ROLE = re.compile(
    r"\b(?:router|routing\s+gateway|gateway|firewall|access[\s-]+point|"
    r"wireless|wi[\s-]?fi|wlan|repeater|modem|printer|camera|"
    r"server|storage|virtual|hypervisor|kvm|media\s+converter)\b",
    re.IGNORECASE,
)
_MAC = re.compile(r"^(?:[0-9a-f]{2}:){5}[0-9a-f]{2}$", re.IGNORECASE)
_FDB_SOURCES = {"bridge_mib_fdb", "q_bridge_mib_vlan_fdb"}
_FDB_EVIDENCE = {"bridge_mib_dynamic_fdb", "q_bridge_mib_vlan_fdb"}


def _decoded(values: Mapping[str, Any], key: str, expected: type) -> Any:
    raw = values.get(key)
    try:
        raw = json.loads(raw) if isinstance(raw, str) else raw
    except (ValueError, TypeError):
        return None
    return raw if isinstance(raw, expected) else None


def _positive(value: Any) -> int | None:
    if type(value) is int:
        return value if value > 0 else None
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,10}", value):
        number = int(value)
        return number if number > 0 else None
    return None


def _confirmed_bridge_ports(values: Mapping[str, Any], *, distinct_macs=False) -> set[int]:
    """Require learned FDB rows and an exact bridge-port to IF-MIB join.

    Neither the presence of a bridge table alone nor a logical interface
    count is evidence of a switch. Use two distinct observed bridge ports,
    not two MACs learned on one uplink. No port naming convention is used.
    """
    if (values.get("fdb_status") != "ok"
            or values.get("fdb_source") not in _FDB_SOURCES
            or values.get("fdb_truncated") not in (False, "false")
            or values.get("port_telemetry_status") != "ok"):
        return set()
    rows = _decoded(values, "fdb_entries", list)
    ports = _decoded(values, "port_telemetry", list)
    summary = _decoded(values, "fdb_status_summary", dict)
    if not rows or not ports or not summary:
        return set()
    # The reader can report reachable rows when status columns are absent.
    # Do not use that fallback as verified dynamic learning for classification.
    learned = _positive(summary.get("status_learned"))
    if (not learned or summary.get("status_missing") != 0
            or learned < len(rows)
            or _positive(values.get("fdb_entry_count")) != len(rows)):
        return set()
    interfaces = {}
    for port in ports:
        if not isinstance(port, dict):
            return set()
        index = _positive(port.get("if_index"))
        name = port.get("interface_name")
        if (index is None or index in interfaces
                or not isinstance(name, str) or not name.strip()):
            return set()
        interfaces[index] = port
    bridge_to_interface: dict[int, int] = {}
    used_interfaces: dict[int, int] = {}
    mac_ports: dict[str, int] = {}
    for row in rows:
        if not isinstance(row, dict):
            return set()
        mac = row.get("mac")
        if (not isinstance(mac, str) or not _MAC.fullmatch(mac)
                or row.get("evidence") not in _FDB_EVIDENCE
                or row.get("connection") != "reachable_via_port"):
            continue
        bridge = _positive(row.get("bridge_port"))
        index = _positive(row.get("if_index"))
        port = interfaces.get(index)
        if (bridge is None or port is None
                or row.get("interface_name") != port.get("interface_name")
                or port.get("oper_status") != "up"):
            continue
        if ((bridge in bridge_to_interface and bridge_to_interface[bridge] != index)
                or (index in used_interfaces and used_interfaces[index] != bridge)):
            return set()
        if distinct_macs:
            normalized_mac = mac.upper()
            if normalized_mac in mac_ports and mac_ports[normalized_mac] != bridge:
                return set()
            mac_ports[normalized_mac] = bridge
        bridge_to_interface[bridge] = index
        used_interfaces[index] = bridge
    return set(bridge_to_interface)


def _confirmed_lldp(values: Mapping[str, Any]) -> bool:
    """Require a complete LLDP observation with multiple advertised local ports."""
    diagnostics = _decoded(values, "lldp_diagnostics", dict)
    neighbors = _decoded(values, "lldp_neighbors", list)
    if (values.get("lldp_status") != "ok" or not diagnostics or not neighbors
            or diagnostics.get("status") != "ok"
            or diagnostics.get("local_ports_status") != "ok"
            or diagnostics.get("remote_status") != "ok"
            or (_positive(diagnostics.get("local_ports_count")) or 0) < 2
            or _positive(diagnostics.get("remote_rows_count")) != len(neighbors)
            or _positive(values.get("lldp_neighbor_count")) != len(neighbors)):
        return False
    return all(isinstance(row, dict)
               and _positive(row.get("local_port_number")) is not None
               and isinstance(row.get("local_port_id"), str)
               and bool(row["local_port_id"].strip())
               for row in neighbors)


def classify_snmp_system(
    values: Mapping[str, Any], *, known_device_types=(),
) -> dict[str, str]:
    """Preserve explicit switch evidence; infer a role only as a fallback.

    Complete LLDP plus verified dynamic FDB observations on distinct active
    bridge ports corroborate an otherwise unknown device's switching role.
    This is not proof of an exclusively physical switch. Known conflicting
    roles always block the fallback; identity metadata remains independent.
    """
    description = values.get("sys_descr")

    # Preserve the existing explicit-description path without new conditions.
    if (isinstance(description, str) and _SWITCH.search(description)
            and not _OTHER_ROLE.search(description)):
        if len(_confirmed_bridge_ports(values)) < 2:
            return {}
        confidence = "high"
    else:
        if (not isinstance(description, str) or not description.strip()
                or any(_OTHER_ROLE.search(value)
                       for value in (description, values.get("device_model"))
                       if isinstance(value, str))
                or any(role not in (None, "", "unknown", "switch")
                       for role in (*known_device_types, values.get("device_type"),
                                    values.get("detected_device_type")))
                or values.get("mesh_role") in {"master", "slave"}
                or values.get("printer_mib_status") == "ok"
                or not _confirmed_lldp(values)
                or len(_confirmed_bridge_ports(values, distinct_macs=True)) < 2):
            return {}
        confidence = "detected"

    return {
        "detected_device_type": "switch",
        "detected_device_type_source": SWITCH_SOURCE,
        "device_type_confidence": confidence,
    }
