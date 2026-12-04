"""Scoped registry migration for compact per-host status attributes."""
from __future__ import annotations

import re
from collections.abc import Mapping


def host_registry_plan(entries, entry_id, domain, suffixes, *, computed_alias=None):
    """Retire only exact standard host sensors; keep customized entries."""
    retained = set()
    obsolete = []
    for entity in entries:
        if (entity.config_entry_id != entry_id or entity.platform != domain
                or entity.domain != "sensor"):
            continue
        match = re.fullmatch(r"host_([0-9a-f]{12})_([a-z_]+)", entity.unique_id or "")
        if match is None:
            continue
        compact, kind = match.groups()
        if kind not in suffixes:
            continue
        suffix = suffixes[kind]
        expected = f"sensor.{domain}_{compact}_{suffix}"
        aliases = getattr(entity, "aliases", None) or ()
        options = getattr(entity, "options", None) or {}
        # Ignore only known HA defaults for non-exposed entities.
        default_options = isinstance(options, Mapping) and all(
            key in {"conversation", "cloud.alexa", "cloud.google_assistant"}
            and isinstance(value, Mapping) and set(value) == {"should_expose"}
            and value["should_expose"] is False
            for key, value in options.items()
        )
        customized = (
            entity.entity_id != expected
            or any(getattr(entity, key, None) for key in
                   ("name", "icon", "area_id", "labels", "categories", "hidden_by", "device_class"))
            or (aliases and not (len(aliases) == 1 and next(iter(aliases)) is computed_alias))
            or not default_options
            or getattr(entity, "disabled_by", None) not in (None, "integration")
        )
        if customized:
            retained.add(entity.unique_id)
        else:
            obsolete.append(entity.entity_id)
    return retained, obsolete



def discovery_registry_plan(entries, entry_id, domain, *, computed_alias=None):
    """Retire the default discovery result and timestamp sensors."""
    return host_registry_plan(entries, entry_id, domain, {
        "manual_discovery_result": "discovery_result",
        "discovery_timestamp": "discovery_timestamp",
    }, computed_alias=computed_alias)


def connection_registry_plan(entries, entry_id, domain, *, computed_alias=None):
    """Retire the default connection role and evidence sensors."""
    return host_registry_plan(entries, entry_id, domain, {
        "connection_role": "connection_role",
        "connection_evidence": "connection_evidence",
    }, computed_alias=computed_alias)
