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


def _normalized_identity(value):
    """Compare registry identity strings without guessing missing properties."""
    return " ".join(str(value or "").strip().casefold().split())


def _normalized_model(value):
    return _normalized_identity(value).removesuffix(" series")


def resolve_registry_software(observation, identification):
    """Accept software only from independent, corroborated registry records.

    A MAC match alone cannot distinguish a tracker from the actual device.
    Require matching manufacturer, model and serial from protocol identity.
    Multiple integrations sharing one record cannot establish provenance.
    """
    if not isinstance(observation, dict):
        return {}
    manufacturer = _normalized_identity(identification.get("device_manufacturer"))
    model = _normalized_model(identification.get("device_model"))
    serial = _normalized_identity(identification.get("device_serial_number"))
    if not manufacturer or not model or serial in {"", "unknown", "none", "n/a", "not available"}:
        return {}
    status = observation.get("status")
    if status == "external_registry":
        candidates = [observation]
    elif status == "ambiguous":
        candidates = observation.get("candidates", [])
    else:
        return {}
    versions = {}
    for candidate in candidates:
        domains = candidate.get("integrations", [])
        if candidate.get("own_registry") or len(domains) != 1 or DOMAIN in domains:
            continue
        metadata = candidate.get("metadata", {})
        if (_normalized_identity(metadata.get("manufacturer")) != manufacturer
                or model not in {_normalized_model(metadata.get("model")),
                                 _normalized_model(metadata.get("model_id"))}
                or _normalized_identity(metadata.get("serial_number")) != serial):
            continue
        version = metadata.get("sw_version")
        if not isinstance(version, str) or version.strip().casefold() in {"", "unknown", "none", "n/a", "not available"}:
            continue
        versions.setdefault(version.strip(), set()).update(domains)
    if len(versions) != 1:
        return {}
    version, domains = next(iter(versions.items()))
    return {"registry_software_version": version,
            "registry_software_integrations": sorted(domains)}
