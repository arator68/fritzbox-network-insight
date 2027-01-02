"""Conservative LLDP chassis MAC matching against FRITZ!Box host records.

Prefer exact chassis MACs. A typed LAN port MAC can identify a known
wired repeater whose chassis MAC is not registered. Never infer aliases
from hostnames, vendors, IP addresses or similar MACs.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

_MAC = re.compile(r"^[0-9A-F]{12}$")


# An explicitly reported port-medium suffix is metadata, not part of the
# numeric port path used to compare LLDP and FDB observations.
_COPPER_PORT = re.compile(
    r"((?:[a-z0-9][a-z0-9.-]*ethernet|ethernet|eth|ge|xe|te|tw|gi|fa|port)\s*"
    r"[0-9]+(?:/[0-9]+){0,3})\s*:\s*copper",
    re.IGNORECASE | re.ASCII,
)


def port_name_without_medium(name: str) -> str:
    """Remove only the recognized copper suffix from a complete port label."""
    match = _COPPER_PORT.fullmatch(name.strip())
    return match.group(1) if match else name


def normalize_mac(value: Any) -> str | None:
    """Normalize common human-readable MAC representations."""
    if not isinstance(value, str):
        return None
    compact = value.strip().replace(":", "").replace("-", "").replace(".", "").upper()
    if not _MAC.fullmatch(compact):
        return None
    return ":".join(compact[i:i + 2] for i in range(0, 12, 2))


def lan_port_mac(neighbor: Mapping[str, Any]) -> str | None:
    """Return only an explicitly typed MAC on an AVM-style LAN port."""
    if str(neighbor.get("port_id_subtype")) != "3":
        return None
    if not re.fullmatch(r"LAN:[0-9]+", str(neighbor.get("port_description") or "")):
        return None
    mac = normalize_mac(neighbor.get("port_id"))
    if mac is None or mac == "00:00:00:00:00:00" or int(mac[:2], 16) & 1:
        return None
    return mac


def match_lldp_neighbors(
    neighbors: list[dict[str, Any]],
    hosts: Mapping[str, Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Annotate LLDP observations without manufacturing topology links."""
    by_mac: dict[str, list[tuple[str, Mapping[str, Any]]]] = {}
    for key, host in hosts.items():
        mac = normalize_mac(host.get("mac") or key)
        if mac:
            by_mac.setdefault(mac, []).append((key, host))

    # Conflicting advertisements must not establish a new port identity.
    port_claims: dict[str, set[tuple[str | None, str]]] = {}
    chassis_claims: set[str] = set()
    for neighbor in neighbors:
        chassis = (
            normalize_mac(neighbor.get("chassis_id"))
            if str(neighbor.get("chassis_id_subtype")) == "4" else None
        )
        if chassis:
            chassis_claims.add(chassis)
        if str(neighbor.get("port_id_subtype")) == "3":
            port = normalize_mac(neighbor.get("port_id"))
            if port:
                port_claims.setdefault(port, set()).add(
                    (chassis, str(neighbor.get("local_port_number") or ""))
                )

    results: list[dict[str, Any]] = []
    for neighbor in neighbors:
        item = dict(neighbor)
        # LLDP chassis ID subtype 4 = MAC address. Other types cannot be
        # treated as MACs even if their textual representation looks similar.
        subtype = str(item.get("chassis_id_subtype", ""))
        chassis_mac = normalize_mac(item.get("chassis_id")) if subtype == "4" else None
        item["chassis_mac"] = chassis_mac
        item["match_status"] = "unmatched"
        item["match_method"] = "exact_chassis_mac" if chassis_mac else "none"
        if chassis_mac:
            matches = by_mac.get(chassis_mac, [])
            if not matches:
                port = lan_port_mac(item)
                if (port and port != chassis_mac and port not in chassis_claims
                        and len(port_claims.get(port, ())) == 1
                        and chassis_mac != "00:00:00:00:00:00"
                        and not int(chassis_mac[:2], 16) & 1):
                    port_matches = by_mac.get(port, [])
                    if len(port_matches) == 1:
                        _, host = port_matches[0]
                        if (host.get("device_type") in {"repeater", "access_point"}
                                and str(host.get("interface_type") or "").strip().lower()
                                in {"ethernet", "lan"}):
                            matches = port_matches
                            item["match_method"] = "exact_port_mac"
                    elif len(port_matches) > 1:
                        item["match_status"] = "ambiguous"
            if len(matches) == 1:
                key, host = matches[0]
                item["match_status"] = "matched"
                item["matched_mac"] = normalize_mac(host.get("mac") or key)
                item["matched_name"] = str(host.get("name") or "")
                item["matched_ip_address"] = str(host.get("ip_address") or "")
            elif len(matches) > 1:
                item["match_status"] = "ambiguous"
        results.append(item)
    return results
