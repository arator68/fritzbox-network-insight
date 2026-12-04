"""Sensors for FRITZ!Box Network Insight."""
from __future__ import annotations

from typing import Any
from datetime import datetime
from ipaddress import ip_address

from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.const import UnitOfTime
from homeassistant.helpers.entity import EntityCategory
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .router_device import router_device_info, router_mac, router_display_name, prune_router_host_discovery, router_identity
from .router_monitoring import FritzBoxRouterMetricSensor, FIELDS
from .router_metrics_coordinator import async_start_router_monitoring
from .refresh_diagnostics import SOURCES
from .coordinator import FritzBoxDataUpdateCoordinator
from .entity_id_migration import migrate_legacy_status_entity_id
from .discovery_result import (ManualDiscoveryResultSensor, DiscoveryTimestampSensor,
                               discovery_status_attributes)
from .entity_compaction import discovery_registry_plan, connection_registry_plan
from .lan_port_metadata import avm_lan_metrics
from .device_connection_sensors import (CONNECTION_FIELDS, FritzBoxDeviceConnectionSensor,
                                        connection_role, connection_evidence)
from .wlan_metric_sensors import WLAN_METRICS, existing_wlan_entities
from .switch_monitoring_sensors import async_setup_switch_monitoring

VISIBLE_WLAN_METRICS = (
    "channel", "channel_width", "signal_strength",
    "mesh_channel_width", "rx_rate", "tx_rate", "mesh_signal_tx_raw",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Create the overview sensor and one status sensor per discovered MAC."""
    coordinator: FritzBoxDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    router = router_mac(coordinator, entry)
    prune_router_host_discovery(hass, coordinator, entry)
    known_macs: set[str] = set()
    registered_ip_macs: set[str] = set()

    def _ip_entities(mac: str) -> list[SensorEntity]:
        if mac not in registered_ip_macs and _host_ip((coordinator.data or {}).get(mac)):
            registered_ip_macs.add(mac)
            return [FritzBoxHostIpSensor(coordinator, mac)]
        return []
    registered_connection_sensors: set[tuple[str, str]] = set()
    registered_router_metrics: set[str] = set()
    registered_refresh_sources: set[str] = set()
    registry = er.async_get(hass)
    # A provisional startup scan intentionally has no optional diagnostics.
    # Restore already registered timestamp entities even before the first
    # observation in this runtime; never create unused new source entities.
    existing_refresh_ids = {
        row.unique_id for row in er.async_entries_for_config_entry(registry, entry.entry_id)
        if row.config_entry_id == entry.entry_id and row.platform == DOMAIN
        and row.domain == "sensor"
    }

    def _refresh_entities() -> list[SensorEntity]:
        result = []
        for source in SOURCES:
            if source not in registered_refresh_sources and (
                f"{entry.entry_id}_refresh_{source}" in existing_refresh_ids
                or coordinator.refresh_diagnostics.snapshot(source)
            ):
                registered_refresh_sources.add(source)
                result.append(FritzBoxRefreshTimestampSensor(coordinator, entry, source))
        return result

    def _router_metric_entities() -> list[SensorEntity]:
        mac = router_mac(coordinator, entry)
        if mac is None:
            return []
        result: list[SensorEntity] = []
        for metric in sorted(getattr(coordinator.client, "router_metrics", {})):
            if metric in FIELDS and metric not in registered_router_metrics:
                registered_router_metrics.add(metric)
                result.append(FritzBoxRouterMetricSensor(coordinator, entry, mac, metric))
        return result

    def _connection_entities(mac: str) -> list[SensorEntity]:
        result: list[SensorEntity] = []
        host = (coordinator.data or {}).get(mac)
        fields = (
            () if mac == router_mac(coordinator, entry)
            else ("type",) if _is_wlan(host)
            else tuple(field for field in CONNECTION_FIELDS if field not in ("role", "evidence"))
        )
        compact = mac.replace(":", "").lower()
        # Protected legacy entities stay registered regardless of medium.
        fields += tuple(field for field in ("role", "evidence")
                        if f"host_{compact}_connection_{field}" in retained_connections)
        for field in fields:
            identity = (mac, field)
            if identity not in registered_connection_sensors:
                registered_connection_sensors.add(identity)
                result.append(FritzBoxDeviceConnectionSensor(coordinator, mac, field))
        return result

    registered_wlan_metrics: set[tuple[str, str]] = set()
    registered_wlan_metadata: set[tuple[str, str]] = set()
    retained_discovery, obsolete_discovery = discovery_registry_plan(
        er.async_entries_for_config_entry(registry, entry.entry_id), entry.entry_id, DOMAIN,
        computed_alias=getattr(er, "COMPUTED_NAME", object()),
    )
    retained_connections, obsolete_connections = connection_registry_plan(
        er.async_entries_for_config_entry(registry, entry.entry_id), entry.entry_id, DOMAIN,
        computed_alias=getattr(er, "COMPUTED_NAME", object()),
    )
    for entity_id in obsolete_discovery + obsolete_connections:
        registry.async_remove(entity_id)

    def _legacy_discovery_entities(mac):
        """Keep only explicitly customized existing discovery sensors."""
        compact = mac.replace(":", "").lower()
        result = []
        if f"host_{compact}_manual_discovery_result" in retained_discovery:
            result.append(ManualDiscoveryResultSensor(coordinator, entry, mac))
        if f"host_{compact}_discovery_timestamp" in retained_discovery:
            result.append(DiscoveryTimestampSensor(coordinator, entry, mac))
        return result

    # Remove redundant general connection sensors from WLAN devices.
    # The WLAN-specific peer sensor remains the single source for its parent.
    # Stable IDs are recreated if a device later becomes Ethernet.
    def _prune_wlan_lan_sensors() -> None:
        for registered in list(er.async_entries_for_config_entry(registry, entry.entry_id)):
            if registered.domain != "sensor" or registered.platform != DOMAIN:
                continue
            unique_id = registered.unique_id
            for field in ("switch_port", "port_speed", "peer"):
                suffix = f"_connection_{field}"
                if not unique_id.startswith("host_") or not unique_id.endswith(suffix):
                    continue
                compact_mac = unique_id[len("host_"):-len(suffix)]
                if len(compact_mac) != 12:
                    continue
                mac = ":".join(compact_mac[i:i+2] for i in range(0, 12, 2)).upper()
                if _is_wlan((coordinator.data or {}).get(mac)):
                    registry.async_remove(registered.entity_id)
                    registered_connection_sensors.discard((mac, field))
                break

    _prune_wlan_lan_sensors()
    if router is not None:
        compact = router.replace(":", "").lower()
        obsolete_router_ids = {f"host_{compact}_connection_{field}"
                               for field in CONNECTION_FIELDS if field not in ("role", "evidence")}
        for registered in list(er.async_entries_for_config_entry(registry, entry.entry_id)):
            if (registered.domain == "sensor" and registered.platform == DOMAIN
                    and registered.unique_id in obsolete_router_ids):
                registry.async_remove(registered.entity_id)
    # Retire the old WLAN-specific role entity; the status attribute now
    # carries the role for both LAN and WLAN.
    for registered in list(er.async_entries_for_config_entry(registry, entry.entry_id)):
        if (registered.domain == "sensor" and registered.platform == DOMAIN
                and registered.unique_id.startswith("host_")
                and registered.unique_id.endswith("_wlan_connection_role")):
            registry.async_remove(registered.entity_id)
    obsolete = ("mesh_channel", "mesh_peer_channel_width", "mesh_signal_rx_raw")
    for registered in list(er.async_entries_for_config_entry(registry, entry.entry_id)):
        if registered.domain == "sensor" and registered.platform == DOMAIN and any(
            registered.unique_id.endswith(f"_wlan_{key}") for key in obsolete
        ):
            registry.async_remove(registered.entity_id)

    # Existing registry entries define entity lifetime, not a single scan.
    # A missing observation (including the provisional startup snapshot) is
    # never evidence that a previously created sensor should be removed.
    retained_wlan_metrics, retained_wlan_metadata = existing_wlan_entities(
        er.async_entries_for_config_entry(registry, entry.entry_id),
        DOMAIN, VISIBLE_WLAN_METRICS,
    )

    def _wlan_entities(mac: str) -> list[SensorEntity]:
        host = (coordinator.data or {}).get(mac)
        if host is None:
            return []
        observations = coordinator.get_device_wlan_view(mac).get("metrics", {})
        result: list[SensorEntity] = []
        for key in VISIBLE_WLAN_METRICS:
            identity = (mac, key)
            if identity not in registered_wlan_metrics and (
                identity in retained_wlan_metrics or key in observations
            ):
                registered_wlan_metrics.add(identity)
                result.append(FritzBoxWlanMetricSensor(coordinator, mac, key))
        return result

    def _wlan_metadata_entities(mac: str) -> list[SensorEntity]:
        host = (coordinator.data or {}).get(mac)
        if host is None:
            return []
        observations = coordinator.get_device_wlan_view(mac).get("metadata", {})
        result: list[SensorEntity] = []
        for key in ("band", "peer"):
            identity = (mac, key)
            if identity not in registered_wlan_metadata and (
                identity in retained_wlan_metadata or key in observations
            ):
                registered_wlan_metadata.add(identity)
                result.append(FritzBoxWlanConnectionSensor(coordinator, mac, key))
        return result

    # Migrate registered legacy IDs before creating/adding entities.
    for mac, host in sorted((coordinator.data or {}).items()):
        compact_mac = mac.replace(":", "").lower()
        migrate_legacy_status_entity_id(
            hass,
            config_entry_id=entry.entry_id,
            unique_id=f"host_{compact_mac}_status",
            device_name=host.get("name") or mac,
            target_entity_id=f"sensor.fritzbox_network_insight_{compact_mac}_status",
        )

    entities: list[SensorEntity] = [
        FritzBoxDeviceCountSensor(coordinator, entry),
        FritzBoxTopologySensor(coordinator, entry),
        FritzBoxFdbTopologySensor(coordinator, entry),
        FritzBoxCombinedTopologySensor(coordinator, entry),
        ManualDiscoveryResultSensor(coordinator, entry),
        DiscoveryTimestampSensor(coordinator, entry),
    ]
    if getattr(coordinator, "startup_diagnostics", None) is not None:
        entities.append(FritzBoxStartupDurationSensor(coordinator, entry))
    entities.extend(_router_metric_entities())
    entities.extend(_refresh_entities())
    for mac in sorted((coordinator.data or {}).keys()):
        entities.append(FritzBoxHostStatusSensor(coordinator, entry, mac))
        entities.extend(_ip_entities(mac))
        entities.extend(_connection_entities(mac))
        if mac != router:
            entities.extend(_legacy_discovery_entities(mac))
            entities.append(FritzBoxHostUpdateTimestampSensor(coordinator, mac))
        entities.extend(_wlan_entities(mac))
        entities.extend(_wlan_metadata_entities(mac))
        known_macs.add(mac)
    async_add_entities(entities)

    @callback
    def _add_new_hosts() -> None:
        """Add entities for devices first seen during a later scan."""
        retired = coordinator.retired_macs
        known_macs.difference_update(retired)
        registered_ip_macs.difference_update(retired)
        retired_compacts = {mac.replace(":", "").lower() for mac in retired}
        retained_connections.difference_update({
            uid for uid in retained_connections if uid[5:17] in retired_compacts
        })
        for registered_set in (registered_connection_sensors, registered_wlan_metrics,
                               registered_wlan_metadata, retained_wlan_metrics,
                               retained_wlan_metadata):
            registered_set.difference_update({key for key in registered_set if key[0] in retired})
        _prune_wlan_lan_sensors()
        new_entities: list[SensorEntity] = _router_metric_entities() + _refresh_entities()
        for mac in sorted((coordinator.data or {}).keys()):
            new_entities.extend(_ip_entities(mac))
            if mac not in known_macs:
                compact_mac = mac.replace(":", "").lower()
                host = (coordinator.data or {}).get(mac, {})
                migrate_legacy_status_entity_id(
                    hass,
                    config_entry_id=entry.entry_id,
                    unique_id=f"host_{compact_mac}_status",
                    device_name=host.get("name") or mac,
                    target_entity_id=(
                        f"sensor.fritzbox_network_insight_{compact_mac}_status"
                    ),
                )
                known_macs.add(mac)
                new_entities.append(FritzBoxHostStatusSensor(coordinator, entry, mac))
                new_entities.extend(_connection_entities(mac))
                if mac != router_mac(coordinator, entry):
                    new_entities.extend(_legacy_discovery_entities(mac))
                    new_entities.append(FritzBoxHostUpdateTimestampSensor(coordinator, mac))
            # Restore existing sensors even if the host is offline or its
            # interface type is not yet known. First observations still gate
            # creation of entirely new sensors.
            new_entities.extend(_wlan_entities(mac))
            new_entities.extend(_wlan_metadata_entities(mac))
        if new_entities:
            async_add_entities(new_entities)

    @callback
    def _add_new_router_metrics():
        new = _router_metric_entities()
        if new:
            async_add_entities(new)

    entry.async_on_unload(coordinator.async_add_listener(_add_new_hosts))
    async_start_router_monitoring(hass, entry, coordinator, _add_new_router_metrics)
    async_setup_switch_monitoring(hass, entry, coordinator, async_add_entities)


def _host_ip(host):
    """Return the reported host address, including retained offline addresses."""
    value = (host or {}).get("ip_address")
    if not isinstance(value, str):
        return None
    try:
        address = ip_address(value.strip())
    except ValueError:
        return None
    return None if address.is_unspecified else str(address)


class FritzBoxHostIpSensor(CoordinatorEntity[FritzBoxDataUpdateCoordinator], SensorEntity):
    """Display the reported IP; MAC remains the stable entity identity."""

    _attr_has_entity_name = True
    _attr_translation_key = "host_ip_address"
    _attr_icon = "mdi:ip-network"

    def __init__(self, coordinator, mac):
        super().__init__(coordinator)
        self._mac = mac
        compact = mac.replace(":", "").lower()
        self._attr_unique_id = f"host_{compact}_ip_address"
        self.entity_id = f"sensor.fritzbox_network_insight_{compact}_ip_address"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, mac)}, connections={("mac", mac)},
        )

    @property
    def native_value(self):
        return _host_ip((self.coordinator.data or {}).get(self._mac))


def _is_wlan(host: dict[str, Any] | None) -> bool:
    return str((host or {}).get("interface_type") or "").strip().lower() in {"802.11", "wlan", "wifi", "wi-fi"}


class FritzBoxWlanMetricSensor(
    CoordinatorEntity[FritzBoxDataUpdateCoordinator], SensorEntity
):
    """A numeric WLAN measurement, retaining its original provenance."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:wifi"

    def __init__(self, coordinator: FritzBoxDataUpdateCoordinator, mac: str, metric: str) -> None:
        super().__init__(coordinator)
        self._mac = mac
        self._metric = metric
        compact_mac = mac.replace(":", "").lower()
        self._attr_unique_id = f"host_{compact_mac}_wlan_{metric}"
        self.entity_id = f"sensor.fritzbox_network_insight_{compact_mac}_wlan_{metric}"
        self._attr_translation_key = f"wlan_{metric}"
        self._attr_native_unit_of_measurement = WLAN_METRICS[metric][2]
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, mac)}, connections={("mac", mac)},
        )

    @property
    def _observation(self) -> dict[str, Any] | None:
        return self.coordinator.get_device_wlan_view(self._mac).get("metrics", {}).get(self._metric)

    @property
    def available(self) -> bool:
        return super().available and self._mac in (self.coordinator.data or {})

    @property
    def native_unit_of_measurement(self) -> str | None:
        """Use dBm only for the verified Mesh RX signal, not TR-064 values."""
        if self._metric == "signal_strength":
            observation = self._observation
            if observation and observation.get("source_field") == "mesh_rx_rcpi_raw":
                return "dBm"
            return None
        return WLAN_METRICS[self._metric][2]

    @property
    def native_value(self) -> int | float | None:
        observation = self._observation
        return observation["value"] if observation else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        observation = self._observation
        if observation is None:
            return {}
        return {key: value for key, value in observation.items() if key != "value"}


