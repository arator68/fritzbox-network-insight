"""Read registry metadata without treating shared records as independent evidence."""
import re

DOMAIN = "fritzbox_network_insight"
FIELDS = ("manufacturer", "model", "model_id", "sw_version", "hw_version", "serial_number")


def registry_pair(item):
    """Only documented name/value pairs qualify as identity evidence."""
    if (isinstance(item, (tuple, list)) and len(item) == 2
            and all(isinstance(part, str) for part in item)):
        return tuple(item)
    return None


def device_entry_ids(device):
    """Use the current single-owner API; fall back only on older HA."""
    if getattr(device, "is_composite_device", False) is True:
        return set()
    owner = getattr(device, "config_entry_id", None)
    if owner is not None:
        return {owner}
    return set(getattr(device, "config_entries", ()) or ())


def own_device(registry, entry_id, *, identifier=None, connection=None):
    """Scope modern lookups to this entry, retaining legacy compatibility."""
    if identifier is not None:
        lookup = getattr(registry, "async_get_device_by_identifier", None)
        if callable(lookup):
            return lookup(identifier, entry_id)
        return registry.async_get_device(identifiers={identifier})
    if connection is not None:
        lookup = getattr(registry, "async_get_device_by_connection", None)
        if callable(lookup):
            return lookup(connection, entry_id)
        return registry.async_get_device(connections={connection})
    return None


def normalize_mac(value):
    value = re.sub(r"[:-]", "", str(value)).lower()
    return value if re.fullmatch(r"[0-9a-f]{12}", value) else None


def _proxy_marker(device, domains):
    """Keep Xiaomi gateway children visible diagnostically, but not trusted."""
    if "xiaomi_miot" in domains and getattr(device, "via_device_id", None):
        return {"proxied": True}
    return {}


# Only functional entities with a clear semantic meaning can provide a role.
# Sensor/number/button/binary_sensor domains are deliberately not device types.
# The same device can expose auxiliary lights or outlets, so those are weaker
# than a camera, vacuum, humidifier or explicitly typed media player.
_PRIMARY_ENTITY_ROLES = {
    "camera": "camera",
    "vacuum": "robot_vacuum",
    "humidifier": "humidifier",
}
_MEDIA_ENTITY_ROLES = {
    "tv": "television", "speaker": "speaker", "receiver": "media_player",
}


def _entity_roles(device, domains, entry_domains, entities_for_device):
    """Read functional roles only from the actual device's own entity entries."""
    device_id = getattr(device, "id", None)
    owners = device_entry_ids(device)
    if (entities_for_device is None or not device_id or len(owners) != 1
            or len(domains) != 1 or domains[0] not in DEVICE_IDENTITY_DOMAINS):
        return []
    owner = next(iter(owners))
    if entry_domains.get(owner) != domains[0]:
        return []
    strong, weak = set(), set()
    outlets = 0
    for entity in entities_for_device(device_id):
        if (getattr(entity, "device_id", None) != device_id
                or getattr(entity, "config_entry_id", None) != owner
                or getattr(entity, "platform", None) != domains[0]
                or getattr(entity, "disabled_by", None) is not None
                or getattr(entity, "entity_category", None) is not None):
            continue
        domain = getattr(entity, "domain", None)
        original_class = getattr(entity, "original_device_class", None)
        if domain in _PRIMARY_ENTITY_ROLES:
            strong.add(_PRIMARY_ENTITY_ROLES[domain])
        elif domain == "media_player" and original_class in _MEDIA_ENTITY_ROLES:
            strong.add(_MEDIA_ENTITY_ROLES[original_class])
        elif domain == "switch" and original_class == "outlet":
            outlets += 1
        elif domain == "light" and domains[0] in {"hue", "wled"}:
            # Lights on other devices (camera floodlights, status LEDs, etc.)
            # are not sufficient evidence for a light device.
            weak.add("light")
    if outlets == 1:
        weak.add("smart_plug")
    elif outlets > 1:
        # Multiple outlets alone cannot distinguish a power strip from a
        # multi-channel relay. Do not select any weaker role in that case.
        weak.clear()
    return sorted(strong or weak)


def _entity_observation(device, domains, own, entry_domains, entities_for_device):
    """Collect presentation evidence without touching or polling HA entities."""
    if own or _proxy_marker(device, domains):
        return {}
    roles = _entity_roles(device, domains, entry_domains, entities_for_device)
    return {"entity_roles": roles} if roles else {}


