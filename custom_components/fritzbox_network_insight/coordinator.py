"""Coordinator for FRITZ!Box Network Insight."""
from __future__ import annotations

import asyncio
import logging
import json
from time import monotonic
from datetime import datetime, timezone
from typing import Any

from fritzconnection.core.exceptions import FritzAuthorizationError, FritzSecurityError
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.storage import Store

from .const import DEFAULT_SCAN_INTERVAL, DOMAIN
from .router_device import router_mac
from .router_metrics_coordinator import RouterMetricsCoordinator
from .device_status import DeviceStatusResolver, SnmpResponse
from .discovery.icmp import IcmpDiscovery
from .icmp_policy import icmp_selected_devices, icmp_priority_settings
from .priority_icmp import PriorityIcmpMonitor
from .discovery.port_status import PortStatusMonitor
from .discovery.port_telemetry import merge_port_telemetry
from .topology_refresh import TopologyRefresh
from .refresh_diagnostics import RefreshDiagnostics
from .snmp_dispatch import SnmpDispatch, async_drained_read
from .snmp_scheduler import EndpointOwners, Job, Kind, Status
from .fdb_activity import collect_fdb_activity, async_log_fdb_cycle
from .device_classifier import classify_device
from .discovery import DiscoveryManager
from .discovery.snmp import SnmpDiscoveryAdapter
from .discovery.tplink_interfaces import async_discover as async_discover_tplink, enrich_host as enrich_tplink_host
from .mac_vendor import lookup_mac_vendor
from .mesh import fetch_mesh, parse_mesh
from .mesh_refresh import pending_mesh_refresh, mesh_refresh_due, resolve_mesh_refresh
from .mesh_wlan_details import extract_mesh_wlan_details
from .interface_resolution import resolve_host_interfaces
from .wlan_details import fetch_wlan_devices
from .repeater_wlan_diagnostics import fetch_repeater_wlan_diagnostics, fetch_repeater_clients
from .repeater_raw_store import RepeaterRawStore, fetch_repeater_raw
from .repeater_auth import RepeaterAuthGuard
from .device_details import (
    DeviceDetails, details_from_host, add_snmp_details,
    add_mesh_link_details, add_lldp_link_details, add_wlan_details,
    index_device_detail_links,
)
from .lan_device_details import add_lan_port_details
from .snmp_device_classifier import classify_snmp_system
from .discovery.standard_identity import extract_standard_identity, merge_snmp_identity
from .discovery.ha_registry import (
    read_registry, normalize_mac, resolve_registry_software, resolve_registry_identity,
    registry_projection_changes, device_entry_ids, own_device,
)
from .identification_store import IdentificationStore
from .topology.lldp_matcher import match_lldp_neighbors
from .topology.model import build_lldp_links, topology_snapshot
from .topology.store import TopologyStore
from .topology.fdb_model import build_fdb_observations
from .topology.fdb_store import FdbTopologyStore
from .switch_port_telemetry_store import SwitchPortTelemetryStore
from .topology.combined import CombinedTopologyCache
from .connection_details import PublishedConnectionViews
from .wlan_views import PublishedWlanViews
from .topology.internal_graph import build_internal_graph
from .topology.port_history import PortHistoryStore, merge_port_history
from .dns import DnsIdentityResolver
from .device_cleanup import MissingDeviceTracker, async_cleanup_missing_devices
from .fritzbox_client import (
    FritzBoxAuthenticationError,
    FritzBoxClient,
    FritzBoxConnectionError,
)

_LOGGER = logging.getLogger(__name__)


class FritzBoxDataUpdateCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Fetch and normalize the current FRITZ!Box host list."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: FritzBoxClient,
        entry: ConfigEntry,
    ) -> None:
        self.client = client
        self._combined_topology_cache = CombinedTopologyCache()
        self._connection_views = PublishedConnectionViews()
        self._wlan_views = PublishedWlanViews()
        self._device_status = DeviceStatusResolver()
        self.refresh_diagnostics = RefreshDiagnostics()
        self.startup_diagnostics = None
        self._startup_basis_only = False
        self._startup_needs_full_refresh = False
        self._icmp_discovery = IcmpDiscovery(self.refresh_diagnostics)
        self._priority_icmp_discovery = IcmpDiscovery(self.refresh_diagnostics)
        self._priority_scan_hosts = None
        self._priority_icmp_pending = False
        self.priority_icmp = PriorityIcmpMonitor(hass, entry, self._async_priority_icmp_cycle)
        self._port_status_monitor = PortStatusMonitor(self.refresh_diagnostics)
        self._topology_refresh = TopologyRefresh()
        self.discovery_summary_store = Store(hass, 1, f"{DOMAIN}.discovery_results.{entry.entry_id}")
        self.discovery_summaries = {}
        self._discovery_summary_lock = asyncio.Lock()
        self.discovery_results: dict[str | None, dict[str, Any]] = {}
        self.switch_port_telemetry_store = SwitchPortTelemetryStore(hass, entry.entry_id)
        self.device_identifications: dict[str, dict[str, str]] = {}
        self.device_details: dict[str, DeviceDetails] = {}
        self.identification_store = IdentificationStore(hass, entry.entry_id)
        self.topology_store = TopologyStore(hass, entry.entry_id)
        self.fdb_topology_store = FdbTopologyStore(hass, entry.entry_id)
        self.port_history_store = PortHistoryStore(hass, entry.entry_id)
        self.port_history: list[dict[str, str]] = []
        self.fdb_observations: dict[str, list[dict[str, str | None]]] = {}
        self.topology_observations: dict[str, list[dict[str, Any]]] = {}
        self._topology_save_lock = asyncio.Lock()
        self._identification_save_lock = asyncio.Lock()
        self._discovery = DiscoveryManager()
        self.entry = entry
        self.mesh_topology: dict[str, Any] = {"nodes": [], "links": [], "aliases": {}}
        self._mesh_last_attempt: float = 0.0
        self._mesh_refresh_pending: dict[str, float] = {}
        self._mesh_wlan_details: dict[str, list[dict[str, Any]]] = {}
        self._mesh_wlan_observed_at: str | None = None
        self._wlan_observations: dict[str, dict[str, dict[str, Any]]] = {}
        self._wlan_observed_at: str | None = None
        self._wlan_last_attempt: float = 0.0
        self._repeater_diag_last_attempt: float = 0.0
        self._repeater_clients_last_attempt: float = 0.0
        self._repeater_raw_last_attempt: float = 0.0
        self.repeater_raw_store = RepeaterRawStore()
        self.repeater_auth = RepeaterAuthGuard(hass, entry.entry_id)
        self._repeater_diag_values: dict[str, int] = {}
        self._repeater_client_values: dict[str, dict[str, dict[str, int]]] = {}
        self._repeater_diag_observed_at: str | None = None
        self._tplink_last_attempt: float | None = None
        self._tplink_identities = {}
        self._snmp_last_attempt: float = 0.0
        owners = hass.data.setdefault(f"_{DOMAIN}_snmp_endpoint_owners", EndpointOwners())
        self.snmp_dispatch = SnmpDispatch(owners, create_task=lambda coro: entry.async_create_background_task(
            hass, coro, f"{DOMAIN}_snmp_dispatch_{entry.entry_id}", eager_start=False))
        self.refresh_diagnostics.snmp_scheduler_snapshot = self.snmp_dispatch.snapshot
        self._optional_tasks = {}
        self._optional_slots = asyncio.Semaphore(2)
        self._dns_resolver = DnsIdentityResolver(
            Store(hass, 1, f"{DOMAIN}.dns_identity.{entry.entry_id}")
        )
        self._missing_devices = MissingDeviceTracker()
        self._device_lifecycle_lock = asyncio.Lock()
        self.retired_macs: set[str] = set()
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=DEFAULT_SCAN_INTERVAL,
        )
        self.router_monitoring = RouterMetricsCoordinator(hass, entry, self)

    async def async_load_discovery_summaries(self) -> None:
        try:
            saved = await self.discovery_summary_store.async_load()
            if isinstance(saved, dict):
                self.discovery_summaries = {
                    (None if key == "global" else key): value
                    for key, value in saved.items() if isinstance(value, dict)
                }
        except Exception:
            _LOGGER.exception("Could not restore discovery results")

    async def async_save_discovery_summary(self, mac, record, mode):
        summary = {key: record[key] for key in (
            "status", "requested", "checked", "protocols", "last_run"
        ) if key in record}
        summary["discovery_mode"] = mode
        async with self._discovery_summary_lock:
            self.discovery_summaries[mac] = summary
            try:
                await self.discovery_summary_store.async_save({
                    key if key is not None else "global": value
                    for key, value in self.discovery_summaries.items()
                })
            except Exception:
                _LOGGER.exception("Could not save discovery results")

    async def async_load_identifications(self) -> None:
        """Restore verified identifications before the first FRITZ!Box scan."""
        self.device_identifications = await self.identification_store.async_load()
        for mac, identification in self.device_identifications.items():
            self._update_identified_device_registry(mac, identification)

    async def async_load_topology(self) -> None:
        """Restore last-observed LLDP links; not a live connectivity claim."""
        try:
            self.topology_observations = await self.topology_store.async_load()
            _LOGGER.info("Restored LLDP topology: %d sources, %d links", len(self.topology_observations), sum(len(v) for v in self.topology_observations.values()))
        except Exception:
            _LOGGER.exception("Could not load saved LLDP topology")
            self.topology_observations = {}

    async def async_load_fdb_topology(self) -> None:
        """Restore last manual FDB observations, not live connectivity."""
        try:
            self.fdb_observations = await self.fdb_topology_store.async_load()
            _LOGGER.info("Restored FDB topology: %d sources, %d observations", len(self.fdb_observations), sum(len(v) for v in self.fdb_observations.values()))
        except Exception:
            _LOGGER.exception("Could not load saved FDB topology")
            self.fdb_observations = {}

    async def async_load_switch_port_telemetry(self) -> None:
        """Restore last observed port measurements before the first host scan."""
        try:
            self.discovery_results.update(await self.switch_port_telemetry_store.async_load())
        except Exception:
            _LOGGER.exception("Could not load saved switch port telemetry")

    async def async_load_port_history(self) -> None:
        """Restore last-seen port records without claiming devices are online."""
        try:
            self.port_history = await self.port_history_store.async_load()
        except Exception:
            _LOGGER.exception("Could not load saved port history")
            self.port_history = []

    def get_fdb_snapshot(self) -> dict[str, Any]:
        """Expose last-observed MAC reachability separately from LLDP links."""
        observations = [
            dict(item)
            for source in sorted(self.fdb_observations)
            for item in self.fdb_observations[source]
        ]
        return {
            "observations": observations,
            "observation_count": len(observations),
            "source_count": len(self.fdb_observations),
            "evidence": "last_manual_fdb_observation",
            "connection": "reachable_via_port",
        }

    def get_combined_topology_snapshot(self) -> dict[str, Any]:
        """Combine persisted LLDP and FDB evidence without inferring links."""
        return self._combined_topology_cache.snapshot(
            self.topology_observations,
            self.fdb_observations,
            self.data or {},
            self.mesh_topology,
        )

    def _publish_connection_views(self, hosts: dict[str, dict[str, Any]]) -> None:
        """Resolve once per published host snapshot, including manual discovery."""
        snapshot = self._combined_topology_cache.snapshot(
            self.topology_observations, self.fdb_observations, hosts, self.mesh_topology,
        )
        self._connection_views.publish(hosts, snapshot)
        self._wlan_views.publish(hosts, self.device_details, self.mesh_topology)

    def get_device_wlan_view(self, mac: str) -> dict[str, Any]:
        """Return the already published WLAN projection, without recalculation."""
        return self._wlan_views.view(mac)

    def get_published_wlan_views(self):
        """Reuse only a matching successful host publication, not a failed refresh."""
        if not self.last_update_success:
            return None
        return self._wlan_views.for_snapshot(self.data, self.device_details, self.mesh_topology)

    def get_device_connection_view(self, mac: str) -> tuple[dict[str, Any], dict[str, Any]]:
        """Read the published topology and per-MAC connection without rescanning."""
        return self._connection_views.view(mac)

    def get_internal_topology_graph(self) -> dict[str, Any]:
        """Build the full internal graph without exposing it as sensor attributes."""
        snapshot = {**self.get_combined_topology_snapshot(), "port_history": list(self.port_history)}
        return build_internal_graph(snapshot)

    def get_topology_snapshot(self) -> dict[str, Any]:
        """Provide a single, dashboard-ready topology data model."""
        return topology_snapshot(self.topology_observations, self.data or {})

    def _update_identified_device_registry(
        self, mac: str, identification: dict[str, str]
    ) -> None:
        """Update an existing HA device after verified protocol identification."""
        registry = dr.async_get(self.hass)
        device = own_device(registry, self.entry.entry_id, identifier=(DOMAIN, mac))
        if device is None or self.entry.entry_id not in device_entry_ids(device):
            return
        changes: dict[str, str] = {}
        manufacturer = identification.get("device_manufacturer")
        model = identification.get("device_model")
        if manufacturer and device.manufacturer != manufacturer:
            changes["manufacturer"] = manufacturer
        if model and device.model != model:
            changes["model"] = model
        for key, field in (("hw_version", "device_hardware_version"), ("sw_version", "device_firmware_version")):
            value = identification.get(field)
            if key == "sw_version":
                value = identification.get("device_software_version") or value
            if value and getattr(device, key) != value:
                changes[key] = value
        serial = identification.get("device_serial_number")
        if serial and getattr(device, "serial_number", None) != serial:
            changes["serial_number"] = serial
        if changes:
            registry.async_update_device(device.id, **changes)

    def _refresh_registry_software(self, mac, host, identification, observation) -> bool:
        """Refresh supplemental metadata without treating our own record as evidence."""
        for key in ("registry_software_version", "registry_software_integrations"):
            host.pop(key, None)
        supplemental = resolve_registry_software(observation, identification or {})
        host.update(supplemental)
        if identification is None:
            return False
        marker = "registry_projected_software_version"
        previous = identification.get(marker)
        registry = dr.async_get(self.hass)
        device = own_device(registry, self.entry.entry_id, identifier=(DOMAIN, mac))
        if device is None or device_entry_ids(device) != {self.entry.entry_id}:
            return False
        authoritative = identification.get("device_software_version") or identification.get("device_firmware_version")
        version = supplemental.get("registry_software_version") if not authoritative else None
        if version:
            if device.sw_version != version:
                registry.async_update_device(device.id, sw_version=version)
            identification[marker] = version
        else:
            if not authoritative and previous and device.sw_version == previous:
                registry.async_update_device(device.id, sw_version=None)
            identification.pop(marker, None)
        return previous != identification.get(marker)

    def _refresh_host_registry_names(self, hosts) -> None:
        """Synchronize existing, exclusively owned MAC-based host names."""
        registry = dr.async_get(self.hass)
        configured_router = str(self.entry.data.get("host") or "").strip().lower()
        known_router = router_mac(self, self.entry)
        for mac, host in hosts.items():
            address = str(host.get("ip_address") or "").strip().lower()
            # The configured router retains its independently resolved model name.
            if mac == known_router or (configured_router and address == configured_router):
                continue
            name = host.get("name")
            if not isinstance(name, str) or not name.strip():
                continue
            name = name.strip()
            # A MAC or IP fallback is not a new observed device name.
            if normalize_mac(name) is not None or name.lower() == address:
                continue
            device = own_device(registry, self.entry.entry_id, identifier=(DOMAIN, mac))
            if (device is None or device_entry_ids(device) != {self.entry.entry_id}
                    or device.name_by_user is not None or device.name == name):
                continue
            registry.async_update_device(device.id, name=name)

    def _refresh_registry_identity(self, mac, host, observation) -> bool:
        """Read-only enrichment, with explicit projection into our own record."""
        host.pop("registry_entity_roles", None)
        values, sources = resolve_registry_identity(observation, host)
        registry = dr.async_get(self.hass)
        device = own_device(registry, self.entry.entry_id, identifier=(DOMAIN, mac))
        changed = False
        if device is not None and device_entry_ids(device) == {self.entry.entry_id}:
            previous = self.device_identifications.get(mac, {})
            changes, markers = registry_projection_changes(
                device, previous, values, host,
                host.get("mac_vendor") if host.get("mac_vendor_status") == "matched" else None,
            )
            if changes:
                registry.async_update_device(device.id, **changes)
            if markers != previous:
                if markers:
                    self.device_identifications[mac] = markers
                else:
                    self.device_identifications.pop(mac, None)
                changed = True
        host.update(values)
        if sources:
            host["registry_identity_sources"] = sources
        return changed

    def _record_snmp_identity(self, mac, result_details, publish=False) -> bool:
        """Update protocol identity independently of FDB/LLDP availability."""
        changed = False
        known_identity = self.device_identifications.get(mac, {})
        known_host = (self.data or {}).get(mac, {})
        identified = {
            **extract_standard_identity(result_details),
            **classify_snmp_system(
                result_details,
                known_device_types=(known_identity.get("detected_device_type"),
                                    known_host.get("device_type"),
                                    known_host.get("detected_device_type")),
            ),
        }
        if identified or any(result_details.get(field) for field in ("device_model", "device_serial_number", "device_manufacturer", "device_hardware_version", "device_firmware_version", "device_software_version")):
            for field in ("device_hardware_version", "device_firmware_version", "device_software_version", "device_serial_number", "device_manufacturer", "device_model"):
                if result_details.get(field):
                    identified[field] = result_details[field]
            previous = self.device_identifications.get(mac, {})
            system_version = identified.get("snmp_system_firmware_version")
            identified = merge_snmp_identity(previous, identified)
            if previous.get("device_firmware_version") and not identified.get("device_firmware_version"):
                if publish and self.data and mac in self.data:
                    self.data[mac].pop("device_firmware_version", None)
                registry = dr.async_get(self.hass)
                device = own_device(registry, self.entry.entry_id, identifier=(DOMAIN, mac))
                if (device is not None and device.sw_version == system_version
                        and device_entry_ids(device) == {self.entry.entry_id}
                        and not identified.get("device_software_version")):
                    registry.async_update_device(device.id, sw_version=None)
            if self.device_identifications.get(mac) != identified:
                self.device_identifications[mac] = identified
                changed = True
            result_details.update({key: value for key, value in identified.items() if key.startswith("device_") or key == "snmp_system_firmware_version"})
            if identified.get("detected_device_type"):
                result_details["device_type"] = identified["detected_device_type"]
                result_details["device_type_source"] = identified["detected_device_type_source"]
            # Update the live host record so status sensors change immediately.
            self._update_identified_device_registry(mac, identified)
            if publish and self.data and mac in self.data:
                host = self.data[mac]
                host.update(identified)
                observation = read_registry(self.hass).get(normalize_mac(mac))
                if observation:
                    host["ha_registry"] = observation
                else:
                    host.pop("ha_registry", None)
                if self._refresh_registry_software(mac, host, identified, observation):
                    self.device_identifications[mac] = identified
                    changed = True
                host.update(classify_device(host))
                if (identified.get("device_type_confidence")
                        and host.get("device_type_source") == identified.get("detected_device_type_source")):
                    host["device_type_confidence"] = identified["device_type_confidence"]

        return changed

    async def _async_save_identifications(self) -> None:
        async with self._identification_save_lock:
            try:
                await self.identification_store.async_save(self.device_identifications)
            except Exception:
                _LOGGER.exception("Could not persist device identification")

    def _icmp_selected(self, hosts):
        return icmp_selected_devices(self.entry.options, hosts)

    def _icmp_probe_selected(self, hosts):
        # Priority has its own probe budget and clock (including port recovery).
        return (self._icmp_selected(hosts) | self._port_selected()) - icmp_priority_settings(self.entry.options)[0]

    def _port_selected(self):
        values = self.entry.options.get("port_status_devices", [])
        return {mac for mac in values if isinstance(mac, str)} if isinstance(values, list) else set()

    def _apply_device_status(self, hosts) -> None:
        configured = self.entry.options.get("snmp_devices", {})
        self._device_status.apply(hosts, configured if isinstance(configured, dict) else {}, monotonic(),
                                  icmp_selected=self._icmp_selected(hosts) | self._port_selected()
                                  | icmp_priority_settings(self.entry.options)[0],
                                  port_selected=self._port_selected())

    @staticmethod
    def _priority_target_current(hosts, mac, ip, observed=None):
        """Reject absent, ambiguous, changed or subsequently contradicted targets."""
        host = hosts.get(mac, {})
        if (not ip or host.get("mac") != mac or host.get("ip_address") != ip
                or sum(row.get("ip_address") == ip for row in hosts.values()) != 1):
            return False
        if observed is not None:
            stamp = host.get("tr064_observed_monotonic")
            if host.get("active") is False and isinstance(stamp, (int, float)) and stamp >= observed:
                return False
            loss = host.get("_port_loss")
            if isinstance(loss, dict):
                event = loss.get("loss_monotonic")
                if isinstance(event, (int, float)) and event >= observed:
                    return False
        return True

    async def _async_priority_icmp_cycle(self, devices, interval):
        """Probe outside the lifecycle lock, using only verified known addresses."""
        if not self.last_update_success:
            return
        hosts = self.data or {}
        latest = self._priority_scan_hosts if self._priority_scan_hosts is not None else hosts
        targets = {mac for mac in devices - self.retired_macs
                   if self._priority_target_current(latest, mac, hosts.get(mac, {}).get("ip_address"))}
        if not targets:
            return
        snapshot = {mac: dict(host) for mac, host in hosts.items()}
        settings = (devices, interval)

        def publish(mac, response):
            self._publish_priority_icmp(mac, response, settings)

        await self._priority_icmp_discovery.async_discover(
            self.hass, snapshot, targets, priority=True, on_response=publish)

    def _publish_priority_icmp(self, mac, response, settings):
        """Synchronous event-loop publication: no scan, no lifecycle-lock wait."""
        if (not self.last_update_success or mac in self.retired_macs
                or icmp_priority_settings(self.entry.options) != settings or mac not in settings[0]):
            return
        hosts = self.data or {}
        latest = self._priority_scan_hosts if self._priority_scan_hosts is not None else hosts
        if not all(self._priority_target_current(rows, mac, response.ip, response.observed_monotonic)
                   for rows in (hosts, latest)):
            return
        host = hosts[mac]
        previous = {mac: dict(host)}
        changed = self._device_status.record_priority_icmp(mac, host, response, monotonic())
        # A concurrent scan must incorporate even replies received after its
        # final resolver pass but before cleanup/publishing has completed.
        self._priority_icmp_pending = True
        if changed:
            self.async_update_listeners()
            configured = self.entry.options.get("snmp_devices", {})
            self._topology_refresh.record(previous, hosts, self.fdb_observations,
                configured if isinstance(configured, dict) else {}, monotonic())

    def record_switch_monitoring_response(self, mac, target, response: SnmpResponse) -> None:
        """Accept only current switch targets; apply on the normal host refresh."""
        hosts = self.data or {}
        address, generation = target
        ip = str(address) if address is not None else ""
        host = hosts.get(mac, {})
        configured = self.entry.options.get("snmp_devices", {})
        settings = configured.get(mac) if isinstance(configured, dict) else None
        if (not self.last_update_success or mac in self.retired_macs
                or host.get("mac") != mac or host.get("device_type") != "switch"
                or not ip or host.get("ip_address") != ip or response.ip != ip
                or sum(row.get("ip_address") == ip for row in hosts.values()) != 1
                or not isinstance(settings, dict) or not settings.get("enabled", True)
                or settings != generation):
            return
        self._device_status.record_monitoring_snmp(mac, response, generation)

    def forget_switch_monitoring_responses(self, macs) -> None:
        self._device_status.forget_monitoring_snmp(macs)

    async def async_record_manual_discovery(
        self, mac: str | None, *, status: str, requested: int, checked: int,
        protocols: tuple[str, ...] = (), details: dict[str, str] | None = None,
        publish: bool = True, scan_hosts: dict[str, dict[str, Any]] | None = None,
        snmp_responses: dict[str, SnmpResponse] | None = None,
        observed_at: str | None = None, observed_monotonic: float | None = None,
    ) -> bool:
        """Record independent observations; return whether fresh FDB was accepted."""
        observation_hosts = scan_hosts if scan_hosts is not None else (self.data or {})
        stamp = observed_at or datetime.now(timezone.utc).isoformat()
        if mac is not None and mac not in observation_hosts:
            return False  # A late manual result must not restore a retired device.
        for response_mac, response in (snmp_responses or {}).items():
            if response_mac in observation_hosts and (mac is None or response_mac == mac):
                self._device_status.record_snmp(response_mac, response)
        result_details = dict(details or {})
        matched = None
        # Match only exact LLDP chassis MACs against known FRITZ!Box hosts.
        # This is an observation annotation, not an inferred network edge.
        if (mac is not None and "snmp" in protocols
                and result_details.get("lldp_status") in {"ok", "empty"}
                and "lldp_neighbors" in result_details):
            try:
                raw_neighbors = json.loads(result_details["lldp_neighbors"])
                if (isinstance(raw_neighbors, list)
                        and all(isinstance(item, dict) for item in raw_neighbors)
                        and bool(raw_neighbors) == (result_details["lldp_status"] == "ok")):
                    matched = match_lldp_neighbors(raw_neighbors, observation_hosts)
                    result_details["lldp_neighbors"] = json.dumps(
                        matched, ensure_ascii=False
                    )
                    result_details["lldp_matched_count"] = str(sum(
                        item["match_status"] == "matched" for item in matched
                    ))
                    result_details["lldp_unmatched_count"] = str(sum(
                        item["match_status"] == "unmatched" for item in matched
                    ))
                    result_details["lldp_ambiguous_count"] = str(sum(
                        item["match_status"] == "ambiguous" for item in matched
                    ))
            except (ValueError, TypeError):
                _LOGGER.debug("Could not parse LLDP neighbor observations")
        topology_changed = False
        if matched is not None:
            # An explicitly complete empty LLDP table may remove links;
            # failures, limits and malformed results never reach here.
            try:
                links = build_lldp_links(mac, matched, observed_at=stamp)
                if mac in self.topology_observations or links:
                    self.topology_observations[mac] = links
                    topology_changed = True
            except (ValueError, TypeError):
                _LOGGER.debug("Invalid LLDP observations; retaining previous topology")
        fdb_changed = False
        # Only replace saved FDB observations after a successful complete walk.
        # Unavailable or truncated results must preserve the previous snapshot.
        if (mac is not None and "snmp" in protocols
                and result_details.get("fdb_status") == "ok"
                and result_details.get("fdb_truncated") == "false"
                and "fdb_entries" in result_details):
            try:
                entries = json.loads(result_details["fdb_entries"])
                if isinstance(entries, list) and all(isinstance(item, dict) for item in entries):
                    observations = build_fdb_observations(mac, entries, observation_hosts,
                                                          observed_at=stamp)
                    # Keep the existing automatic empty-walk safeguard, and
                    # reject malformed nonempty responses rather than erasing data.
                    if (entries and observations) or (not entries and (
                            publish or not self.fdb_observations.get(mac))):
                        self.fdb_observations[mac] = observations
                        fdb_changed = True
            except (ValueError, TypeError):
                _LOGGER.debug("Invalid FDB observations; retaining previous topology")

        changed = (
            self._record_snmp_identity(mac, result_details, publish)
            if mac is not None and "snmp" in protocols else False
        )

        previous_record = self.discovery_results.get(mac, {})
        record = {
            "status": status,
            "requested": requested,
            "checked": checked,
            "protocols": list(protocols),
            **result_details,
            "last_run": stamp,
        }
        fresh_ports = False
        if mac is not None:
            fresh_ports = merge_port_telemetry(
                previous_record, record, result_details if "snmp" in protocols else {}, stamp
            )
        if fdb_changed:
            record["fdb_observed_at"] = stamp
            if fresh_ports:
                try:
                    kwargs = {"timestamp": stamp}
                    if observed_monotonic is not None:
                        kwargs["now"] = observed_monotonic
                    self._port_status_monitor.record_snapshot(
                        mac, result_details, observation_hosts, **kwargs)
                except Exception:
                    _LOGGER.debug("Optional port status snapshot rejected", exc_info=True)
        self.discovery_results[mac] = record
        self.discovery_results[mac]["discovery_mode"] = "manual" if publish else "automatic"
        await self.async_save_discovery_summary(
            mac, self.discovery_results[mac], self.discovery_results[mac]["discovery_mode"]
        )
        # Manual SNMP discovery runs independently of the periodic host scan.
        # Keep only complete, verified port telemetry for restart recovery.
        # Persisted readings are last-observed, never current link assertions.
        if mac is not None and fresh_ports:
            await self._async_save_port_telemetry(mac, record)
        # A manual SNMP scan must publish the switch's own IF-MIB telemetry
        # immediately. Otherwise LLDP connection sensors see stale device details
        # until the next periodic host scan.
        if publish and self.device_details and mac is not None:
            details = self.device_details.get(mac)
            if (
                details is not None
                and "snmp" in protocols
                and fresh_ports
            ):
                fresh = DeviceDetails(mac=mac)
                add_snmp_details(fresh, self.discovery_results[mac])
                # Replace only the refreshed IF-MIB observations, avoiding
                # duplicate readings and preserving all other detail sources.
                for key in (
                    "snmp_port_telemetry",
                    "snmp_port_telemetry_status",
                    "snmp_port_telemetry_reason",
                    "snmp_port_telemetry_columns",
                ):
                    if key in fresh.observations:
                        details.observations[key] = fresh.observations[key]
                    else:
                        details.observations.pop(key, None)
            # Refresh FDB reachability independently of direct LLDP links.
            add_lan_port_details(
                self.device_details, self.discovery_results, self.fdb_observations, self.data
            )
        if publish:
            current_hosts = self.data or {}
            previous_hosts = {key: dict(host) for key, host in current_hosts.items()}
            self._apply_device_status(current_hosts)
            configured = self.entry.options.get("snmp_devices", {})
            self._topology_refresh.record(previous_hosts, current_hosts, self.fdb_observations,
                                          configured if isinstance(configured, dict) else {}, monotonic())
            self._publish_connection_views(current_hosts)
            self.async_update_listeners()
        if fdb_changed:
            async with self._topology_save_lock:
                try:
                    # A complete SNMP FDB walk is evidence of observation,
                    # not proof of a direct cable or current online status.
                    updated = merge_port_history(
                        self.port_history, self.fdb_observations.get(mac, [])
                    )
                    await self.port_history_store.async_save(updated)
                    self.port_history = updated
                except Exception:
                    _LOGGER.exception("Could not persist port history")
        if fdb_changed:
            async with self._topology_save_lock:
                try:
                    await self.fdb_topology_store.async_save(self.fdb_observations)
                    _LOGGER.info("Saved FDB topology: %d sources, %d observations", len(self.fdb_observations), sum(len(v) for v in self.fdb_observations.values()))
                except Exception:
                    _LOGGER.exception("Could not persist FDB topology")
        if topology_changed:
            async with self._topology_save_lock:
                try:
                    await self.topology_store.async_save(self.topology_observations)
                    _LOGGER.info("Saved LLDP topology: %d sources, %d links", len(self.topology_observations), sum(len(v) for v in self.topology_observations.values()))
                except Exception:
                    _LOGGER.exception("Could not persist LLDP topology")
        if changed:
            await self._async_save_identifications()
        return fdb_changed

    async def _async_save_port_telemetry(self, mac, record) -> None:
        saved = self.switch_port_telemetry_store.sanitize({mac: record})
        if saved:
            async with self._topology_save_lock:
                try:
                    existing = await self.switch_port_telemetry_store.async_load()
                    existing.update(saved)
                    await self.switch_port_telemetry_store.async_save(existing)
                except Exception:
                    _LOGGER.exception("Could not persist switch port telemetry")

    async def _async_refresh_snmp_topology(self, hosts: dict[str, dict[str, Any]], *, detached=False, monitoring_targets=None):
        """Schedule bounded transport groups; apply results outside the dispatcher."""
        configured = self.entry.options.get("snmp_devices", {})
        if not isinstance(configured, dict) or not configured:
            return
        now = monotonic()
        configured = {mac: dict(settings) for mac, settings in configured.items()
                      if isinstance(settings, dict) and settings.get("enabled", True)}
        targets = [(mac, host) for mac, host in sorted(hosts.items())
                   if mac in configured and host.get("ip_address")
                   and sum(row.get("ip_address") == host["ip_address"] for row in hosts.values()) == 1]
        generations = {mac: (self.discovery_results.get(mac, {}).get("last_run"),
                             self.discovery_results.get(mac, {}).get("fdb_observed_at"))
                       for mac, _ in targets}
        monitoring_samples = {}
        activity_rows = []
        attempted = False
        completed_reads = {}

        def current_target(mac, host):
            current = (self.data or {}) if detached else hosts
            row = current.get(mac, {})
            return ((not detached or self.last_update_success)
                    and row.get("mac") == mac and row.get("ip_address") == host.get("ip_address")
                    and sum(item.get("ip_address") == host["ip_address"] for item in current.values()) == 1
                    and self.entry.options.get("snmp_devices", {}).get(mac) == configured.get(mac)
                    and (self.discovery_results.get(mac, {}).get("last_run"),
                         self.discovery_results.get(mac, {}).get("fdb_observed_at")) == generations[mac])

        async def read_target(mac, host):
            nonlocal attempted
            if not current_target(mac, host):
                return None
            if not attempted:
                self._snmp_last_attempt = monotonic()
                attempted = True
            attempt_stamp = self.refresh_diagnostics.attempt("snmp", mac)
            self._topology_refresh.note_attempt(mac, monotonic())
            adapter = SnmpDiscoveryAdapter(configured)
            request = (monitoring_targets or {}).get(mac)
            if (detached and request is not None and str(request[0]) == host.get("ip_address")
                    and request[1] == configured.get(mac)):
                adapter.monitoring_requested = True
            started = monotonic()
            stamp = datetime.now(timezone.utc).isoformat()
            evidence, error = None, None
            try:
                evidence = await async_drained_read(adapter.async_discover(host), 15)
            except Exception as err:
                error = err
            mode = "joint" if getattr(adapter, "monitoring_requested", False) else "topology"
            details = (getattr(adapter, "scan_diagnostics", {}).get(mac, {})
                       if error is None else {})
            self.refresh_diagnostics.record_snmp_activity(
                mode, mac, **{**details, "mode": mode,
                "elapsed_seconds": round(monotonic()-started, 3),
                "result": "success" if evidence is not None else
                          "timeout" if isinstance(error, TimeoutError) else "failed"})
            reading = (adapter, evidence, error, stamp, started, attempt_stamp)
            completed_reads[mac] = reading
            return reading

        for offset in range(0, len(targets), 2):
            batch = targets[offset:offset+2]
            # Jobs use distinct per-cycle keys. Currentness is checked per
            # target so one changed target does not suppress its healthy peer.
            async def read_group(group=batch):
                return await asyncio.gather(*(read_target(mac, host) for mac, host in group))

            outcome = await self.snmp_dispatch.submit(Job(
                key=(Kind.TOPOLOGY, now, offset), kind=Kind.TOPOLOGY,
                endpoints=tuple(str(host["ip_address"]) for _, host in batch),
                due=now, budget=18, operation=read_group,
                current=lambda group=batch: any(current_target(mac, host) for mac, host in group)))
            if outcome.status != Status.SUCCESS:
                # The whole group may have overrun while draining a single
                # slow worker. Do not report the healthy peer as an SNMP
                # failure, and never manufacture a failure for queued work.
                for mac, host in batch:
                    reading = completed_reads.get(mac)
                    if reading is None:
                        continue
                    adapter, evidence, error, stamp, started, attempt_stamp = reading
                    latest = self.refresh_diagnostics.records.get("snmp", {}).get(mac, {})
                    if latest.get("last_attempt") != attempt_stamp:
                        continue
                    result = "failed" if error is not None else "discarded"
                    self.refresh_diagnostics.finish("snmp", mac, result=result,
                        phase="snmp_request", reason=outcome.status.value)
                    if host.get("device_type") == "switch" or mac in self.fdb_observations:
                        self.refresh_diagnostics.attempt("fdb", mac)
                        self.refresh_diagnostics.finish("fdb", mac, result=result,
                            phase="snmp_request", reason=outcome.status.value)
                continue
            for (mac, host), reading in zip(batch, outcome.value):
                if reading is None:
                    continue
                adapter, evidence, read_error, observed_at, observed_monotonic, attempt_stamp = reading
                if not detached:
                    await self._async_apply_automatic_snmp(mac, host, adapter, evidence, read_error, hosts,
                                                          activity_rows=activity_rows)
                    continue
                # Crucial: the dispatcher has released its transport slot.
                # The host cycle may await an event/live-port job while it
                # holds the lifecycle lock, so never await it in the pump.
                async with self._device_lifecycle_lock:
                    latest = self.refresh_diagnostics.records.get("snmp", {}).get(mac, {})
                    superseded = latest.get("last_attempt") != attempt_stamp
                    if (not 0 <= monotonic() - observed_monotonic < 60
                            or not current_target(mac, host) or superseded):
                        if not superseded:
                            self.refresh_diagnostics.finish("snmp", mac, result="discarded")
                        if host.get("device_type") == "switch" or mac in self.fdb_observations:
                            collect_fdb_activity(activity_rows, mac, host, adapter, "periodic",
                                "discarded", {}, reason="target_or_snapshot_changed",
                                worker_completed=read_error is None)
                        continue
                    current = self.data or {}
                    await self._async_apply_automatic_snmp(
                        mac, current[mac], adapter, evidence, read_error, current,
                        observed_at=observed_at, observed_monotonic=observed_monotonic,
                        activity_rows=activity_rows)
                    snapshot = getattr(adapter, "monitoring_snapshot", None)
                    if (monitoring_targets and mac in monitoring_targets and evidence is not None
                            and read_error is None and snapshot is not None
                            and mac not in self.retired_macs):
                        monitoring_samples[mac] = snapshot
        await async_log_fdb_cycle(self, activity_rows)
        return monitoring_samples

    async def _async_apply_automatic_snmp(self, mac, host, adapter, evidence, read_error, hosts,
                                          *, observed_at=None, observed_monotonic=None,
                                          activity_rows=None):
        switch = (mac in self.fdb_observations or host.get("device_type") == "switch"
                  or (self.data or {}).get(mac, {}).get("device_type") == "switch")
        if switch:
            self.refresh_diagnostics.attempt("fdb", mac)
        phase = "snmp_request"
        snmp_succeeded = False
        details = {}
        activity_result = None
        activity_reason = None
        try:
            if read_error is not None:
                raise read_error
            if evidence is None:
                progress = getattr(adapter, "progress", {}).get(mac, {})
                diagnostic = {"phase": phase, "worker_phase": progress.get("phase"),
                              "error_type": progress.get("error_type"), "reason": progress.get("reason")}
                self.refresh_diagnostics.finish("snmp", mac, result="no_response", **diagnostic)
                if switch:
                    self.refresh_diagnostics.finish("fdb", mac, result="no_response", **diagnostic)
                    activity_result, activity_reason = "no_response", diagnostic.get("reason")
                return
            phase = "response_processing"
            details = adapter.results.get(mac, {})
            response = adapter.responses.get(mac)
            if response is not None:
                self._device_status.record_snmp(mac, response)
            snmp_succeeded = response is not None
            self.refresh_diagnostics.finish("snmp", mac, result="success" if snmp_succeeded else "no_response", phase="snmp_request")
            if not switch and details.get("fdb_status") == "ok":
                switch = True
                self.refresh_diagnostics.attempt("fdb", mac)
            if switch:
                # Only a valid accepted FDB snapshot counts as success below.
                activity_result = "incomplete" if details.get("fdb_truncated") == "true" else "not_accepted"
                activity_reason = str(details.get("fdb_status") or "missing_status")
                self.refresh_diagnostics.finish("fdb", mac, result=activity_result, phase="fdb_validation", reason=activity_reason)
            # LLDP, FDB, identity and port telemetry have independent
            # success criteria. The regular scan publishes only once.
            phase = "apply_and_persist_discovery"
            timing = ({"observed_at": observed_at, "observed_monotonic": observed_monotonic}
                      if observed_at is not None else {})
            fdb_accepted = await self.async_record_manual_discovery(
                mac, status="responded", requested=1, checked=1,
                protocols=("snmp",), details=details, publish=False, scan_hosts=hosts, **timing,
            )
            if fdb_accepted:
                phase = "resolve_refresh_event"
                self._topology_refresh.resolve_switch(mac, self.fdb_observations.get(mac, []))
                if switch:
                    self.refresh_diagnostics.finish("fdb", mac)
                    activity_result, activity_reason = "success", None
            elif activity_reason == "ok" and activity_result == "not_accepted":
                activity_reason = "snapshot_rejected"
        except asyncio.CancelledError:
            activity_result = None
            raise
        except Exception as err:
            progress = getattr(adapter, "progress", {}).get(mac, {})
            diagnostic = {"phase": phase, "error_type": type(err).__name__,
                          "worker_phase": progress.get("phase")}
            if not snmp_succeeded:
                self.refresh_diagnostics.finish("snmp", mac, result="failed", **diagnostic)
            if switch:
                self.refresh_diagnostics.finish("fdb", mac, result="failed", **diagnostic)
                activity_result = "failed"
                activity_reason = "timeout" if isinstance(err, TimeoutError) else type(err).__name__
            _LOGGER.warning("Automatic SNMP topology refresh failed for %s: phase=%s type=%s worker=%s",
                            mac, phase, type(err).__name__, progress.get("phase"))
        finally:
            if switch and activity_result is not None:
                collect_fdb_activity(
                    activity_rows, mac, host, adapter, "periodic", activity_result, details,
                    reason=activity_reason, worker_completed=read_error is None,
                )

    async def _async_refresh_event_switches(self, hosts, configured) -> None:
        """Refresh only affected switch FDB/IF-MIB; preserve independent identity data."""
        activity_rows = []
        configured = {mac: dict(settings) for mac, settings in configured.items()
                      if isinstance(settings, dict) and settings.get("enabled", True)}
        adapter = SnmpDiscoveryAdapter(configured)
        for mac in self._topology_refresh.due_switches(monotonic()):
            host = hosts.get(mac)
            settings = configured.get(mac)
            if not host or not isinstance(settings, dict) or not settings.get("enabled", True):
                continue
            # A unique current address is required before contacting a switch.
            ip = host.get("ip_address")
            if not ip or sum(other.get("ip_address") == ip for other in hosts.values()) != 1:
                continue
            due = monotonic()
            attempted = False

            def current():
                return (self.entry.options.get("snmp_devices", {}).get(mac) == settings
                        and mac not in self.retired_macs
                        and host.get("mac") == mac and host.get("ip_address") == ip
                        and sum(row.get("ip_address") == ip for row in hosts.values()) == 1)

            async def read():
                nonlocal attempted
                attempted = True
                self._topology_refresh.note_attempt(mac, monotonic())
                self.refresh_diagnostics.attempt("snmp", mac)
                self.refresh_diagnostics.attempt("fdb", mac)
                try:
                    return await async_drained_read(adapter.async_discover_topology(host), 12), None
                except Exception as err:
                    return None, err

            switch = True
            phase = "snmp_request"
            snmp_succeeded = False
            details = {}
            activity_result = None
            activity_reason = None
            worker_completed = False
            try:
                outcome = await self.snmp_dispatch.submit(Job(
                    key=(Kind.EVENT_TOPOLOGY, due, mac), kind=Kind.EVENT_TOPOLOGY,
                    endpoints=(str(ip),), due=due, budget=15, operation=read,
                    current=current, latest_start=due+15))
                if outcome.status != Status.SUCCESS:
                    if attempted:
                        result = "failed" if outcome.status in {Status.TIMEOUT, Status.FAILED} else "discarded"
                        self.refresh_diagnostics.finish("snmp", mac, result=result)
                        self.refresh_diagnostics.finish("fdb", mac, result=result)
                    continue
                evidence, error = outcome.value
                if error is not None:
                    raise error
                worker_completed = True
                if not current():
                    self.refresh_diagnostics.finish("snmp", mac, result="discarded")
                    self.refresh_diagnostics.finish("fdb", mac, result="discarded")
                    continue
                if evidence is None:
                    progress = getattr(adapter, "progress", {}).get(mac, {})
                    diagnostic = {"phase": phase, "worker_phase": progress.get("phase"),
                                  "error_type": progress.get("error_type"), "reason": progress.get("reason")}
                    self.refresh_diagnostics.finish("snmp", mac, result="no_response", **diagnostic)
                    if switch:
                        self.refresh_diagnostics.finish("fdb", mac, result="no_response", **diagnostic)
                        activity_result, activity_reason = "no_response", diagnostic.get("reason")
                    continue
                phase = "response_processing"
                details = adapter.results.get(mac, {})
                response = adapter.responses.get(mac)
                if response is not None:
                    self._device_status.record_snmp(mac, response)
                snmp_succeeded = response is not None
                self.refresh_diagnostics.finish("snmp", mac, result="success" if snmp_succeeded else "no_response", phase="snmp_request")
                if not switch and details.get("fdb_status") == "ok":
                    switch = True
                    self.refresh_diagnostics.attempt("fdb", mac)
                if switch:
                    # Only a valid accepted FDB snapshot counts as success below.
                    activity_result = "incomplete" if details.get("fdb_truncated") == "true" else "not_accepted"
                    activity_reason = str(details.get("fdb_status") or "missing_status")
                    self.refresh_diagnostics.finish("fdb", mac, result=activity_result, phase="fdb_validation", reason=activity_reason)
                # IF-MIB is independent of the FDB read. Preserve identity
                # timestamps and never present a retained snapshot as fresh.
                stamp = datetime.now(timezone.utc).isoformat()
                record = self.discovery_results.setdefault(mac, {"protocols": ["snmp"]})
                fresh_ports = merge_port_telemetry(dict(record), record, details, stamp)
                if fresh_ports:
                    await self._async_save_port_telemetry(mac, record)
                if details.get("fdb_status") != "ok" or details.get("fdb_truncated") != "false":
                    continue
                rows = json.loads(details.get("fdb_entries", "null"))
                if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
                    activity_reason = "invalid_snapshot"
                    continue
                # Preserve the established empty-walk safeguard.
                if not rows and self.fdb_observations.get(mac):
                    activity_reason = "empty_snapshot_retained"
                    continue
                phase = "apply_fdb"
                observations = build_fdb_observations(mac, rows, hosts, observed_at=stamp)
                if rows and not observations:
                    activity_reason = "snapshot_rejected"
                    continue
                if fresh_ports:
                    try:
                        self._port_status_monitor.record_snapshot(mac, details, hosts, timestamp=stamp)
                    except Exception:
                        _LOGGER.debug("Optional event port status snapshot rejected", exc_info=True)
                self.fdb_observations[mac] = observations
                record.update({key: value for key, value in details.items() if key.startswith("fdb_")})
                record["fdb_observed_at"] = stamp
                self._topology_refresh.resolve_switch(mac, observations)
                self.refresh_diagnostics.finish("fdb", mac)
                phase = "persist_fdb"
                async with self._topology_save_lock:
                    self.port_history = merge_port_history(self.port_history, observations, observed_at=stamp)
                    await self.port_history_store.async_save(self.port_history)
                    await self.fdb_topology_store.async_save(self.fdb_observations)
                activity_result, activity_reason = "success", None
            except asyncio.CancelledError:
                activity_result = None
                raise
            except Exception as err:
                progress = getattr(adapter, "progress", {}).get(mac, {})
                diagnostic = {"phase": phase, "error_type": type(err).__name__,
                              "worker_phase": progress.get("phase")}
                if not snmp_succeeded:
                    self.refresh_diagnostics.finish("snmp", mac, result="failed", **diagnostic)
                self.refresh_diagnostics.finish("fdb", mac, result="failed", **diagnostic)
                activity_result = "failed"
                activity_reason = "timeout" if isinstance(err, TimeoutError) else type(err).__name__
                _LOGGER.warning("Event-driven switch topology refresh failed for %s: phase=%s type=%s worker=%s",
                                mac, phase, type(err).__name__, progress.get("phase"))
            finally:
                if activity_result is not None:
                    collect_fdb_activity(
                        activity_rows, mac, host, adapter, "event", activity_result, details,
                        reason=activity_reason, worker_completed=worker_completed,
                    )
        await async_log_fdb_cycle(self, activity_rows)

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        """Retire missing devices only after a fully successful coordinator cycle."""
        async with self._device_lifecycle_lock:
            self.refresh_diagnostics.begin_cycle()
            self.retired_macs.clear()
            basis_only = getattr(self, "_startup_basis_only", False)
            follow_up = not basis_only and getattr(self, "_startup_needs_full_refresh", False)
            startup = getattr(self, "startup_diagnostics", None)
            if follow_up and startup is not None:
                startup.begin_follow_up()
            try:
                indexed = await self._async_collect_data()
            except BaseException:
                self.refresh_diagnostics.finish_cycle("failed")
                self._missing_devices.reset()
                self.refresh_diagnostics.set_cleanup({"result": "scan_failed", "pending": {}})
                if follow_up and startup is not None:
                    startup.end_follow_up("failed")
                raise
            if basis_only:
                # A partial scan must not count towards automatic retirement.
                self.refresh_diagnostics.mark_cycle("publish")
                self._publish_connection_views(indexed)
                self.refresh_diagnostics.finish_cycle("startup_basis")
                return indexed
            try:
                self.refresh_diagnostics.mark_cycle("device_cleanup")
                if startup is not None:
                    startup.mark_refresh("device_cleanup")
                await async_cleanup_missing_devices(self, indexed)
            except Exception:
                # A failed cleanup must not prevent normal network monitoring.
                self.refresh_diagnostics.set_cleanup({"result": "cleanup_failed",
                                                      "pending": dict(self._missing_devices.counts)})
                _LOGGER.exception("Automatic device cleanup failed; will retry")
            self.refresh_diagnostics.mark_cycle("publish")
            if getattr(self, "_priority_icmp_pending", False):
                self._apply_device_status(indexed)
                self._priority_icmp_pending = False
            self._publish_connection_views(indexed)
            self.refresh_diagnostics.finish_cycle("success")
            if follow_up:
                self._startup_needs_full_refresh = False
                if startup is not None:
                    startup.end_follow_up("completed")
            # Config-entry-owned tasks run after the successful host snapshot
            # has been returned to DataUpdateCoordinator. They never await slow
            # network reads while holding the host lifecycle lock.
            self._schedule_optional_refreshes(indexed)
            return indexed

    def _schedule_optional_refreshes(self, hosts):
        """One task per source group; due checks use actual attempt times."""
        now = monotonic()
        options = self.entry.options
        def due(last, interval):
            return not last or now - last >= interval
        repeater = options.get("repeater_wlan_diagnostics", {})
        diag_enabled = isinstance(repeater, dict) and all(
            repeater.get(k) for k in ("host", "username", "password", "target_mac"))
        raw_enabled = bool(options.get("repeaters"))
        # Start the periodic SNMP source only after a full host scan. The
        # shared clock deduplicates registration and controls subsequent ticks.
        self.snmp_dispatch.register_periodic("topology", 300, self._async_periodic_snmp, immediate=True)
        jobs = [
            ("wlan", due(self._wlan_last_attempt, 300), self._async_optional_wlan),
            ("repeater", (diag_enabled and due(self._repeater_diag_last_attempt, 300))
                or (raw_enabled and due(self._repeater_raw_last_attempt, 300)),
                self._async_optional_repeaters),
            ("tplink", self._tplink_last_attempt is None or now-self._tplink_last_attempt >= 900,
                self._async_optional_tplink),
        ]
        for name, needed, worker in jobs:
            task = self._optional_tasks.get(name)
            if not needed or (task is not None and not task.done()):
                continue
            snapshot = {mac: dict(host) for mac, host in hosts.items()}
            self._optional_tasks[name] = self.entry.async_create_background_task(
                self.hass, self._async_run_optional(name, worker, snapshot),
                f"{DOMAIN}_optional_{name}", eager_start=False,
            )

    async def _async_run_optional(self, name, worker, hosts):
        async with self._optional_slots:
            self.refresh_diagnostics.optional_begin(name)
            try:
                result = await worker(hosts)
            except asyncio.CancelledError:
                self.refresh_diagnostics.optional_finish(name, "cancelled")
                raise
            except Exception:
                self.refresh_diagnostics.optional_finish(name, "failed")
                _LOGGER.exception("Optional refresh failed: %s", name)
            else:
                self.refresh_diagnostics.optional_finish(name, result or "completed")

    async def _async_optional_wlan(self, hosts):
        self._wlan_last_attempt = monotonic()
        self.refresh_diagnostics.attempt("wlan")
        try:
            wlan = await self.hass.async_add_executor_job(
                fetch_wlan_devices, self.client.host, self.client.username,
                self.client.password, self.client.timeout)
            stamp = datetime.now(timezone.utc).isoformat()
            async with self._device_lifecycle_lock:
                # Match MACs against the latest successfully published host list.
                if not self.last_update_success:
                    self.refresh_diagnostics.finish("wlan", result="discarded")
                    return "discarded"
                self._wlan_observations = {mac: row for mac, row in wlan.items()
                                           if mac in (self.data or {})}
                self._wlan_observed_at = stamp
            self.refresh_diagnostics.finish("wlan", result="success" if wlan else "no_observations",
                                            observed_at=stamp)
        except Exception:
            self.refresh_diagnostics.finish("wlan", result="failed")
            _LOGGER.debug("Optional WLAN device list unavailable", exc_info=True)
            return "failed"

    async def _async_optional_repeaters(self, hosts):
        # Keep calls to the repeaters serial; neither blocks the host scan.
        config = dict(self.entry.options.get("repeater_wlan_diagnostics", {}))
        configs = dict(self.entry.options.get("repeaters", {}))
        await self.repeater_auth.async_sync(self.entry.options)
        failed = False
        now = monotonic()
        if all(config.get(k) for k in ("host", "username", "password", "target_mac")):
            if not self._repeater_diag_last_attempt or now-self._repeater_diag_last_attempt >= 300:
                self._repeater_diag_last_attempt = now
                if self.repeater_auth.blocked(config):
                    failed = True
                else:
                    try:
                        values = await self.hass.async_add_executor_job(
                            fetch_repeater_wlan_diagnostics, config["host"], config["username"],
                            config["password"], config["target_mac"], self.client.timeout)
                        stamp = datetime.now(timezone.utc).isoformat()
                        async with self._device_lifecycle_lock:
                            if (self.last_update_success and config == self.entry.options.get("repeater_wlan_diagnostics", {})
                                    and config["target_mac"] in (self.data or {})):
                                self._repeater_diag_values = values
                                self._repeater_diag_observed_at = stamp
                    except (FritzAuthorizationError, FritzSecurityError):
                        failed = True
                        await self.repeater_auth.async_block(config, self.entry.options)
                    except Exception:
                        failed = True
                        _LOGGER.debug("Optional repeater WLAN diagnostics unavailable", exc_info=True)
        if configs and (not self._repeater_raw_last_attempt or now-self._repeater_raw_last_attempt >= 300):
            self._repeater_raw_last_attempt = now
            for host, settings in configs.items():
                if not isinstance(settings, dict) or not settings.get("enabled", True):
                    continue
                if not all(settings.get(k) for k in ("host", "username", "password")):
                    continue
                if self.repeater_auth.blocked(settings):
                    failed = True
                    continue
                try:
                    snapshot = await self.hass.async_add_executor_job(
                        fetch_repeater_raw, settings["host"], settings["username"],
                        settings["password"], self.client.timeout)
                    stamp = snapshot.get("observed_at") or datetime.now(timezone.utc).isoformat()
                    async with self._device_lifecycle_lock:
                        if (not self.last_update_success
                                or settings != self.entry.options.get("repeaters", {}).get(host)):
                            continue
                        self.repeater_raw_store.update(host, snapshot)
                        current = self.data or {}
                        self._repeater_client_values = {
                            key: {mac: row for mac, row in clients.items() if mac in current}
                            for key, clients in self.repeater_raw_store.client_values().items()
                        }
                        self._repeater_diag_observed_at = stamp
                except (FritzAuthorizationError, FritzSecurityError):
                    failed = True
                    await self.repeater_auth.async_block(settings, self.entry.options)
                except Exception:
                    failed = True
                    _LOGGER.debug("Repeater raw snapshot unavailable for %s", host, exc_info=True)
        return "partial" if failed else "completed"

    async def _async_optional_tplink(self, hosts):
        self._tplink_last_attempt = monotonic()
        self.refresh_diagnostics.attempt("tplink")
        try:
            identities = await async_discover_tplink(self.hass)
            stamp = datetime.now(timezone.utc).isoformat()
            async with self._device_lifecycle_lock:
                if not self.last_update_success:
                    self.refresh_diagnostics.finish("tplink", result="discarded")
                    return "discarded"
                self._tplink_identities = {item.mac.upper(): item for item in identities
                                           if item.mac.upper() in (self.data or {})}
            self.refresh_diagnostics.finish("tplink", result="success" if identities else "no_observations",
                                            observed_at=stamp)
        except Exception:
            self.refresh_diagnostics.finish("tplink", result="failed")
            _LOGGER.debug("Optional TP-Link discovery failed", exc_info=True)
            return "failed"

    async def _async_periodic_snmp(self):
        if not self.last_update_success or not self.entry.options.get("snmp_devices"):
            return
        current = {mac: dict(host) for mac, host in (self.data or {}).items()}
        self.refresh_diagnostics.optional_begin("snmp_topology")
        try:
            await self._async_refresh_snmp_topology(current, detached=True)
        except asyncio.CancelledError:
            self.refresh_diagnostics.optional_finish("snmp_topology", "cancelled")
            raise
        except Exception:
            self.refresh_diagnostics.optional_finish("snmp_topology", "failed")
            _LOGGER.exception("Periodic SNMP topology refresh failed")
            raise
        else:
            self.refresh_diagnostics.optional_finish("snmp_topology", "completed")

    async def _async_collect_data(self) -> dict[str, dict[str, Any]]:
        """Fetch hosts in the executor and index them by stable MAC address."""
        basis_only = getattr(self, "_startup_basis_only", False)
        # Do not generate presence-transition events from a provisional snapshot.
        previous = None if getattr(self, "_startup_needs_full_refresh", False) else self.data
        startup = getattr(self, "startup_diagnostics", None)
        def mark(name):
            self.refresh_diagnostics.mark_cycle(name)
            if startup is not None:
                startup.mark_refresh(name)
        mark("tr064")
        self.refresh_diagnostics.attempt("tr064")
        self.refresh_diagnostics.set_tr064_phases({})
        try:
            hosts = await self.hass.async_add_executor_job(self.client.get_hosts)
            self.refresh_diagnostics.finish("tr064")
        except FritzBoxAuthenticationError as err:
            self.refresh_diagnostics.finish("tr064", result="failed")
            _LOGGER.error("Authentication with the configured FRITZ!Box was rejected")
            raise ConfigEntryAuthFailed(
                "FRITZ!Box authentication failed; check the configured credentials"
            ) from err
        except FritzBoxConnectionError as err:
            self.refresh_diagnostics.finish("tr064", result="failed")
            _LOGGER.warning("Could not retrieve the FRITZ!Box host list: %s", err)
            raise UpdateFailed("Could not retrieve the FRITZ!Box host list") from err
        except Exception as err:
            self.refresh_diagnostics.finish("tr064", result="failed")
            _LOGGER.exception("Unexpected error while retrieving FRITZ!Box hosts")
            raise UpdateFailed("Unexpected error while retrieving FRITZ!Box hosts") from err
        finally:
            self.refresh_diagnostics.set_tr064_phases(self.client.last_host_scan_phases)

        for host in hosts:
            _LOGGER.debug(
                "TR-064 host before indexing: router=%s MAC=%s IP=%s name=%r active=%s interface=%s",
                self.client.host, host.get("mac"), host.get("ip_address"),
                host.get("name"), host.get("active"), host.get("interface_type"),
            )
        indexed = {host["mac"]: host for host in hosts}
        tr064_observed_at = datetime.now(timezone.utc).isoformat()
        tr064_observed_monotonic = monotonic()
        for host in indexed.values():
            host["tr064_observed_at"] = tr064_observed_at
            host["tr064_observed_monotonic"] = tr064_observed_monotonic
        # Guard priority results against a newer raw host list, even while
        # slow enrichment is still in progress. Never publish this list early.
        self._priority_scan_hosts = indexed
        repeater_config = self.entry.options.get("repeater_wlan_diagnostics", {})
        previous_fdb = {switch: list(rows) for switch, rows in self.fdb_observations.items()}
        mesh_nodes = {node["mac"]: node for node in self.mesh_topology.get("nodes", [])}
        for mac, host in indexed.items():
            canonical = self.mesh_topology.get("aliases", {}).get(mac, mac)
            node = mesh_nodes.get(canonical)
            if node:
                host["mesh_role"] = node.get("mesh_role")
                host["mesh_node_uid"] = node.get("uid")
                host["mesh_identity_mac"] = canonical
                if str(node.get("mesh_role") or "").lower() == "slave":
                    host["device_manufacturer"] = "AVM"

        # Resolve optional names against the current MAC/IP ownership snapshot.
        mark("dns_and_discovery")
        await self._dns_resolver.async_enrich(self.hass, indexed)
        for mac, host in indexed.items():
            indexed[mac] = await self._discovery.async_enrich(host)
        mark("registry_enrichment")
        registry_data = read_registry(self.hass)
        registry_projection_changed = False
        for mac, host in indexed.items():
            host.pop("ha_registry", None)
            if observation := registry_data.get(normalize_mac(mac)):
                host["ha_registry"] = observation
            identity = self._tplink_identities.get(mac.upper())
            identification = self.device_identifications.get(mac)
            observed_identity = enrich_tplink_host(host, identity, identification)
            if observed_identity is not None and observed_identity != identification:
                # Restore the same verified MAC-keyed classification on startup,
                # before Easy Smart background discovery has completed.
                self.device_identifications[mac] = observed_identity
                identification = observed_identity
                registry_projection_changed = True
            if host.get("detected_device_type_source") == "tplink_easy_smart_discovery":
                self._update_identified_device_registry(mac, host)
            if identification:
                host.update(identification)
            if self._refresh_registry_software(mac, host, identification, host.get("ha_registry")):
                registry_projection_changed = True
            host.update(classify_device(host))
            if identification and host.get("device_type_source") == "snmp_sys_object_id":
                host["device_type_confidence"] = identification["device_type_confidence"]
            host.update(lookup_mac_vendor(host.get('mac')))
            if self._refresh_registry_identity(mac, host, host.get("ha_registry")):
                registry_projection_changed = True
        if registry_projection_changed:
            await self._async_save_identifications()
        _LOGGER.info("FRITZ!Box host scan completed: %d device(s) found", len(indexed))
        for host in indexed.values():
            _LOGGER.debug(
                "FRITZ!Box device: MAC=%s name=%r IP=%s active=%s interface=%s",
                host["mac"],
                host["name"],
                host["ip_address"],
                host["active"],
                host["interface_type"],
            )
        resolve_host_interfaces(indexed, self.mesh_topology, self._mesh_wlan_observed_at)
        configured = self.entry.options.get("snmp_devices", {})
        if not basis_only:
            mark("live_port")
            try:
                self._port_status_monitor.reconcile(
                    indexed, self.discovery_results, self.fdb_observations)
                await self._port_status_monitor.async_update(
                    indexed, configured if isinstance(configured, dict) else {}, self._port_selected(),
                    dispatch=self.snmp_dispatch,
                    current_settings=lambda mac: self.entry.options.get("snmp_devices", {}).get(mac))
            except Exception:
                _LOGGER.debug("Optional switch port status diagnostics unavailable", exc_info=True)
        self._apply_device_status(indexed)
        if not basis_only:
            mark("icmp")
            selected = self._icmp_probe_selected(indexed)
            if selected:
                try:
                    responses = await self._icmp_discovery.async_discover(self.hass, indexed, selected)
                    for mac, response in responses.items():
                        self._device_status.record_icmp(mac, response)
                except Exception:
                    _LOGGER.debug("Optional ICMP discovery unavailable", exc_info=True)
        self._apply_device_status(indexed)
        # Detect resolved presence changes, not just AVM's delayed Active flag.
        # One cycle owns all event refreshes and publishes only the final snapshot.
        mark("mesh_and_event_preparation")
        configured = configured if isinstance(configured, dict) else {}
        previous_paths = {switch: [*rows, *self.fdb_observations.get(switch, [])]
                          for switch, rows in previous_fdb.items()}
        for switch, rows in self.fdb_observations.items():
            previous_paths.setdefault(switch, rows)
        self._topology_refresh.record(previous, indexed, previous_paths, configured, monotonic())
        # Regular mesh refresh plus bounded retries for returning hosts.
        now_mesh = monotonic()
        self._mesh_refresh_pending = pending_mesh_refresh(
            previous, indexed, self._mesh_refresh_pending, now_mesh
        )
        if mesh_refresh_due(self._mesh_last_attempt, now_mesh,
                            self._mesh_refresh_pending or self._topology_refresh.mesh):
            self._mesh_last_attempt = now_mesh
            self.refresh_diagnostics.attempt("mesh")
            try:
                payload = await self.hass.async_add_executor_job(
                    fetch_mesh, self.client.host, self.client.username,
                    self.client.password, self.client.timeout,
                )
                parsed_mesh = parse_mesh(payload, indexed)
                self._mesh_wlan_details = extract_mesh_wlan_details(
                    payload, parsed_mesh.get("aliases", {})
                )
                self.mesh_topology = parsed_mesh
                self._mesh_refresh_pending = resolve_mesh_refresh(
                    self._mesh_refresh_pending, parsed_mesh
                )
                self._mesh_wlan_observed_at = datetime.now(timezone.utc).isoformat()
                self._topology_refresh.resolve_mesh(parsed_mesh)
                self.refresh_diagnostics.finish("mesh")
            except Exception as err:
                self.refresh_diagnostics.finish("mesh", result="failed")
                _LOGGER.warning("AVM Mesh refresh failed; retaining previous data: %s", err)
        # Refresh host mesh metadata from the final snapshot before deriving details.
        mesh_nodes = {node["mac"]: node for node in self.mesh_topology.get("nodes", [])}
        for mac, host in indexed.items():
            canonical = self.mesh_topology.get("aliases", {}).get(mac, mac)
            node = mesh_nodes.get(canonical)
            for key in ("mesh_role", "mesh_node_uid", "mesh_identity_mac"):
                host.pop(key, None)
            if node:
                host["mesh_role"] = node.get("mesh_role")
                host["mesh_node_uid"] = node.get("uid")
                host["mesh_identity_mac"] = canonical
                if str(node.get("mesh_role") or "").lower() == "slave":
                    host["device_manufacturer"] = "AVM"
            host.update(classify_device(host))
            identification = self.device_identifications.get(mac)
            if identification and host.get("device_type_source") == "snmp_sys_object_id":
                host["device_type_confidence"] = identification["device_type_confidence"]
        resolve_host_interfaces(indexed, self.mesh_topology, self._mesh_wlan_observed_at)
        if not basis_only:
            mark("event_switches")
            await self._async_refresh_event_switches(indexed, configured)
        self._apply_device_status(indexed)
        if basis_only:
            # TR-064 may say inactive for a reachable device. Until the selected
            # independent probes run, publish unknown rather than a false offline.
            selected = (self._icmp_selected(indexed) | self._port_selected()
                        | icmp_priority_settings(self.entry.options)[0]) | {
                mac for mac, settings in configured.items()
                if isinstance(settings, dict) and settings.get("enabled", True)
            }
            for mac in selected & indexed.keys():
                host = indexed[mac]
                if host.get("status_active") is False and host.get("status_source") == "tr064":
                    host.update(status_active=None, status_source=None, status_confidence=None)
        # Publish only successfully assembled detail snapshots after enrichment.
        # These are internal observations; entity creation is intentionally separate.
        mark("device_details")
        self.device_details = {
            mac: details_from_host(host) for mac, host in indexed.items()
        }
        mesh_detail_links, lldp_detail_links = index_device_detail_links(
            self.mesh_topology.get("links", []), self.topology_observations,
        )
        for mac, details in self.device_details.items():
            add_snmp_details(details, self.discovery_results.get(mac))
            add_mesh_link_details(details, mesh_detail_links.get(mac, []))
            add_lldp_link_details(details, lldp_detail_links.get(mac, {}))
            add_wlan_details(
                details, self._wlan_observations.get(mac),
                observed_at=self._wlan_observed_at,
            )
            if isinstance(repeater_config, dict) and mac == repeater_config.get("target_mac"):
                for key, value in self._repeater_diag_values.items():
                    details.add(key, value, source="tr064_repeater_diagnostics",
                                observed_at=self._repeater_diag_observed_at)
            for repeater_host, clients in self._repeater_client_values.items():
                for key, value in clients.get(mac, {}).items():
                    details.add(
                        key, value, source=f"tr064_repeater:{repeater_host}",
                        observed_at=self.repeater_raw_store.data.get(repeater_host, {}).get("observed_at"),
                    )
            for radio in self._mesh_wlan_details.get(mac, []):
                for key, value in radio.items():
                    details.add(
                        key, value, source="avm_mesh_radio",
                        observed_at=self._mesh_wlan_observed_at,
                    )
        add_lan_port_details(
            self.device_details, self.discovery_results, self.fdb_observations, indexed
        )
        self._refresh_host_registry_names(indexed)
        return indexed