class FritzBoxWlanConnectionSensor(
    CoordinatorEntity[FritzBoxDataUpdateCoordinator], SensorEntity
):
    """One observed WLAN connection property for a MAC-identified host."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:wifi"

    def __init__(self, coordinator: FritzBoxDataUpdateCoordinator, mac: str, field: str) -> None:
        super().__init__(coordinator)
        self._mac = mac
        self._field = field
        compact = mac.replace(":", "").lower()
        self._attr_unique_id = f"host_{compact}_wlan_connection_{field}"
        self.entity_id = f"sensor.fritzbox_network_insight_{compact}_wlan_connection_{field}"
        self._attr_translation_key = f"wlan_connection_{field}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, mac)}, connections={("mac", mac)},
        )

    @property
    def _observation(self) -> dict[str, Any] | None:
        return self.coordinator.get_device_wlan_view(self._mac).get("metadata", {}).get(self._field)

    @property
    def available(self) -> bool:
        return super().available and self._mac in (self.coordinator.data or {})

    @property
    def native_value(self) -> str | None:
        observation = self._observation
        return observation["value"] if observation else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        observation = self._observation
        return {k: v for k, v in observation.items() if k != "value"} if observation else {}


class FritzBoxDeviceCountSensor(
    CoordinatorEntity[FritzBoxDataUpdateCoordinator], SensorEntity
):
    """Expose the number of hosts currently returned by the FRITZ!Box."""

    _attr_has_entity_name = True
    # Keep the complete live list, but do not record a large duplicate snapshot.
    _unrecorded_attributes = frozenset({"devices"})
    _attr_translation_key = "device_count"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:lan"

    def __init__(
        self,
        coordinator: FritzBoxDataUpdateCoordinator,
        entry: ConfigEntry,
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_device_count"
        self._attr_device_info = router_device_info(coordinator, entry)

    @property
    def native_value(self) -> int:
        """Return the number of currently discovered hosts."""
        return len(self.coordinator.data or {})

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose a compact device list for dashboards and troubleshooting."""
        return {
            "devices": [
                {
                    "mac": host["mac"],
                    "name": host["name"],
                    "ip_address": host["ip_address"],
                    "dns_name": host.get("dns_name"),
                    "device_type": host.get("device_type"),
                    "device_type_source": host.get("device_type_source"),
                    "device_type_confidence": host.get("device_type_confidence"),
                    "device_manufacturer": host.get("device_manufacturer"),
                    "device_model": host.get("device_model"),
                    "mac_vendor": host.get("mac_vendor"),
                    "mac_vendor_prefix": host.get("mac_vendor_prefix"),
                    "mac_vendor_source": host.get("mac_vendor_source"),
                    "mac_vendor_status": host.get("mac_vendor_status"),
                    "active": host.get("status_active", host["active"]),
                    "interface_type": host["interface_type"],
                }
                for host in (self.coordinator.data or {}).values()
            ]
        }


