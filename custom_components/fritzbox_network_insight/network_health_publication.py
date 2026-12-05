"""Passive Network Health publication, separate from topology and polling."""
from copy import deepcopy
import logging
from collections.abc import Mapping

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import callback

from .const import DOMAIN
from .network_center_publication import NetworkCenterHub
from .network_center_view import _signal
from .network_health_view import build_health_view
from .router_device import router_mac

_LOGGER = logging.getLogger(__name__)
HEALTH_HUB = "_fritzbox_network_insight_health_hub"


def build_snapshot(coordinator):
    hosts = coordinator.data or {}
    scan_ok = coordinator.last_update_success is True
    signals = {}
    if scan_ok:
        for mac, host in hosts.items():
            if (host.get("status_active", host.get("active")) is True
                    and str(host.get("interface_type") or "").strip().lower()
                    in {"802.11", "wlan", "wifi", "wi-fi"}):
                signals[mac] = _signal(coordinator.get_device_wlan_view(mac).get("rows", []))
    configured = coordinator.entry.options.get("snmp_devices", {})
    enabled = {mac for mac, settings in configured.items()
               if isinstance(settings, Mapping) and settings.get("enabled", True)} if isinstance(configured, Mapping) else set()
    return {"network_health": build_health_view(
        hosts, coordinator.refresh_diagnostics.records, signals,
        router=router_mac(coordinator, coordinator.entry), scan_ok=scan_ok,
        enabled_snmp=enabled,
    )}


class NetworkHealthHub(NetworkCenterHub):
    """Own independent cache and listeners; reuse tested subscription lifecycle."""

    def add(self, coordinator):
        entry_id = coordinator.entry.entry_id
        self.remove(entry_id, notify=False)

        @callback
        def publish():
            try:
                snapshot = deepcopy(build_snapshot(coordinator))
            except Exception:
                _LOGGER.exception("Network Health snapshot publication failed")
                snapshot = {"error": "missing_data"}
            if self.snapshots.get(entry_id) != snapshot:
                self.snapshots[entry_id] = snapshot
                self._notify()

        self._listeners[entry_id] = coordinator.async_add_listener(publish)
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


@callback
def async_register_network_health(hass, coordinator):
    hub = hass.data.get(HEALTH_HUB)
    if hub is None:
        hub = hass.data[HEALTH_HUB] = NetworkHealthHub(hass)
        websocket_api.async_register_command(hass, ws_subscribe_network_health)
    hub.add(coordinator)
    coordinator.entry.async_on_unload(lambda: hub.remove(coordinator.entry.entry_id))
