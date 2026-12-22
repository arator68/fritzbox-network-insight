"""Passive Network Health publication, separate from topology and polling."""
from copy import deepcopy
from datetime import datetime, timezone
from time import monotonic
import logging
from collections.abc import Mapping

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import callback

from .const import DOMAIN
from .dns_monitor import read_dns_view
from .network_center_publication import NetworkCenterHub
from .network_center_view import build_wlan_peer_sources, select_wlan_signal
from .network_health_view import build_health_view, build_link_health
from .switch_monitoring_model import LINK_WINDOW_SECONDS, LINK_WARNING_CHANGES
from .network_health_freshness import build_freshness
from .network_health_topology import TopologyConflictCache, build_topology_health
from .network_health_rmon import build_rmon_health
from .network_health_history import collect_observations
from .network_health_history_store import HealthHistoryStore
from .rmon_cache import MAX_CACHE_AGE
from .router_device import router_mac

_LOGGER = logging.getLogger(__name__)
HEALTH_HUB = "_fritzbox_network_insight_health_hub"


def build_snapshot(coordinator, topology_cache=None, history_store=None):
    hosts = coordinator.data or {}
    scan_ok = coordinator.last_update_success is True
    signals = {}
    if scan_ok:
        peer_sources = build_wlan_peer_sources(hosts)
        for mac, host in hosts.items():
            if (host.get("status_active", host.get("active")) is True
                    and str(host.get("interface_type") or "").strip().lower()
                    in {"802.11", "wlan", "wifi", "wi-fi"}):
                wlan = coordinator.get_device_wlan_view(mac)
                signal = select_wlan_signal(wlan.get("rows", []), wlan.get("metadata", {}),
                                            hosts, coordinator.mesh_topology,
                                            peer_sources=peer_sources)
                if signal is not None:
                    signals[mac] = signal
    configured = coordinator.entry.options.get("snmp_devices", {})
    enabled = {mac for mac, settings in configured.items()
               if isinstance(settings, Mapping) and settings.get("enabled", True)} if isinstance(configured, Mapping) else set()
    monitor = getattr(coordinator, "switch_monitoring_coordinator", None)
    monitoring = (monitor.data or {}) if monitor is not None and monitor.last_update_success else {}
    health = build_health_view(
        hosts, coordinator.refresh_diagnostics.records, signals,
        router=router_mac(coordinator, coordinator.entry), scan_ok=scan_ok,
        enabled_snmp=enabled, monitoring=monitoring,
    )
    health["freshness"] = build_freshness(hosts, coordinator.refresh_diagnostics.records,
                                          enabled, datetime.now(timezone.utc))
    health["link_stability"] = build_link_health(
        hosts, monitoring, enabled, scan_ok, window_seconds=LINK_WINDOW_SECONDS,
        warning_changes=LINK_WARNING_CHANGES)
    try:
        cache = topology_cache if topology_cache is not None else TopologyConflictCache()
        health["topology_conflicts"] = cache.project(coordinator, hosts, health["freshness"], scan_ok)
    except Exception:
        # A diagnostic projection must not suppress the other health sections.
        _LOGGER.exception("Network Health topology conflict projection failed")
        health["topology_conflicts"] = build_topology_health(hosts, None, health["freshness"], scan_ok)
    try:
        health["rmon_utilization"] = build_rmon_health(
            hosts, monitoring, enabled, scan_ok, getattr(coordinator, "rmon_cache", None),
            now_mono=monotonic(), now_ms=int(datetime.now(timezone.utc).timestamp() * 1000),
            control_max_age=MAX_CACHE_AGE)
    except Exception:
        # Keep unrelated health sections available if the cache cannot be projected.
        _LOGGER.exception("Network Health RMON utilization projection failed")
        health["rmon_utilization"] = build_rmon_health(
            hosts, {}, enabled, False, None, now_mono=0, now_ms=0,
            control_max_age=MAX_CACHE_AGE)
    if getattr(coordinator, "dns_monitoring", None) is not None:
        try:
            health["dns"] = read_dns_view(coordinator)
        except Exception:
            _LOGGER.debug("DNS health projection unavailable", exc_info=True)
    if history_store is not None:
        try:
            health["history"] = history_store.observe(
                collect_observations(health, signals, hosts=hosts), datetime.now(timezone.utc))
        except Exception:
            _LOGGER.exception("Network Health history publication failed")
    return {"network_health": health}


