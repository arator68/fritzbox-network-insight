"""Functional device categories for the Network Center projection only.

No sensor, coordinator host, persistent attribute, or network discovery changes.
"""
from collections import defaultdict

from .discovery.ha_registry import (
    DOMAIN, DEVICE_IDENTITY_DOMAINS, device_entry_ids, normalize_mac,
    registry_devices,
)


def classify_functions(functions):
    """Choose a supported primary function or return None for ambiguity."""
    functions = set(functions)
    domains = {domain for domain, _ in functions}
    strong = set()
    if "vacuum" in domains:
        strong.add("vacuum")
    elif "camera" in domains:
        strong.add("camera")
    if ("switch", "outlet") in functions:
        strong.add("outlet")
    if ("media_player", "tv") in functions:
        strong.add("tv")
    if len(strong) > 1:
        return None
    if strong:
        return next(iter(strong))
    # Auxiliary LEDs, speakers, sirens and relay channels do not identify
    # the main function of a hub or another multifunctional appliance.
    if ("media_player", "speaker") in functions and not (
        domains & {"switch", "light", "siren", "fan", "climate", "cover", "lock"}
    ):
        return "speaker"
    if "light" in domains and not (
        domains & {"switch", "media_player", "siren", "fan", "climate", "cover", "lock"}
    ):
        return "light"
    return None


def build_device_categories(devices, entities, entry_domains, host_macs):
    """Index direct external MAC matches and entity functions once per snapshot."""
    wanted = {mac for raw in host_macs if (mac := normalize_mac(raw))}
    candidates = defaultdict(list)
    owners = {}
    for device in devices:
        entries = device_entry_ids(device)
        if len(entries) != 1 or getattr(device, "via_device_id", None):
            continue
        owner = next(iter(entries))
        domain = entry_domains.get(owner)
        if domain not in DEVICE_IDENTITY_DOMAINS or any(
            key == DOMAIN for key, _ in getattr(device, "identifiers", ())
        ):
            continue
        macs = {mac for kind, raw in device.connections
                if kind == "mac" and (mac := normalize_mac(raw))}
        # Multiple MACs are not necessarily aliases for the same endpoint.
        if len(macs) != 1:
            continue
        mac = next(iter(macs))
        if mac in wanted:
            candidates[mac].append(device.id)
            owners[device.id] = (owner, domain)
    functions = defaultdict(set)
    for entity in entities:
        device_id = getattr(entity, "device_id", None)
        if device_id not in owners or getattr(entity, "disabled_by", None) is not None:
            continue
        owner, platform = owners[device_id]
        if (getattr(entity, "config_entry_id", None) != owner
                or getattr(entity, "platform", None) != platform):
            continue
        domain = entity.entity_id.partition(".")[0]
        device_class = getattr(entity, "original_device_class", None)
        # Registry evidence only; never read states or infer from entity names.
        functions[device_id].add((domain, device_class))
    result = {}
    for mac, ids in candidates.items():
        categories = {classify_functions(functions[id_]) for id_ in ids}
        # Do not silently choose between independent conflicting records.
        if len(categories) == 1 and None not in categories:
            result[":".join(mac[i:i+2] for i in range(0, 12, 2)).upper()] = categories.pop()
    return result


def read_device_categories(hass, entity_registry, host_macs):
    """Read in-memory registries only, with the existing ownership helper."""
    from homeassistant.helpers import device_registry as dr

    domains = {entry.entry_id: entry.domain for entry in hass.config_entries.async_entries()}
    return build_device_categories(
        registry_devices(dr.async_get(hass)), entity_registry.entities.values(),
        domains, host_macs,
    )
