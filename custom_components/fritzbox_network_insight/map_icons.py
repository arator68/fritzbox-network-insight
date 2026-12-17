"""Presentation-only map symbols selected from existing identity evidence.

Network roles, device classification and connectivity must not depend on these
symbols. No additional device discovery or hostname/OUI heuristics are used.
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
    ambiguous/untrusted observations must never determine a symbol.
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


def select_map_icon(kind: str, device_type: Any, host: Mapping[str, Any], *,
                    vesync_identity: Mapping[str, Any] | None = None) -> tuple[str, str]:
    """Return icon and provenance for presentation only."""
    if kind in INFRASTRUCTURE:
        return kind, "device_type"
    declared = str(device_type or "").strip().casefold()
    if declared in _TYPE_ICONS and declared != "smart_home":
        return _TYPE_ICONS[declared], "device_type"
    # Preserve an explicitly assigned other type, even if a model is present.
    if declared in {"", "smart_home"}:
        registry = _registry_icons(host)
        if registry is not None and len(registry) == 1:
            return next(iter(registry)), "ha_registry"
        # VeSync is an optional presentation fallback only. Existing explicit
        # types and trusted registry identity retain precedence; conflicts
        # or a different published model must not introduce a guessed icon.
        if registry == set() and isinstance(vesync_identity, Mapping):
            icon, model = vesync_identity.get("icon"), vesync_identity.get("model")
            existing = host.get("device_model")
            if (isinstance(icon, str) and icon in {"air_purifier", "humidifier", "air_fryer"}
                    and isinstance(model, str) and model.strip()
                    and (not existing or (isinstance(existing, str)
                         and " ".join(existing.casefold().split()) ==
                         " ".join(model.casefold().split())))):
                return icon, "vesync_runtime"
    if declared == "smart_home":
        return "smart_home", "device_type"
    return "unknown", "unknown"
