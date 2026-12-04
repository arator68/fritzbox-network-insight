"""Diagnostic sensors for manual and automatic discovery results."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .device import normalize_mac
from .router_device import router_device_info
from .coordinator import FritzBoxDataUpdateCoordinator


DISCOVERY_STATUSES = ("not_started", "responded", "no_response", "no_targets", "no_adapters_configured")


def discovery_record(coordinator, mac):
    """Prefer an explicit manual result; otherwise expose verified automatic identity."""
    record = coordinator.discovery_results.get(mac)
    summary = coordinator.discovery_summaries.get(mac)
    if summary is not None:
        return {**(record or {}), **summary}
    if record is not None:
        return record
    if mac is None:
        metrics = getattr(coordinator.client, "router_metrics", {})
        if metrics.get("fritz_os"):
            return {"status": "responded", "discovery_mode": "automatic",
                    "protocols": ["tr064"], "scope": "configured_router"}
    host = (coordinator.data or {}).get(mac, {})
    if host.get("device_type_source") == "tplink_easy_smart_discovery":
        return {"status": "responded", "discovery_mode": "automatic",
                "protocols": ["tplink_easy_smart_discovery"]}
    return None


def discovery_status_attributes(coordinator, mac):
    """Small, source-preserving projection; never copy raw diagnostic tables."""
    record = discovery_record(coordinator, mac) or {}
    status = record.get("status")
    return {
        "discovery_result": status if status in DISCOVERY_STATUSES else "not_started",
        "discovery_timestamp": record.get("last_run"),
        "discovery_protocols": list(record.get("protocols") or []),
        "discovery_mode": record.get("discovery_mode"),
    }


def discovery_diagnostics_snapshot(coordinators, entry_id, requested_mac):
    """Return the existing live discovery record for one known MAC; no scan."""
    mac = normalize_mac(requested_mac)
    if mac is None:
        return {"error": "invalid_mac"}
    if entry_id:
        coordinator = coordinators.get(entry_id)
    elif len(coordinators) == 1:
        coordinator = next(iter(coordinators.values()))
    else:
        coordinator = None
    if coordinator is None:
        return {"error": "invalid_entry"}
    if mac not in (coordinator.data or {}):
        return {"error": "device_not_found"}
    record = discovery_record(coordinator, mac)
    return {
        "mac": mac,
        "discovery": dict(record) if record is not None else {
            "status": "not_started", "last_run": None, "requested": 0, "checked": 0,
        },
    }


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
        "fdb_diagnostics",
        "port_telemetry",
        "port_telemetry_columns",
        "entity_mib_classes",
        "entity_mib_parents",
        "host_resources_mib_rows",
        "printer_mib_rows",
    })
    _attr_translation_key = "manual_discovery_result"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(DISCOVERY_STATUSES)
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
        return discovery_record(self.coordinator, self._mac)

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