def registry_observations(devices, entry_domains, entities_for_device=None):
    matches = {}
    for device in devices:
        domains = {entry_domains.get(entry) for entry in device_entry_ids(device)}
        external = sorted(d for d in domains if d and d != DOMAIN)
        # A nonstandard own identifier must not turn a shared record into
        # independent evidence. Do not interpret additional identifier fields.
        own = DOMAIN in domains or any(
            isinstance(identifier, (tuple, list)) and identifier
            and identifier[0] == DOMAIN
            for identifier in (getattr(device, "identifiers", ()) or ()))
        for connection in (getattr(device, "connections", ()) or ()):
            pair = registry_pair(connection)
            if pair is None:
                continue
            kind, value = pair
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
                 **_proxy_marker(device, domains),
                 **_entity_observation(device, domains, own, entry_domains, entities_for_device),
                 "metadata": {field: value for field in FIELDS
                              if isinstance(value := getattr(device, field, None), str) and value.strip()}}
                for device, domains, own in candidates
            ]}
            continue
        device, domains, own = external[0]
        result[mac] = {
            "status": "shared_registry" if own else "external_registry",
            "integrations": domains,
            **_proxy_marker(device, domains),
            **_entity_observation(device, domains, own, entry_domains, entities_for_device),
            "metadata": {field: value for field in FIELDS
                         if isinstance(value := getattr(device, field, None), str) and value.strip()},
        }
    return result


def registry_devices(registry):
    """Iterate modern DeviceEntry values; resolve legacy dictionary keys safely."""
    for device in registry.devices:
        # Older HA registries iterate device IDs rather than DeviceEntry objects.
        if isinstance(device, str):
            device = registry.async_get(device)
        if device is not None:
            yield device


def read_registry(hass):
    from homeassistant.helpers import device_registry as dr, entity_registry as er
    domains = {entry.entry_id: entry.domain for entry in hass.config_entries.async_entries()}
    entities = er.async_get(hass)
    return registry_observations(
        registry_devices(dr.async_get(hass)), domains,
        lambda device_id: er.async_entries_for_device(entities, device_id),
    )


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
        if (candidate.get("own_registry") or candidate.get("proxied")
                or len(domains) != 1 or DOMAIN in domains):
            continue
        metadata = _source_metadata(domains[0], candidate.get("metadata", {}))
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


# Explicit source policy, not a list of device models or MAC addresses.
# Add another domain only after verifying its registry metadata provenance.
DEVICE_IDENTITY_DOMAINS = frozenset({
    "shelly", "meross_lan", "reolink", "tapo_control", "tplink",
    "synology_dsm", "hue", "brother", "sonos", "esphome", "wled",
    "androidtv_remote", "samsungtv", "dreame_vacuum", "roborock", "xiaomi_miot",
    "xiaomi_miio", "ecovacs", "androidtv", "tasmota",
})
IDENTITY_FIELDS = {
    "manufacturer": "device_manufacturer",
    "model": "device_model",
    "model_id": "device_model_id",
    "hw_version": "device_hardware_version",
    "sw_version": "device_software_version",
    "serial_number": "device_serial_number",
}


def _usable_value(value):
    return (isinstance(value, str) and 0 < len(value.strip()) <= 256
            and value.strip().casefold() not in {"unknown", "none", "n/a", "not available", "unbekannt"})


# Xiaomi Miot's sw_version is formatted as firmware[@hardware][ updater].
# Only accept the upstream format when its components are unambiguous.
_XIAOMI_VERSION = re.compile(
    r"(?P<software>[0-9][0-9A-Za-z._+-]*)"
    r"(?:@(?P<hardware>[0-9A-Za-z][0-9A-Za-z._+-]*))?"
    r"(?: (?:🛜|☁️|\(local\)|\(cloud\)))?"
)


def _source_metadata(domain, metadata):
    """Return safe source fields without altering the raw registry observation."""
    if domain == "dreame_vacuum":
        # Upstream returns "Linux" when hw_ver is absent; not hardware metadata.
        if _normalized_identity(metadata.get("hw_version")) == "linux":
            return {key: value for key, value in metadata.items() if key != "hw_version"}
        return metadata
    if domain != "xiaomi_miot":
        return metadata
    result = dict(metadata)
    version = result.pop("sw_version", None)
    if not _usable_value(version):
        return result
    match = _XIAOMI_VERSION.fullmatch(version.strip())
    if not match:
        return result
    result["sw_version"] = match["software"]
    hardware = match["hardware"]
    if _usable_value(hardware):
        existing = result.get("hw_version")
        if not _usable_value(existing):
            result["hw_version"] = hardware
        elif existing.strip() != hardware:
            result.pop("hw_version", None)
    return result


