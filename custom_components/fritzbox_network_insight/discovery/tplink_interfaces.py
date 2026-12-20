"""Select eligible Home Assistant network adapters for Easy Smart discovery."""
from __future__ import annotations

from ipaddress import IPv4Address
from typing import Any
from pathlib import Path
import logging

_LOGGER = logging.getLogger(__name__)


def read_interface_mac(name: str) -> str | None:
    """Read the actual Linux interface address without guessing."""
    if not name or name in ('.', '..') or '/' in name:
        return None
    try:
        return (Path('/sys/class/net') / name / 'address').read_text().strip()
    except OSError:
        return None


def select_interfaces(adapters: list[dict[str, Any]], mac_lookup=read_interface_mac) -> list[tuple[str, bytes]]:
    """Return unique enabled IPv4 addresses with valid unicast MACs."""
    result = {}
    for adapter in adapters:
        if not adapter.get("enabled"):
            continue
        try:
            mac = bytes.fromhex(str(mac_lookup(adapter.get("name") or "") or "").replace(":", "").replace("-", ""))
        except ValueError:
            continue
        if len(mac) != 6 or not any(mac) or mac[0] & 1:
            continue
        for entry in adapter.get("ipv4") or []:
            try:
                ip = IPv4Address(entry.get("address"))
            except (ValueError, TypeError, AttributeError):
                continue
            if ip.is_loopback or ip.is_unspecified or ip.is_multicast or ip.is_link_local or int(ip) == 0xffffffff:
                continue
            result.setdefault(str(ip), mac)
    return list(result.items())


async def async_discover(hass):
    """Run bounded discovery on enabled adapters, outside the event loop."""
    from homeassistant.components import network
    from .tplink_discovery import discover_switches

    adapters = await network.async_get_adapters(hass)
    found = {}
    interfaces = await hass.async_add_executor_job(select_interfaces, adapters)
    _LOGGER.debug("Easy Smart adapters: %s; selected: %s", [(a.get('name'), a.get('enabled'), a.get('ipv4')) for a in adapters], [(ip, mac.hex(':')) for ip, mac in interfaces])
    for ip, mac in interfaces:
        try:
            identities = await hass.async_add_executor_job(discover_switches, ip, mac)
        except OSError:
            _LOGGER.debug("Easy Smart socket failure on %s", ip, exc_info=True)
            raise
        for identity in identities:
            found[identity.mac] = identity
    return list(found.values())


EASY_SMART_SOURCE = "tplink_easy_smart_discovery"
EASY_SMART_FIELDS = (
    "detected_device_type", "detected_device_type_source",
    "device_manufacturer", "device_model",
    "device_hardware_version", "device_firmware_version",
)


def enrich_host(host, identity, existing_identification=None):
    """Project a verified Easy Smart reply and return its persistable identity.

    A previous Easy Smart identity can be refreshed; registry projection
    markers alone are not stronger protocol evidence. A failed discovery
    does not erase the last verified record.
    """
    previous = existing_identification or {}
    same_source = (previous.get("detected_device_type_source") == EASY_SMART_SOURCE
                   and previous.get("detected_device_type") == "switch")
    stronger = (not same_source and any(
        not key.startswith("registry_") for key in previous
    ))
    declared = host.get("detected_device_type")
    if (identity is None or stronger
            or (declared and (declared != "switch"
                             or host.get("detected_device_type_source") != EASY_SMART_SOURCE))
            or str(host.get("mesh_role") or "").strip().lower() in {"master", "slave"}
            or str(host.get("mac", "")).upper() != identity.mac.upper()):
        if identity is not None:
            _LOGGER.debug("Easy Smart enrichment skipped for %s: mesh_role=%r detected_type=%r stronger_identity=%s",
                          host.get("mac"), host.get("mesh_role"), declared, bool(stronger))
        return None
    _LOGGER.debug("Easy Smart enrichment applied for %s", host.get("mac"))
    observed = {
        "detected_device_type": "switch",
        "detected_device_type_source": EASY_SMART_SOURCE,
        "device_manufacturer": "TP-Link",
        "device_model": identity.model,
    }
    for key, value in (("device_hardware_version", identity.hardware),
                       ("device_firmware_version", identity.firmware)):
        if value:
            observed[key] = value
    # A partial SNMP identity can supply stronger values independently of
    # switch classification. Refresh only Easy Smart-owned fields.
    protected = set(previous.get("tplink_snmp_fields", "").split(","))
    observed = {key: value for key, value in observed.items() if key not in protected}
    # Preserve optional versions when a valid reply does not contain them.
    merged = {**previous, **observed}
    host.update({key: merged[key] for key in EASY_SMART_FIELDS if key in merged})
    return merged
