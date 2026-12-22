"""Fail-closed lifecycle cleanup, scoped to the current integration entry.

Absence requires a missing MAC in a successful nonempty TR-064 list and
three consecutive explicit negative GetSpecificHostEntry responses.
Offline and unknown hosts are still present. IP addresses are never used
as deletion identifiers.
"""
from __future__ import annotations

import logging
import re

from .const import DOMAIN
from .discovery.ha_registry import device_entry_ids, registry_pair
from .device import normalize_mac

_LOGGER = logging.getLogger(__name__)
MISSING_SCAN_LIMIT = 3
MAX_VERIFICATIONS = 8
_HOST_ID = re.compile(r"host_([0-9a-fA-F]{12})_.+")


class MissingDeviceTracker:
    """Runtime-only confirmations; restarting or failing a scan resets streaks."""

    def __init__(self):
        self.counts = {}
        self._cursor = ""

    def reset(self):
        self.counts.clear()
        self._cursor = ""

    def candidates(self, known, present, protected=()):
        """Bound checks per cycle; finish pending confirmations first."""
        absent = set(known) - set(present) - set(protected)
        pending = sorted(absent & self.counts.keys())
        fresh = sorted(absent - self.counts.keys())
        rotated = [mac for mac in fresh if mac > self._cursor] + [
            mac for mac in fresh if mac <= self._cursor]
        selected = (pending + rotated)[:MAX_VERIFICATIONS]
        new = [mac for mac in selected if mac not in self.counts]
        if new:
            self._cursor = new[-1]
        return selected

    def observe(self, known, present, *, confirmed, protected=()):
        if not present:
            self.reset()
            return set()
        absent = (set(known) - set(present) - set(protected)) & set(confirmed)
        self.counts = {mac: min(self.counts.get(mac, 0) + 1, MISSING_SCAN_LIMIT)
                       for mac in absent}
        return {mac for mac, count in self.counts.items() if count >= MISSING_SCAN_LIMIT}

    def forget(self, macs):
        for mac in macs:
            self.counts.pop(mac, None)


def entity_mac(entity):
    if entity.platform != DOMAIN:
        return None
    match = _HOST_ID.fullmatch(entity.unique_id or "")
    return normalize_mac(match.group(1)) if match else None


def _device_identifiers(device):
    return getattr(device, "identifiers", ()) or ()


def _has_malformed_identifiers(device):
    return any(registry_pair(identifier) is None
               for identifier in _device_identifiers(device))


def device_mac(device):
    macs = {pair[1] for identifier in _device_identifiers(device)
            if (pair := registry_pair(identifier)) is not None
            and pair[0] == DOMAIN and normalize_mac(pair[1]) == pair[1]}
    return next(iter(macs)) if len(macs) == 1 else None


def registry_inventory(entities, devices, entry_id):
    """Inventory even registry-only devices left behind across HA restarts."""
    owned = [entity for entity in entities
             if entity.config_entry_id == entry_id and entity.platform == DOMAIN]
    device_macs = {}
    unsafe_ids = set()
    for device in devices:
        device_macs[device.id] = device_mac(device)
        if _has_malformed_identifiers(device):
            unsafe_ids.add(device.id)
    known = {mac for mac in device_macs.values() if mac}
    # Unexpected identifiers are not proof of ownership or safe removal.
    protected = {mac for device_id, mac in device_macs.items()
                 if mac and device_id in unsafe_ids}
    for entity in owned:
        mac = entity_mac(entity)
        parent_mac = device_macs.get(entity.device_id)
        if mac:
            known.add(mac)
            if entity.device_id in unsafe_ids:
                protected.add(mac)
        # Central router/global sensors or inconsistent registry mappings must
        # never be removed through a host cleanup.
        if parent_mac and parent_mac != mac:
            protected.add(parent_mac)
            if mac:
                protected.add(mac)
    return known, protected


def without_macs(records, macs):
    return {key: value for key, value in records.items() if key not in macs}


def touches_mac(row, macs):
    return any(normalize_mac(row.get(field)) in macs for field in
               ("source_mac", "target_mac", "target_chassis_mac"))


