"""Read registry metadata without treating shared records as independent evidence."""
import re

DOMAIN = "fritzbox_network_insight"
FIELDS = ("manufacturer", "model", "model_id", "sw_version", "hw_version", "serial_number")


def normalize_mac(value):
    value = re.sub(r"[:-]", "", str(value)).lower()
    return value if re.fullmatch(r"[0-9a-f]{12}", value) else None


def registry_observations(devices, entry_domains):
    matches = {}
    for device in devices:
        domains = {entry_domains.get(entry) for entry in device.config_entries}
        external = sorted(d for d in domains if d and d != DOMAIN)
        own = DOMAIN in domains or any(domain == DOMAIN for domain, _ in device.identifiers)
        for kind, value in device.connections:
            mac = normalize_mac(value) if kind == "mac" else None
            if mac:
                matches.setdefault(mac, []).append((device, external, own))
    result = {}
    for mac, candidates in matches.items():
        external = [item for item in candidates if item[1]]
        if not external:
            continue
        if len(candidates) != 1:
            result[mac] = {"status": "ambiguous", "candidates": [
                {"integrations": domains, "own_registry": own,
                 "metadata": {field: value for field in FIELDS
                              if isinstance(value := getattr(device, field, None), str) and value.strip()}}
                for device, domains, own in candidates
            ]}
            continue
        device, domains, own = external[0]
        result[mac] = {
            "status": "shared_registry" if own else "external_registry",
            "integrations": domains,
            "metadata": {field: value for field in FIELDS
                         if isinstance(value := getattr(device, field, None), str) and value.strip()},
        }
    return result


def read_registry(hass):
    from homeassistant.helpers import device_registry as dr
    domains = {entry.entry_id: entry.domain for entry in hass.config_entries.async_entries()}
    return registry_observations(dr.async_get(hass).devices.values(), domains)