class FritzBoxHostStatusSensor(
    CoordinatorEntity[FritzBoxDataUpdateCoordinator], SensorEntity
):
    """Expose the current status and metadata of one MAC-identified host."""

    _attr_has_entity_name = True
    _attr_translation_key = "host_status"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["online", "offline", "unbekannt", "nicht_gefunden"]
    _attr_icon = "mdi:lan-connect"

    def __init__(
        self,
        coordinator: FritzBoxDataUpdateCoordinator,
        entry: ConfigEntry,
        mac: str,
    ) -> None:
        super().__init__(coordinator)
        self._mac = mac
        compact_mac = mac.replace(":", "").lower()
        self._attr_unique_id = f"host_{compact_mac}_status"

        # Suggest a stable, integration-specific entity_id based on the MAC.
        # The visible entity name remains simply "Status" on the device page.
        self.entity_id = f"sensor.fritzbox_network_insight_{compact_mac}_status"

        host = (coordinator.data or {}).get(mac, {})
        device_name = router_display_name(coordinator, entry, mac) or host.get("name") or mac
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, mac)},
            name=device_name,
            connections={("mac", mac)},
        )

    @property
    def device_info(self) -> DeviceInfo:
        """Use verified identification in the HA device registry."""
        host = self._host or {}
        info = {
            "identifiers": {(DOMAIN, self._mac)},
            "connections": {("mac", self._mac)},
            "name": router_display_name(self.coordinator, self.coordinator.entry, self._mac)
            or str(host.get("name") or self._mac),
        }
        identification = self.coordinator.device_identifications.get(self._mac) or {}
        registry_sources = host.get("registry_identity_sources", {})
        manufacturer = identification.get("device_manufacturer") or host.get("device_manufacturer")
        if not manufacturer and host.get("mac_vendor_status") == "matched":
            manufacturer = host.get("mac_vendor")
        model = identification.get("device_model") or host.get("device_model")
        if manufacturer and "device_manufacturer" not in registry_sources:
            info["manufacturer"] = manufacturer
        if model and "device_model" not in registry_sources:
            info["model"] = model
        for key, field in (("hw_version", "device_hardware_version"), ("sw_version", "device_firmware_version")):
            if host.get(field) and field not in registry_sources:
                info[key] = host[field]
        if host.get("device_software_version") and "device_software_version" not in registry_sources:
            info["sw_version"] = host["device_software_version"]
        if host.get("device_serial_number") and "device_serial_number" not in registry_sources:
            info["serial_number"] = host["device_serial_number"]
        info.update(router_identity(self.coordinator, self.coordinator.entry, self._mac))
        return DeviceInfo(**info)

    @property
    def _host(self) -> dict[str, Any] | None:
        """Return the latest host record for this MAC."""
        return (self.coordinator.data or {}).get(self._mac)

    @property
    def native_value(self) -> str:
        """Return online, offline, unknown, or not seen in the latest scan."""
        host = self._host
        if host is None:
            return "nicht_gefunden"
        if host.get("status_active", host["active"]) is True:
            return "online"
        if host.get("status_active", host["active"]) is False:
            return "offline"
        return "unbekannt"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose the available metadata without inventing missing values."""
        host = self._host
        discovery = discovery_status_attributes(self.coordinator, self._mac)
        if host is None:
            return {"mac": self._mac, "seen_in_latest_scan": False, **discovery,
                    "connection_role": None, "connection_evidence": None}
        attributes: dict[str, Any] = {
            **discovery,
            "connection_role": connection_role(host),
            "mac": host["mac"],
            "name": host["name"],
            "ip_address": host["ip_address"],
            "dns_name": host.get("dns_name"),
            "last_verified_dns_name": host.get("last_verified_dns_name"),
            "display_name": host.get("display_name"),
            "display_name_source": host.get("display_name_source"),
            "device_type": host.get("device_type"),
            "device_type_source": host.get("device_type_source"),
            "device_type_confidence": host.get("device_type_confidence"),
            "device_manufacturer": host.get("device_manufacturer"),
            "device_model": host.get("device_model"),
            "mac_vendor": host.get("mac_vendor"),
            "mac_vendor_prefix": host.get("mac_vendor_prefix"),
            "mac_vendor_source": host.get("mac_vendor_source"),
            "mac_vendor_status": host.get("mac_vendor_status"),
            "active": host.get("status_active", host["active"]),
            "interface_type": host["interface_type"],
            "seen_in_latest_scan": True,
        }
        for key in ("status_source", "status_confidence", "online_observations", "switch_port_observations"):
            if host.get(key):
                attributes[key] = host[key]
        for key in ("device_model_id", "device_hardware_version", "device_firmware_version", "device_software_version", "device_serial_number", "snmp_system_firmware_version"):
            if host.get(key):
                attributes[key] = host[key]
        for key in ("device_firmware_source", "registry_software_version", "registry_software_integrations", "registry_identity_sources"):
            if host.get(key):
                attributes[key] = host[key]
        if host.get("ha_registry"):
            attributes["ha_registry"] = host["ha_registry"]
        # Small repeater collection status; full raw responses stay in memory.
        repeater_ip = host.get("ip_address")
        repeater_configs = self.coordinator.entry.options.get("repeaters", {})
        if isinstance(repeater_configs, dict):
            for configured_host, config in repeater_configs.items():
                if not isinstance(config, dict):
                    continue
                if config.get("host") == repeater_ip or configured_host == repeater_ip:
                    attributes["repeater_raw_data"] = (
                        self.coordinator.repeater_raw_store.summary(configured_host)
                    )
                    break
        snapshot, connection = self.coordinator.get_device_connection_view(self._mac)
        attributes["connection_details"] = connection
        attributes["connection_evidence"] = connection_evidence(connection)
        if attributes["active"] is True:
            avm_metrics = avm_lan_metrics(self._mac, attributes["connection_details"],
                                          snapshot, self.coordinator.device_details)
            if avm_metrics:
                attributes["avm_lan_details"] = avm_metrics
        # Expose switch-port measurements only for endpoints explicitly
        # identified as Ethernet. FDB reachability alone cannot establish
        # whether a device uses LAN or WLAN.
        details = self.coordinator.device_details.get(self._mac)
        if details is not None:
            lan_ports = [
                dict(observation.value)
                for observation in details.values("lan_switch_port")
                if isinstance(observation.value, dict)
                and observation.value.get("endpoint_access") == "ethernet"
            ]
            if lan_ports:
                attributes["lan_switch_ports"] = lan_ports
            wlan_values = self.coordinator.get_device_wlan_view(self._mac).get("rows", [])
            if wlan_values:
                attributes["wlan_details"] = wlan_values
        return attributes


class FritzBoxTopologySensor(
    CoordinatorEntity[FritzBoxDataUpdateCoordinator], SensorEntity
):
    """Expose last observed LLDP links, without implying live connectivity."""

    _attr_has_entity_name = True
    _attr_translation_key = "lldp_topology"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:lan"

    def __init__(
        self,
        coordinator: FritzBoxDataUpdateCoordinator,
        entry: ConfigEntry,
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_lldp_topology"
        self._attr_device_info = router_device_info(coordinator, entry)

    @property
    def native_value(self) -> int:
        """Number of observed LLDP links."""
        return self.coordinator.get_topology_snapshot()["link_count"]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose the central MAC-keyed topology model."""
        return self.coordinator.get_topology_snapshot()