def prune_topology(records, macs):
    return {source: [row for row in rows if not touches_mac(row, macs)]
            for source, rows in records.items() if source not in macs}


def prune_mesh(mesh, macs):
    return {**mesh,
            "nodes": [row for row in mesh.get("nodes", []) if row.get("mac") not in macs],
            "links": [row for row in mesh.get("links", []) if not touches_mac(row, macs)],
            "aliases": {alias: mac for alias, mac in mesh.get("aliases", {}).items()
                        if alias not in macs and mac not in macs}}


async def purge_device_data(coordinator, macs):
    """Persist MAC-scoped removals before removing entity/device registrations.

    Keep current observations for unrelated devices and user-supplied options.
    If storage fails, keep the registries intact and retry on a subsequent scan.
    """
    async with (coordinator._identification_save_lock,
                coordinator._topology_save_lock,
                coordinator._discovery_summary_lock):
        identifications = without_macs(coordinator.device_identifications, macs)
        summaries = without_macs(coordinator.discovery_summaries, macs)
        lldp = prune_topology(coordinator.topology_observations, macs)
        fdb = prune_topology(coordinator.fdb_observations, macs)
        history = [row for row in coordinator.port_history if not touches_mac(row, macs)]
        telemetry = await coordinator.switch_port_telemetry_store.async_load()
        filtered_telemetry = without_macs(telemetry, macs)
        if identifications != coordinator.device_identifications:
            await coordinator.identification_store.async_save(identifications)
        if summaries != coordinator.discovery_summaries:
            await coordinator.discovery_summary_store.async_save({
                key if key is not None else "global": value for key, value in summaries.items()
            })
        if lldp != coordinator.topology_observations:
            await coordinator.topology_store.async_save(lldp)
        if fdb != coordinator.fdb_observations:
            await coordinator.fdb_topology_store.async_save(fdb)
        if history != coordinator.port_history:
            await coordinator.port_history_store.async_save(history)
        if filtered_telemetry != telemetry:
            await coordinator.switch_port_telemetry_store.async_save(filtered_telemetry)
        await coordinator._dns_resolver.async_forget(macs)
        coordinator.device_identifications = identifications
        coordinator.discovery_summaries = summaries
        coordinator.topology_observations = lldp
        coordinator.fdb_observations = fdb
        coordinator.port_history = history

    for records in (coordinator.discovery_results, coordinator.device_details,
                    coordinator._wlan_observations, coordinator._mesh_wlan_details,
                    coordinator._mesh_refresh_pending, coordinator._tplink_identities,
                    coordinator._icmp_discovery.attempts):
        for mac in macs:
            records.pop(mac, None)
    for clients in coordinator._repeater_client_values.values():
        for mac in macs:
            clients.pop(mac, None)
    target = coordinator.entry.options.get("repeater_wlan_diagnostics", {})
    if isinstance(target, dict) and normalize_mac(target.get("target_mac")) in macs:
        coordinator._repeater_diag_values.clear()
    coordinator.mesh_topology = prune_mesh(coordinator.mesh_topology, macs)
    coordinator._device_status.forget(macs)
    coordinator._port_status_monitor.forget(macs)
    coordinator._topology_refresh.forget(macs)
    coordinator.refresh_diagnostics.forget(macs)
    # Force the next real discovery to replace old diagnostic snapshots.
    coordinator._mesh_last_attempt = 0.0
    coordinator._wlan_last_attempt = 0.0
    coordinator._repeater_raw_last_attempt = 0.0
    coordinator._tplink_last_attempt = None


