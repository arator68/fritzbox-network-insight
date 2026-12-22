"""Presentation-only map symbols selected from existing identity evidence.

Network roles, device classification and connectivity must not depend on these
symbols. No additional device discovery or hostname heuristics are used.
A narrow Raspberry Pi vendor fallback uses the existing IEEE lookup.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

INFRASTRUCTURE = frozenset({"router", "switch", "repeater", "access_point"})
_TYPE_ICONS = {
    "nas": "nas",
    "printer": "printer",
    "camera": "camera",
    "computer": "computer",
    "phone": "phone",
    "tablet": "tablet",
    "smart_home": "smart_home",
    # Future explicit device categories can use the same presentation contract.
    **{kind: kind for kind in (
        "laptop", "server", "scanner", "camera_hub", "smart_plug", "power_strip",
        "energy_meter", "smart_home_hub", "robot_vacuum", "television",
        "media_player", "speaker", "light", "washing_machine", "dryer",
        "air_purifier", "humidifier", "air_fryer",
    )},
}
# Single-purpose integrations, at the granularity of a map symbol. The
# registry resolver already requires independent, matching MAC/identity data.
_ROLE_DOMAINS = {
    "synology_dsm": "nas",
    "dreame_vacuum": "robot_vacuum",
    "samsungtv": "television",
    "sonos": "speaker",
    "androidtv_remote": "media_player",
    "androidtv": "media_player",
}

# Multi-purpose integrations must provide a matching product model, not just
# a manufacturer or an integration name. Keep the rules deliberately narrow.
_MODEL_RULES = {
    "shelly": (
        # Supported Power Strip 4 Gen4 model names and exact RPC model IDs.
        (r"(?:shelly )?power strip 4(?: us)? gen4", "power_strip"),
        (r"s4pl-(?:00416eu|10416eu|00415us)", "power_strip"),
        (r"(?:shelly )?(?:plus )?plug(?: s| us| uk)?(?: gen[34])?", "smart_plug"),
        (r"(?:shelly )?(?:pro )?(?:3em|em)(?:[- ]50| gen[34])?", "energy_meter"),
    ),
    "meross_lan": (
        (r"(?:meross )?mss(?:110|210|310|315|425f|425e)", "smart_plug"),
        (r"mss305-un", "smart_plug"),
        (r"msh300hk-un", "smart_home_hub"),
    ),
    "tapo_control": (
        (r"(?:tp-link )?(?:tapo )?p(?:100|105|110|110m|115|115m|125|300)", "smart_plug"),
        (r"(?:tp-link )?(?:tapo )?c(?:100|110|120|200|210|220|225|310|320ws|325wb|500|510w|520ws)", "camera"),
    ),
    "hue": (
        (r"(?:philips )?(?:hue bridge(?: pro)?|bsb00[12])", "smart_home_hub"),
    ),
    "brother": (
        (r"(?:brother )?(?:hl|dcp|mfc)-[a-z]*[0-9][a-z0-9-]*", "printer"),
        (r"(?:brother )?(?:ads|ds)-[0-9][a-z0-9-]*", "scanner"),
    ),
    "reolink": (
        (r"(?:reolink )?(?:rlc-[0-9]+[a-z0-9-]*|e1(?: pro| zoom| outdoor)?|argus(?: [a-z0-9-]+)*|trackmix(?: [a-z0-9-]+)*|video doorbell(?: [a-z0-9-]+)*)", "camera"),
        (r"(?:reolink )?(?:rln[0-9]+-[a-z0-9-]+|home hub(?: pro)?)", "camera_hub"),
    ),
    "xiaomi_miot": (
        (r"xiaomi\.fryer\.maf65", "air_fryer"),
    ),
    "roborock": (
        (r"(?:roborock )?(?:q[0-9]+|s[0-9]+)(?:[ -][a-z0-9+]+|\+)*", "robot_vacuum"),
        (r"(?:roborock )?qrevo(?: [a-z0-9+]+)*", "robot_vacuum"),
    ),
}


def _model_icon(domain: str, model: str) -> str | None:
    normalized = " ".join(model.strip().casefold().split()).removesuffix(" series")
    if not normalized or normalized in {"unknown", "unbekannt", "unavailable", "n/a", "none"}:
        return None
    if domain in _ROLE_DOMAINS:
        return _ROLE_DOMAINS[domain]
    for pattern, icon in _MODEL_RULES.get(domain, ()):
        if re.fullmatch(pattern, normalized):
            return icon
    return None


def _registry_icons(host: Mapping[str, Any]) -> set[str] | None:
    """Only use model fields with accepted field-level registry provenance.

    Raw registry candidates, tracker data, device names, vendor prefixes and
    ambiguous/untrusted observations must never determine a registry symbol.
    Return None on a conflict, distinct from a lack of recognised evidence.
    """
    sources = host.get("registry_identity_sources")
    if not isinstance(sources, Mapping):
        return set()
    icons = set()
    for field in ("device_model", "device_model_id"):
        model, source = host.get(field), sources.get(field)
        if not isinstance(model, str) or not isinstance(source, Mapping):
            continue
        if source.get("source") != "ha_registry":
            continue
        domains = source.get("integrations")
        if not isinstance(domains, (list, tuple)) or not domains:
            continue
        if any(not isinstance(domain, str) for domain in domains):
            continue
        resolved = {_model_icon(domain, model) for domain in domains}
        # All sources for this field must agree. Keep a conflict visible to
        # the caller (including disagreement with a recognised other field).
        if len(resolved) > 1:
            return None
        icons.update(resolved - {None})
    return icons


# These are semantic entity roles resolved by the backend registry reader;
# never inspect raw HA candidates, entity IDs, states or names here.
_ENTITY_ROLE_ICONS = frozenset({
    "camera", "robot_vacuum", "humidifier", "television", "speaker",
    "media_player", "smart_plug", "light",
})


def _entity_role_icons(host: Mapping[str, Any]) -> set[str] | None:
    evidence = host.get("registry_entity_roles")
    if not isinstance(evidence, Mapping) or evidence.get("source") != "ha_registry_entities":
        return set()
    roles = evidence.get("roles")
    if not isinstance(roles, Mapping):
        return None
    if any(role not in _ENTITY_ROLE_ICONS or not isinstance(domains, list)
           or not domains or any(not isinstance(domain, str) or not domain for domain in domains)
           for role, domains in roles.items()):
        return None
    return set(roles)


# Exact registered owner names present in the bundled IEEE database. Use the
# lookup result, not a local list of MAC prefixes or inferred model names.
_RASPBERRY_PI_VENDORS = frozenset({
    "raspberry pi foundation",
    "raspberry pi trading ltd",
    "raspberry pi (trading) ltd",
})


def _raspberry_pi_vendor_icon(host: Mapping[str, Any]) -> bool:
    """Use a matched IEEE owner as a presentation-only last resort."""
    vendor = host.get("mac_vendor")
    if (host.get("mac_vendor_source") != "ieee_prefix"
            or host.get("mac_vendor_status") != "matched"
            or not isinstance(vendor, str)
            or " ".join(vendor.casefold().split()) not in _RASPBERRY_PI_VENDORS):
        return False
    manufacturer = host.get("device_manufacturer")
    if isinstance(manufacturer, str):
        manufacturer = " ".join(manufacturer.casefold().split())
        if manufacturer not in {"", "unknown", "unbekannt", "unavailable", "none", "n/a", "not available",
                                "raspberry pi", "raspberry pi ltd"} | _RASPBERRY_PI_VENDORS:
            # Independently supplied manufacturer information has precedence.
            return False
    return True


def select_map_icon(kind: str, device_type: Any, host: Mapping[str, Any]) -> tuple[str, str]:
    """Return icon and provenance for presentation only."""
    if kind in INFRASTRUCTURE:
        return kind, "device_type"
    declared = str(device_type or "").strip().casefold()
    if declared in _TYPE_ICONS and declared != "smart_home":
        return _TYPE_ICONS[declared], "device_type"
    # Preserve an explicitly assigned other type, even if a model is present.
    if declared in {"", "smart_home"}:
        registry = _registry_icons(host)
        if registry and len(registry) == 1:
            return next(iter(registry)), "ha_registry"
        if registry is not None and not registry:
            roles = _entity_role_icons(host)
            if roles is not None and len(roles) == 1:
                return next(iter(roles)), "ha_registry_entities"
            # Conflicting entity roles are not evidence for a different icon.
            if roles is None or roles:
                return ("smart_home", "device_type") if declared == "smart_home" else ("unknown", "unknown")
        if (declared == "" and registry is not None and not registry
                and _raspberry_pi_vendor_icon(host)):
            return "raspberry_pi", "ieee_prefix"
    if declared == "smart_home":
        return "smart_home", "device_type"
    return "unknown", "unknown"
