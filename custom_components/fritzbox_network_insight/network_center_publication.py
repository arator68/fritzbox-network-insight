"""Publish one backend-built Network Center snapshot per coordinator update."""
from __future__ import annotations

import logging
from copy import deepcopy

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .discovery.vesync_map_identity import read_vesync_map_identity
from .network_center_status import read_map_status
from .network_center_view import build_network_center
from .router_device import router_mac, router_display_name

_LOGGER = logging.getLogger(__name__)
NETWORK_CENTER_HUB = "_fritzbox_network_insight_network_center_hub"


def build_snapshot(hass, coordinator):
    """Use only the existing published network data; never perform I/O."""
    hosts = coordinator.data or {}
    registry = er.async_get(hass)
    entity_ids = {
        mac: registry.async_get_entity_id(
            "sensor", DOMAIN, f"host_{mac.replace(':', '').lower()}_status")
        for mac in hosts
    }
    router = router_mac(coordinator, coordinator.entry)
    names = {router: router_display_name(coordinator, coordinator.entry, router)} if router else {}
    vesync_identity = read_vesync_map_identity(hass)
    view = build_network_center(
        hosts, coordinator.get_combined_topology_snapshot(),
        coordinator.device_details, coordinator.mesh_topology,
        entity_ids=entity_ids, router_names=names,
        wlan_views=coordinator.get_published_wlan_views(),
        vesync_identity=vesync_identity)
    if _LOGGER.isEnabledFor(logging.DEBUG):
        matched = sum(node.get("mac") in vesync_identity for node in view.get("nodes", []))
        rendered = sum(node.get("map_icon_source") == "vesync_runtime"
                       for node in view.get("nodes", []))
        _LOGGER.debug("VeSync map projection: candidates=%d matched_hosts=%d rendered=%d",
                      len(vesync_identity), matched, rendered)
    try:
        view["network_status"] = read_map_status(coordinator)
    except Exception:
        _LOGGER.debug("Network Center status projection unavailable", exc_info=True)
    return {"network_center": view}


class NetworkCenterHub:
    """One cached projection per entry, independent of subscriber count."""

    def __init__(self, hass):
        self.hass = hass
        self.snapshots = {}
        self._listeners = {}
        self._subscribers = {}

    def add(self, coordinator):
        entry_id = coordinator.entry.entry_id
        self.remove(entry_id, notify=False)

        @callback
        def publish():
            try:
                # The projection can contain references to coordinator data.
                # Freeze it before comparing or sharing with subscribers.
                snapshot = deepcopy(build_snapshot(self.hass, coordinator))
            except Exception:
                _LOGGER.exception("Network Center snapshot publication failed")
                snapshot = {"error": "missing_data"}
            if self.snapshots.get(entry_id) != snapshot:
                self.snapshots[entry_id] = snapshot
                self._notify()

        self._listeners[entry_id] = coordinator.async_add_listener(publish)
        publish()

    def remove(self, entry_id, *, notify=True):
        unsubscribe = self._listeners.pop(entry_id, None)
        if unsubscribe is not None:
            unsubscribe()
        existed = entry_id in self.snapshots
        self.snapshots.pop(entry_id, None)
        if existed and notify:
            self._notify()

    def _select(self, entry_id):
        if entry_id:
            return self.snapshots.get(entry_id, {"error": "missing_data"})
        if len(self.snapshots) == 1:
            return next(iter(self.snapshots.values()))
        return {"error": "entry_multiple" if self.snapshots else "missing_data"}

    def _send(self, token):
        requested, send, previous = self._subscribers[token]
        current = self._select(requested)
        if current == previous:
            return
        self._subscribers[token] = (requested, send, current)
        try:
            send(current)
        except Exception:
            _LOGGER.debug("Network Center subscriber disconnected")
            self._subscribers.pop(token, None)

    def _notify(self):
        for token in tuple(self._subscribers):
            if token in self._subscribers:
                self._send(token)

    def subscribe(self, entry_id, send):
        token = object()
        self._subscribers[token] = (entry_id, send, None)
        self._send(token)

        @callback
        def unsubscribe():
            self._subscribers.pop(token, None)

        return unsubscribe


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/subscribe_network_center",
    vol.Optional("entry_id"): str,
})
@callback
def ws_subscribe_network_center(hass, connection, msg):
    """Subscribe to cached publications, including across entry reloads."""
    hub = hass.data[NETWORK_CENTER_HUB]
    connection.send_result(msg["id"])
    connection.subscriptions[msg["id"]] = hub.subscribe(
        msg.get("entry_id"), lambda snapshot: connection.send_event(msg["id"], snapshot))


@callback
def async_register_network_center(hass, coordinator):
    hub = hass.data.get(NETWORK_CENTER_HUB)
    if hub is None:
        hub = hass.data[NETWORK_CENTER_HUB] = NetworkCenterHub(hass)
        websocket_api.async_register_command(hass, ws_subscribe_network_center)
    hub.add(coordinator)
