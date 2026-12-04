"""Diagnostic sensors for manual and automatic discovery results."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .router_device import router_device_info
from .coordinator import FritzBoxDataUpdateCoordinator


class ManualDiscoveryResultSensor(
    CoordinatorEntity[FritzBoxDataUpdateCoordinator], SensorEntity
):
    """Expose the latest explicit discovery attempt, not a protocol support claim."""

    _attr_has_entity_name = True
    # Keep full discovery diagnostics in live state, not in Recorder history.
    _unrecorded_attributes = frozenset({
        "lldp_diagnostics",
        "lldp_neighbors",
        "fdb_entries",
        "fdb_status_summary",
        "port_telemetry",
        "port_telemetry_columns",
        "entity_mib_classes",
        "entity_mib_parents",
        "host_resources_mib_rows",
        "printer_mib_rows",
    })
    _attr_translation_key = "manual_discovery_result"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["not_started", "responded", "no_response", "no_targets", "no_adapters_configured"]
    _attr_icon = "mdi:radar"

    def __init__(
        self,
        coordinator: FritzBoxDataUpdateCoordinator,
        entry: ConfigEntry,
        mac: str | None = None,
    ) -> None:
        super().__init__(coordinator)
        self._mac = mac
        if mac is None:
            self._attr_unique_id = f"{entry.entry_id}_manual_discovery_result"
            self._attr_device_info = router_device_info(coordinator, entry)
        else:
            compact_mac = mac.replace(":", "").lower()
            self._attr_unique_id = f"host_{compact_mac}_manual_discovery_result"
            self.entity_id = (
                f"sensor.fritzbox_network_insight_{compact_mac}_discovery_result"
            )
            self._attr_device_info = DeviceInfo(
                identifiers={(DOMAIN, mac)},
                connections={("mac", mac)},
            )

    def _result(self):
        """Prefer an explicit manual result; otherwise expose verified automatic identity."""
        record = self.coordinator.discovery_results.get(self._mac)
        summary = self.coordinator.discovery_summaries.get(self._mac)
        if summary is not None:
            return {**(record or {}), **summary}
        if record is not None:
            return record
        if self._mac is None:
            metrics = getattr(self.coordinator.client, "router_metrics", {})
            if metrics.get("fritz_os"):
                return {"status": "responded", "discovery_mode": "automatic",
                        "protocols": ["tr064"], "scope": "configured_router"}
        host = (self.coordinator.data or {}).get(self._mac, {})
        if host.get("device_type_source") == "tplink_easy_smart_discovery":
            return {"status": "responded", "discovery_mode": "automatic",
                    "protocols": ["tplink_easy_smart_discovery"]}
        return None

    @property
    def native_value(self) -> str:
        """Return the most recent result, or not_started when no result exists."""
        record = self._result()
        status = record.get("status") if isinstance(record, dict) else None
        return status if status in self._attr_options else "not_started"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose the full live discovery result; Recorder omits bulky details."""
        record = self._result()
        if record is None:
            return {"last_run": None, "requested": 0, "checked": 0}
        return dict(record)


class DiscoveryTimestampSensor(ManualDiscoveryResultSensor):
    """Expose completion time from the same record as the result sensor."""

    _attr_translation_key = "discovery_timestamp"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_options = None

    def __init__(self, coordinator, entry, mac=None):
        super().__init__(coordinator, entry, mac)
        self._attr_unique_id = self._attr_unique_id.replace("manual_discovery_result", "discovery_timestamp")
        if mac is not None:
            self.entity_id = self.entity_id.replace("discovery_result", "discovery_timestamp")

    @property
    def native_value(self):
        from homeassistant.util.dt import parse_datetime
        record = self._result() or {}
        value = record.get("last_run")
        return parse_datetime(value) if isinstance(value, str) else None

    @property
    def extra_state_attributes(self):
        return {}