def resolve_registry_identity(observation, authoritative):
    """Supplement identity from independent, explicitly trusted device integrations.

    A MAC match selects candidates, never hostnames or IP addresses. Generic
    trackers, own/shared records, and conflicting trusted records cannot supply
    identity. Existing protocol metadata takes precedence.
    """
    if not isinstance(observation, dict):
        return {}, {}
    if observation.get("status") == "external_registry":
        candidates = [observation]
    elif observation.get("status") == "ambiguous":
        candidates = observation.get("candidates", [])
    else:
        return {}, {}
    trusted = []
    entity_roles = {}
    for candidate in candidates:
        domains = candidate.get("integrations", [])
        if (candidate.get("own_registry") or candidate.get("proxied")
                or len(domains) != 1 or domains[0] not in DEVICE_IDENTITY_DOMAINS):
            continue
        metadata = _source_metadata(domains[0], candidate.get("metadata", {}))
        if not _usable_value(metadata.get("manufacturer")) or not any(
            _usable_value(metadata.get(key)) for key in ("model", "model_id")
        ):
            continue
        trusted.append((domains[0], metadata))
        roles = candidate.get("entity_roles", [])
        if isinstance(roles, list):
            for role in roles:
                if isinstance(role, str):
                    entity_roles.setdefault(role, set()).add(domains[0])
    if not trusted:
        return {}, {}
    # A conflicting core identity invalidates the entire candidate set.
    for key, normalize in (("manufacturer", _normalized_identity), ("model", _normalized_model),
                           ("model_id", _normalized_identity), ("serial_number", _normalized_identity)):
        values = {normalize(meta[key]) for _, meta in trusted if _usable_value(meta.get(key))}
        existing = authoritative.get(IDENTITY_FIELDS[key])
        if _usable_value(existing):
            values.add(normalize(existing))
        if len(values) > 1:
            return {}, {}
    # A model-ID-only source is valid on its own. If another source has only
    # a model name, require a matching normalized token before combining
    # them. Never assume that arbitrary names and IDs denote the same model.
    # A source reporting both fields can corroborate either independently.
    identities = [meta for _, meta in trusted]
    identities.append({
        "model": authoritative.get("device_model"),
        "model_id": authoritative.get("device_model_id"),
    })
    model_only = {
        _normalized_model(meta["model"]) for meta in identities
        if _usable_value(meta.get("model")) and not _usable_value(meta.get("model_id"))
    }
    id_only = {
        _normalized_model(meta["model_id"]) for meta in identities
        if _usable_value(meta.get("model_id")) and not _usable_value(meta.get("model"))
    }
    bridged = any(_usable_value(meta.get("model")) and _usable_value(meta.get("model_id"))
                  for meta in identities)
    if model_only and id_only and not bridged and model_only != id_only:
        return {}, {}
    values, sources = {}, {}
    for key, field in IDENTITY_FIELDS.items():
        if authoritative.get(field) or (key == "sw_version" and authoritative.get("device_firmware_version")):
            continue
        observations = {}
        for domain, metadata in trusted:
            if _usable_value(metadata.get(key)):
                observations.setdefault(metadata[key].strip(), set()).add(domain)
        if len(observations) == 1:
            value, domains = next(iter(observations.items()))
            values[field] = value
            sources[field] = {"source": "ha_registry", "integrations": sorted(domains)}
    if entity_roles:
        # Presentation evidence follows the same conflict checks as identity.
        # It is transient data, not a persisted or declared device type.
        values["registry_entity_roles"] = {
            "source": "ha_registry_entities",
            "roles": {role: sorted(domains) for role, domains in sorted(entity_roles.items())},
        }
    return values, sources


def registry_projection_changes(device, markers, values, authoritative, mac_vendor=None):
    """Project only our own fields; retract only values we previously wrote.

    Markers are stored separately from protocol identity and survive restart.
    The caller must verify exclusive ownership of the target registry record.
    """
    changes = {}
    next_markers = dict(markers)
    for registry_key, field in IDENTITY_FIELDS.items():
        marker = "registry_identity_projected_" + registry_key
        previous = markers.get(marker)
        current = getattr(device, registry_key, None)
        desired = values.get(field)
        baseline = authoritative.get(field)
        if registry_key == "sw_version":
            baseline = baseline or authoritative.get("device_firmware_version")
        if registry_key == "manufacturer":
            baseline = baseline or mac_vendor
        if desired:
            if current != desired:
                changes[registry_key] = desired
            next_markers[marker] = desired
        elif previous is not None:
            if current == previous and current != baseline:
                changes[registry_key] = baseline
            next_markers.pop(marker, None)
    return changes, next_markers