class FritzBoxFdbTopologySensor(
    CoordinatorEntity[FritzBoxDataUpdateCoordinator], SensorEntity
):
    """Last manually observed MAC reachability via switch ports."""

    _attr_has_entity_name = True
    _attr_translation_key = "fdb_topology"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:lan"

    def __init__(
        self,
        coordinator: FritzBoxDataUpdateCoordinator,
        entry: ConfigEntry,
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_fdb_topology"
        self._attr_device_info = router_device_info(coordinator, entry)

    @property
    def native_value(self) -> int:
        """Total number of saved FDB observations."""
        return self.coordinator.get_fdb_snapshot()["observation_count"]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Compact per-port summary; complete entries remain in the store."""
        snapshot = self.coordinator.get_fdb_snapshot()
        by_port: dict[str, dict[str, Any]] = {}
        for item in snapshot["observations"]:
            source = item.get("source_mac") or ""
            port = item.get("interface_name") or item.get("bridge_port") or ""
            key = f"{source}/{port}"
            if key not in by_port:
                by_port[key] = {
                    "source_mac": source,
                    "port": port,
                    "mac_count": 0,
                    "sample_macs": [],
                }
            by_port[key]["mac_count"] += 1
            if len(by_port[key]["sample_macs"]) < 5:
                by_port[key]["sample_macs"].append(item.get("target_mac"))
        return {
            "observation_count": snapshot["observation_count"],
            "source_count": snapshot["source_count"],
            "evidence": snapshot["evidence"],
            "connection": snapshot["connection"],
            "ports": list(by_port.values())[:64],
        }


class FritzBoxCombinedTopologySensor(
    CoordinatorEntity[FritzBoxDataUpdateCoordinator], SensorEntity
):
    """Overview of distinct confirmed LLDP links and FDB port reachability."""

    _attr_has_entity_name = True
    # Keep topology previews in live states, not as large Recorder snapshots.
    _unrecorded_attributes = frozenset({
        "mesh_links", "direct_links", "reachable_via_port_sample", "nodes_sample",
    })
    _attr_translation_key = "combined_topology"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:lan"

    def __init__(
        self,
        coordinator: FritzBoxDataUpdateCoordinator,
        entry: ConfigEntry,
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_combined_topology"
        self._attr_device_info = router_device_info(coordinator, entry)

    @property
    def native_value(self) -> int:
        """Number of MAC-keyed nodes in the combined observation model."""
        return self.coordinator.get_combined_topology_snapshot()["node_count"]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Bounded preview; full observations remain in their original stores."""
        snapshot = self.coordinator.get_combined_topology_snapshot()
        return {
            "node_count": snapshot["node_count"],
            "direct_link_count": snapshot["direct_link_count"],
            "reachability_count": snapshot["reachability_count"],
            "lldp_source_count": snapshot["lldp_source_count"],
            "fdb_source_count": snapshot["fdb_source_count"],
            "evidence": snapshot["evidence"],
            "mesh_node_count": snapshot["mesh_node_count"],
            "mesh_link_count": snapshot["mesh_link_count"],
            "mesh_unresolved_link_count": snapshot["mesh_unresolved_link_count"],
            "mesh_links": snapshot["mesh_links"][:32],
            "direct_links": snapshot["direct_links"][:16],
            "reachable_via_port_sample": snapshot["reachable_via_port"][:16],
            "nodes_sample": snapshot["nodes"][:16],
            "samples_truncated": (
                len(snapshot["reachable_via_port"]) > 16
                or len(snapshot["nodes"]) > 16
                or len(snapshot["direct_links"]) > 16
            ),
        }


class FritzBoxHostUpdateTimestampSensor(CoordinatorEntity[FritzBoxDataUpdateCoordinator], SensorEntity):
    """Last successful TR-064 observation of this MAC, not proof of reachability."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_translation_key = "host_update_timestamp"
    _attr_icon = "mdi:clock-check-outline"

    def __init__(self, coordinator, mac):
        super().__init__(coordinator)
        self._mac = mac
        compact_mac = mac.replace(":", "").lower()
        self._attr_unique_id = f"host_{compact_mac}_update_timestamp"
        self.entity_id = f"sensor.fritzbox_network_insight_{compact_mac}_update_timestamp"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, mac)},
            connections={("mac", mac)},
        )

    @property
    def native_value(self):
        host = (self.coordinator.data or {}).get(self._mac)
        if not host or host.get("mac") != self._mac:
            return None
        value = host.get("tr064_observed_at")
        if not isinstance(value, str):
            return None
        try:
            observed = datetime.fromisoformat(value)
        except ValueError:
            return None
        return observed if observed.utcoffset() is not None else None


class FritzBoxRefreshTimestampSensor(CoordinatorEntity[FritzBoxDataUpdateCoordinator], SensorEntity):
    """Last successful observation; actual attempts remain visible in attributes."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:clock-check-outline"

    def __init__(self, coordinator, entry, source):
        super().__init__(coordinator)
        self._source = source
        self._attr_unique_id = f"{entry.entry_id}_refresh_{source}"
        self._attr_translation_key = f"refresh_{source}"
        self._attr_device_info = router_device_info(coordinator, entry)

    @property
    def native_value(self):
        value = self.coordinator.refresh_diagnostics.snapshot(self._source).get("last_success")
        return datetime.fromisoformat(value) if value else None

    @property
    def extra_state_attributes(self):
        return self.coordinator.refresh_diagnostics.snapshot(self._source)


class FritzBoxStartupDurationSensor(SensorEntity):
    """Expose the completed setup measurement until the entry is reloaded."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_translation_key = "startup_duration"
    _attr_icon = "mdi:timer-outline"
    _attr_should_poll = False
    _attr_suggested_display_precision = 3

    def __init__(self, coordinator, entry):
        self._startup = coordinator.startup_diagnostics
        self._attr_unique_id = f"{entry.entry_id}_startup_duration"
        self._attr_device_info = router_device_info(coordinator, entry)

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(self._startup.subscribe(self.async_write_ha_state))

    @property
    def native_value(self):
        return (self._startup.snapshot() or {}).get("duration_seconds")

    @property
    def extra_state_attributes(self):
        return self._startup.snapshot() or {}