class NetworkHealthHub(NetworkCenterHub):
    """Own independent cache and listeners; reuse tested subscription lifecycle."""

    def __init__(self, hass):
        super().__init__(hass)
        self.history_stores = {}

    async def async_remove(self, entry_id):
        self.remove(entry_id)
        store = self.history_stores.pop(entry_id, None)
        if store is not None:
            await store.async_flush()

    async def async_clear_resolved(self, entry_id):
        """Clear only the selected entry and republish its latest history."""
        store = self.history_stores.get(entry_id)
        if store is None or entry_id not in self.snapshots:
            raise KeyError(entry_id)
        try:
            return await store.async_clear_resolved()
        finally:
            # A reload during disk I/O must not overwrite a new entry snapshot.
            if self.history_stores.get(entry_id) is store:
                snapshot = self.snapshots.get(entry_id, {})
                health = snapshot.get("network_health")
                if health is not None:
                    self.snapshots[entry_id] = {**snapshot, "network_health": {
                        **health, "history": store.snapshot()}}
                    self._notify()

    def add(self, coordinator, history_store):
        entry_id = coordinator.entry.entry_id
        self.remove(entry_id, notify=False)
        self.history_stores[entry_id] = history_store
        topology_cache = TopologyConflictCache()

        @callback
        def publish():
            try:
                snapshot = deepcopy(build_snapshot(coordinator, topology_cache, history_store))
                snapshot["network_health"]["entry_id"] = entry_id
            except Exception:
                _LOGGER.exception("Network Health snapshot publication failed")
                snapshot = {"error": "missing_data"}
            if self.snapshots.get(entry_id) != snapshot:
                self.snapshots[entry_id] = snapshot
                self._notify()

        unsubscribers = [coordinator.async_add_listener(publish)]
        monitor = getattr(coordinator, "switch_monitoring_coordinator", None)
        if monitor is not None:
            unsubscribers.append(monitor.async_add_listener(publish))

        dns_monitor = getattr(coordinator, "dns_monitoring", None)
        if dns_monitor is not None:
            unsubscribers.append(dns_monitor.async_add_listener(publish))

        def unsubscribe():
            for remove in unsubscribers:
                remove()

        self._listeners[entry_id] = unsubscribe
        publish()


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/subscribe_network_health",
    vol.Optional("entry_id"): str,
})
@callback
def ws_subscribe_network_health(hass, connection, msg):
    hub = hass.data[HEALTH_HUB]
    connection.send_result(msg["id"])
    connection.subscriptions[msg["id"]] = hub.subscribe(
        msg.get("entry_id"), lambda snapshot: connection.send_event(msg["id"], snapshot))


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/clear_health_history",
    vol.Required("entry_id"): vol.All(str, vol.Length(min=1)),
})
@websocket_api.async_response
async def ws_clear_health_history(hass, connection, msg):
    """Explicit administrative action; never clear another or ambiguous entry."""
    if not connection.user.is_admin:
        connection.send_error(msg["id"], "unauthorized", "Administrator required")
        return
    hub = hass.data[HEALTH_HUB]
    try:
        removed = await hub.async_clear_resolved(msg["entry_id"])
    except KeyError:
        connection.send_error(msg["id"], "not_found", "Integration entry unavailable")
    except Exception:
        _LOGGER.exception("Could not clear Network Health history")
        connection.send_error(msg["id"], "history_storage_error", "History could not be saved")
    else:
        connection.send_result(msg["id"], {"removed": removed})


async def async_register_network_health(hass, coordinator):
    hub = hass.data.get(HEALTH_HUB)
    if hub is None:
        hub = hass.data[HEALTH_HUB] = NetworkHealthHub(hass)
        websocket_api.async_register_command(hass, ws_subscribe_network_health)
        websocket_api.async_register_command(hass, ws_clear_health_history)
    store = HealthHistoryStore(hass, coordinator.entry.entry_id)
    await store.async_load()
    hub.add(coordinator, store)
    coordinator.entry.async_on_unload(lambda: hub.remove(coordinator.entry.entry_id))
