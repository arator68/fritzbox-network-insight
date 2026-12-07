"""Home Assistant resource sensors, created only for observed valid metrics."""
from __future__ import annotations

import logging
import re

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator

from .const import DOMAIN
from .resource_monitor import ResourceMonitor, INTERVAL

KEY_PATTERN = re.compile(
    r"host_([0-9a-f]{12})_resource_((?:standard|tplink)_"
    r"(cpu_5_seconds|cpu_1_minute|cpu_5_minutes|memory_utilization)_([1-9][0-9]{0,9}))"
)


class ResourceCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry, parent):
        super().__init__(hass, logging.getLogger(__name__),
                         name=f"{DOMAIN}_resources_{entry.entry_id}", config_entry=entry,
                         update_interval=None)
        self.monitor = ResourceMonitor(parent)

    async def _async_update_data(self):
        return await self.monitor.refresh()

    @callback
    def targets_changed(self):
        changed, added = self.monitor.sync_targets()
        if changed:
            self.data = self.monitor.snapshot()
            self.async_update_listeners()
        if added:
            self.monitor.parent.snmp_dispatch.request_periodic("resource")


class ResourceSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_native_unit_of_measurement = "%"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator, mac, key, kind, index):
        super().__init__(coordinator)
        self._mac, self._key = mac, key
        compact = mac.replace(":", "").lower()
        suffix = f"resource_{key}"
        self._attr_unique_id = f"host_{compact}_{suffix}"
        self.entity_id = f"sensor.{DOMAIN}_{compact}_{suffix}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, mac)}, connections={("mac", mac)})
        self._attr_translation_key = f"resource_{kind}"
        self._attr_translation_placeholders = {"index": index}
        self._attr_icon = "mdi:cpu-64-bit" if kind.startswith("cpu_") else "mdi:memory"
        self._attr_suggested_display_precision = 2 if key.startswith("standard_memory_") else 0

    def _value(self):
        sample = self.coordinator.monitor.sample(self._mac) or {}
        return sample, sample.get("values", {}).get(self._key, {})

    @property
    def native_value(self):
        return self._value()[1].get("value")

    @property
    def available(self):
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self):
        sample, value = self._value()
        if not value:
            return {}
        return {"source": ("HOST-RESOURCES-MIB" if value["provider"] == "standard"
                           else "TPLINK-SYSMONITOR-MIB"),
                "provider": value["provider"], "resource_metric": value["metric"],
                "resource_index": value["index"], "snmp_oids": value["oids"],
                "switch_mac": self._mac, "observed_at": sample.get("observed_at")}


def async_setup_resource_monitoring(hass, entry, parent, async_add_entities):
    coordinator = ResourceCoordinator(hass, entry, parent)
    parent.resource_monitoring_coordinator = coordinator
    registered = set()
    registry = er.async_get(hass)
    pending = set()
    for row in er.async_entries_for_config_entry(registry, entry.entry_id):
        if row.domain != "sensor" or row.platform != DOMAIN:
            continue
        match = KEY_PATTERN.fullmatch(row.unique_id)
        if match:
            compact, key, kind, index = match.groups()
            # Retire only the two diagnostic-only TP-Link CPU windows. Keep
            # registry IDs, customizations and history; never delete entries.
            if key.startswith("tplink_") and kind in ("cpu_5_seconds", "cpu_1_minute"):
                if row.disabled_by is None:
                    registry.async_update_entity(
                        row.entity_id, disabled_by=er.RegistryEntryDisabler.INTEGRATION)
                continue
            mac = ":".join(compact[i:i+2] for i in range(0, 12, 2)).upper()
            pending.add((mac, key, kind, index))

    @callback
    def add_entities():
        registered.difference_update({identity for identity in registered
                                      if identity[0] in parent.retired_macs})
        new = []
        # Restore previously observed registry entries without rescanning the
        # whole registry on every host publication or creating unknown metrics.
        for identity in sorted(pending):
            mac, key, kind, index = identity
            if mac in parent.retired_macs:
                pending.discard(identity)
                continue
            if mac not in (parent.data or {}):
                continue
            pending.discard(identity)
            if (mac, key) not in registered:
                registered.add((mac, key))
                new.append(ResourceSensor(coordinator, mac, key, kind, index))
        for mac, sample in coordinator.monitor.snapshot().items():
            for key, value in sample.get("values", {}).items():
                if (mac, key) not in registered:
                    registered.add((mac, key))
                    new.append(ResourceSensor(
                        coordinator, mac, key, value["metric"], value["index"]))
        if new:
            async_add_entities(new)

    @callback
    def parent_updated():
        coordinator.targets_changed()
        add_entities()

    entry.async_on_unload(parent.async_add_listener(parent_updated))
    entry.async_on_unload(coordinator.async_add_listener(add_entities))
    parent.snmp_dispatch.register_periodic("resource", INTERVAL, coordinator.async_refresh)
    parent_updated()
