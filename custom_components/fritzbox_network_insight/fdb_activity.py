"""Optional FDB activity messages; never influence network observations."""
from __future__ import annotations

import logging
from math import isfinite

from homeassistant.core import Context
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

_TEXT = {
    "de": {
        "name": "FDB-Aktualisierung",
        "periodic": "regelmäßig",
        "event": "ereignisgesteuert",
        "success": "erfolgreich",
        "no_response": "keine SNMP-Antwort",
        "not_accepted": "nicht übernommen",
        "incomplete": "unvollständig",
        "failed": "fehlgeschlagen",
        "discarded": "verworfen",
        "entries": "FDB-Einträge",
        "source": "Quelle",
        "duration": "SNMP-Gesamtdauer",
        "reason": "Grund",
        "unavailable": "FDB nicht verfügbar",
        "empty": "FDB leer",
        "missing_status": "FDB-Status fehlt",
        "snapshot_rejected": "FDB-Daten nicht übernommen",
        "invalid_snapshot": "ungültige FDB-Daten",
        "empty_snapshot_retained": "leere FDB; bisherige Daten beibehalten",
        "target_or_snapshot_changed": "Ziel oder Datenstand geändert",
        "timeout": "Zeitüberschreitung",
        "snmp_indication": "SNMP-Fehleranzeige",
        "snmp_status": "SNMP-Fehlerstatus",
        "worker_exception": "SNMP-Abfragefehler",
        "empty_system_oids": "keine SNMP-Systemdaten",
        "ok": "Abfrage meldet OK",
    },
    "en": {
        "name": "FDB refresh",
        "periodic": "periodic",
        "event": "event-driven",
        "success": "successful",
        "no_response": "no SNMP response",
        "not_accepted": "not accepted",
        "incomplete": "incomplete",
        "failed": "failed",
        "discarded": "discarded",
        "entries": "FDB entries",
        "source": "source",
        "duration": "total SNMP duration",
        "reason": "reason",
        "unavailable": "FDB unavailable",
        "empty": "empty FDB",
        "missing_status": "missing FDB status",
        "snapshot_rejected": "FDB data not accepted",
        "invalid_snapshot": "invalid FDB data",
        "empty_snapshot_retained": "empty FDB; previous data retained",
        "target_or_snapshot_changed": "target or snapshot changed",
        "timeout": "timeout",
        "snmp_indication": "SNMP error indication",
        "snmp_status": "SNMP error status",
        "worker_exception": "SNMP read error",
        "empty_system_oids": "no SNMP system data",
        "ok": "read reported OK",
    },
}


def activity_message(language, mac, host, mode, result, details, *, reason=None, duration=None):
    """Format only observed values and safe diagnostic codes."""
    labels = _TEXT["de" if str(language).lower().split("-")[0] == "de" else "en"]
    name = " ".join(str(host.get("display_name") or host.get("name") or mac).split())[:128]
    parts = [f"{name} ({labels[mode]}): {labels[result]}"]
    if result == "success":
        count = details.get("fdb_entry_count")
        if str(count).isascii() and str(count).isdecimal():
            parts.append(f"{labels['entries']}: {count}")
        source = details.get("fdb_source")
        if source in ("q_bridge_mib_vlan_fdb", "bridge_mib_fdb"):
            parts.append(f"{labels['source']}: {source}")
    elif reason:
        # Never pass exception messages, credentials or arbitrary text.
        code = str(reason)
        if code.isascii() and len(code) <= 64 and code.replace("_", "").isalnum():
            parts.append(f"{labels['reason']}: {labels.get(code, code)}")
    if (isinstance(duration, (int, float)) and not isinstance(duration, bool)
            and isfinite(duration) and duration >= 0):
        seconds = f"{duration:.3f}"
        if labels is _TEXT["de"]:
            seconds = seconds.replace(".", ",")
        parts.append(f"{labels['duration']}: {seconds} s")
    return labels["name"], " | ".join(parts)


def fdb_activity_context(coordinator):
    """Reuse a context only until the next publication of the FDB sensor."""
    context = getattr(coordinator, "_fdb_activity_context", None)
    if context is None:
        context = coordinator._fdb_activity_context = Context()
    return context


def take_fdb_activity_context(coordinator):
    """Consume the pending context once; never attach it to a later scan."""
    context = getattr(coordinator, "_fdb_activity_context", None)
    coordinator._fdb_activity_context = None
    return context


async def async_log_fdb_activity(coordinator, mac, host, adapter, mode, result,
                                 details, *, reason=None, worker_completed=True):
    """Associate one completed attempt with the existing timestamp entity.

    The logbook is optional; no network request, new entity or state write.
    If no entity has been registered yet, do not invent its ID.
    """
    try:
        hass = coordinator.hass
        if not hass.services.has_service("logbook", "log"):
            return
        entity_id = er.async_get(hass).async_get_entity_id(
            "sensor", DOMAIN, f"{coordinator.entry.entry_id}_refresh_fdb")
        if not entity_id:
            return
        stats = getattr(adapter, "scan_diagnostics", {}).get(mac, {}) if worker_completed else {}
        name, message = activity_message(
            hass.config.language, mac, host, mode, result, details, reason=reason,
            duration=stats.get("worker_seconds"))
        await hass.services.async_call(
            "logbook", "log",
            {"name": name, "message": message, "entity_id": entity_id},
            blocking=False, context=fdb_activity_context(coordinator),
        )
    except Exception:
        # Logbook failure must never mark a valid network measurement failed.
        _LOGGER.debug("Optional FDB activity logging failed")