def remove_owned_registry_entries(hass, entry_id, macs):
    """Use HA registry APIs; never delete devices owned by other integrations."""
    from homeassistant.helpers import device_registry as dr, entity_registry as er

    registry = er.async_get(hass)
    devices = dr.async_get(hass)
    candidates = list(dr.async_entries_for_config_entry(devices, entry_id))
    owned = list(er.async_entries_for_config_entry(registry, entry_id))
    _, protected = registry_inventory(owned, candidates, entry_id)
    macs = set(macs) - protected
    for entity in owned:
        if entity.config_entry_id == entry_id and entity_mac(entity) in macs:
            registry.async_remove(entity.entity_id)
    for device in candidates:
        mac = device_mac(device)
        if mac not in macs:
            continue
        # New HA versions return entry-specific devices. Older versions can
        # share devices; detach only our own config entry in that case.
        current = devices.async_get(device.id)
        if (current is None or device_mac(current) != mac
                or _has_malformed_identifiers(current)):
            continue
        owners = device_entry_ids(current)
        owner = getattr(current, "config_entry_id", None)
        if entry_id not in owners:
            continue
        remaining = er.async_entries_for_device(registry, current.id, include_disabled_entities=True)
        if owners - {entry_id}:
            if owner is None and not any(entity.config_entry_id == entry_id for entity in remaining):
                devices.async_update_device(current.id, remove_config_entry_id=entry_id)
            continue
        children = getattr(dr, "async_entries_for_parent_device", None)
        if remaining or (children is not None and children(devices, current.id)):
            continue
        if any((pair := registry_pair(identifier)) is None or pair[0] != DOMAIN
               for identifier in _device_identifiers(current)):
            continue
        devices.async_remove_device(current.id)
    return macs


async def async_cleanup_missing_devices(coordinator, hosts):
    """Called only after the current scan finished successfully."""
    from homeassistant.helpers import device_registry as dr, entity_registry as er

    entry_id = coordinator.entry.entry_id
    registry = er.async_get(coordinator.hass)
    devices = dr.async_get(coordinator.hass)
    known, protected = registry_inventory(
        er.async_entries_for_config_entry(registry, entry_id),
        dr.async_entries_for_config_entry(devices, entry_id), entry_id)
    # Protect the central router even if the global entity has not been
    # migrated yet. Never use an IP to identify a deletion target.
    for mac, host in (coordinator.data or {}).items():
        if (host.get("ip_address") == coordinator.entry.data.get("host")
                or str(host.get("mesh_role") or "").lower() == "master"):
            protected.add(mac)
    for mac, identity in coordinator.device_identifications.items():
        if normalize_mac(mac) == mac:
            known.add(mac)
    for records in (coordinator.discovery_summaries, coordinator.discovery_results):
        known.update(mac for mac in records if mac and normalize_mac(mac) == mac)
    tracker = coordinator._missing_devices
    if not hosts:
        tracker.reset()
        coordinator.refresh_diagnostics.set_cleanup({"result": "empty_host_list", "pending": {}})
        return
    candidates = tracker.candidates(known, hosts, protected)
    if not candidates:
        tracker.observe(known, hosts, confirmed=(), protected=protected)
        coordinator.refresh_diagnostics.set_cleanup({"result": "no_candidates", "pending": {}})
        return

    # A successful direct query for a listed MAC before and after the batch
    # establishes that the service is working. Prefer an active host.
    control = min(hosts, key=lambda mac: (hosts[mac].get("active") is not True, mac))
    results = await coordinator.hass.async_add_executor_job(
        coordinator.client.verify_missing_hosts, candidates, control)
    confirmed = {mac for mac in candidates if results.get(mac) == "absent"}
    retired = tracker.observe(known, hosts, confirmed=confirmed, protected=protected)
    diagnostics = {"result": "confirmed_absence" if confirmed else "no_confirmed_absence",
                   "checked": results, "pending": dict(tracker.counts)}
    coordinator.refresh_diagnostics.set_cleanup(diagnostics)
    if not retired:
        return
    await purge_device_data(coordinator, retired)
    removed = remove_owned_registry_entries(coordinator.hass, entry_id, retired)
    coordinator.retired_macs.update(removed)
    tracker.forget(removed)
    coordinator.refresh_diagnostics.set_cleanup({
        **diagnostics, "result": "removed", "removed": sorted(removed),
        "pending": dict(tracker.counts)})
    _LOGGER.info("Automatically removed %d absent network device(s): %s",
                 len(removed), ", ".join(sorted(removed)))
