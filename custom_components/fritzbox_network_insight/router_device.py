"""Resolve the configured router to its MAC-identified Home Assistant device."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import DOMAIN
from .discovery.ha_registry import device_entry_ids, own_device


def router_mac(coordinator, entry: ConfigEntry) -> str | None:
    """Return a unique host MAC for the configured router IP, if known."""
    address = str(entry.data.get("host") or "").strip().lower()
    matches = [
        mac for mac, host in (coordinator.data or {}).items()
        if str(host.get("ip_address") or "").strip().lower() == address
    ]
    return matches[0] if len(matches) == 1 else None


def router_display_name(coordinator, entry: ConfigEntry, mac: str) -> str | None:
    """Use the model reported by the configured router, never a hardcoded model."""
    if mac != router_mac(coordinator, entry):
        return None
    model = getattr(getattr(coordinator, "client", None), "router_model", None)
    if not isinstance(model, str) or not model.strip():
        return None
    model = model.strip()
    return model if model.casefold().startswith("fritz!box") else f"FRITZ!Box {model}"


def router_identity(coordinator, entry, mac):
    """Metadata from the configured router's actual TR-064 responses."""
    model = router_display_name(coordinator, entry, mac)
    if not model:
        return {}
    result = {"manufacturer": "AVM", "model": model}
    firmware = getattr(coordinator.client, "router_metrics", {}).get("fritz_os")
    if firmware:
        result["sw_version"] = firmware
    hardware = getattr(coordinator.client, "router_metrics", {}).get("hardware_version")
    if hardware:
        result["hw_version"] = hardware
    return result


def router_device_info(coordinator, entry: ConfigEntry) -> DeviceInfo:
    """Reuse a physical router only when its configured address matches uniquely.

    Do not infer the router from its hostname, vendor, or a switch neighbor.
    Other configured FRITZ!Boxes remain independent.
    """
    mac = router_mac(coordinator, entry)
    if mac is not None:
        return DeviceInfo(
            identifiers={(DOMAIN, mac)},
            connections={("mac", mac)},
            **router_identity(coordinator, entry, mac),
        )
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=f"FRITZ!Box {entry.data.get('host', '')}",
        manufacturer="AVM",
        model="FRITZ!Box",
    )


def migrate_router_device(hass, coordinator, entry: ConfigEntry) -> int:
    """Move only this entry's central entities to its already existing physical device.

    Never remove a device still used by any entity or another config entry.
    The operation is safe to repeat after a restart.
    """
    mac = router_mac(coordinator, entry)
    if mac is None:
        return 0
    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    old = own_device(devices, entry.entry_id, identifier=(DOMAIN, entry.entry_id))
    physical = own_device(devices, entry.entry_id, identifier=(DOMAIN, mac))
    if physical is None:
        physical = own_device(devices, entry.entry_id, connection=("mac", mac))
    if physical is not None and entry.entry_id not in device_entry_ids(physical):
        physical = None
    if old is not None and entry.entry_id not in device_entry_ids(old):
        old = None
    if physical is not None:
        display_name = router_display_name(coordinator, entry, mac)
        changes = {key: value for key, value in router_identity(coordinator, entry, mac).items()
                   if getattr(physical, key, None) != value}
        if display_name and physical.name != display_name and getattr(physical, "name_by_user", None) is None:
            changes["name"] = display_name
        if changes:
            devices.async_update_device(physical.id, **changes)
    if old is None or physical is None or old.id == physical.id:
        return 0
    moved = 0
    for entity in list(er.async_entries_for_device(entities, old.id)):
        if entity.config_entry_id != entry.entry_id or entity.platform != DOMAIN:
            continue
        entities.async_update_entity(entity.entity_id, device_id=physical.id)
        moved += 1
    # Never delete a device belonging to another integration or still in use.
    if (
        not er.async_entries_for_device(entities, old.id)
        and device_entry_ids(old) == {entry.entry_id}
    ):
        devices.async_remove_device(old.id)
    return moved


def prune_router_host_discovery(hass, coordinator, entry: ConfigEntry) -> int:
    """Remove only obsolete per-host discovery controls for the configured router.

    Global discovery remains available; discovery for every other MAC is retained.
    """
    mac = router_mac(coordinator, entry)
    if mac is None:
        return 0
    compact = mac.replace(":", "").lower()
    unique_ids = {
        f"host_{compact}_manual_discovery",
        f"host_{compact}_manual_discovery_result",
    }
    registry = er.async_get(hass)
    removed = 0
    for entity in list(er.async_entries_for_config_entry(registry, entry.entry_id)):
        if (
            entity.platform == DOMAIN
            and entity.unique_id in unique_ids
            and entity.domain in ("button", "sensor")
        ):
            registry.async_remove(entity.entity_id)
            removed += 1
    return removed
