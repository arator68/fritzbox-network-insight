"""Passive RMON subscriptions: selected port data from the central RAM cache."""
from __future__ import annotations

import logging

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import callback

from .const import DOMAIN
from .device import normalize_mac

_LOGGER = logging.getLogger(__name__)
RMON_HUB = "_fritzbox_network_insight_rmon_hub"


class RmonHub:
    """Resolve entries and share one cache projection per requested port."""

    def __init__(self):
        self.caches = {}
        self.subscribers = {}

    def add(self, entry_id, cache):
        self.remove(entry_id, notify=False)
        self.caches[entry_id] = cache
        cache.notify = self.publish
        self.publish()

    def remove(self, entry_id, *, notify=True):
        cache = self.caches.pop(entry_id, None)
        if cache is not None:
            cache.notify = lambda: None
        if notify:
            self.publish()

    def project(self, key):
        entry_id, mac, index = key
        if entry_id:
            cache = self.caches.get(entry_id)
            if cache is None or cache.closed:
                return {"result": "invalid_entry"}
        else:
            matches = [cache for cache in self.caches.values()
                       if not cache.closed and mac in cache.targets()]
            if len(matches) != 1:
                return {"result": "invalid_entry" if matches else "invalid_target"}
            cache = matches[0]
        result = cache.snapshot(mac, index)
        # Age is relative to the consumer's request; send the original
        # observation timestamp and stable payload, not a ticking counter.
        result.pop("cache_age_seconds", None)
        return result

    def publish(self):
        projected = {}
        for token, (key, send, previous) in tuple(self.subscribers.items()):
            if token not in self.subscribers:
                continue
            try:
                if key not in projected:
                    projected[key] = self.project(key)
                current = projected[key]
                if previous != current:
                    self.subscribers[token] = (key, send, current)
                    send(current)
            except Exception:
                _LOGGER.debug("RMON subscriber unavailable", exc_info=True)
                self.subscribers.pop(token, None)

    def subscribe(self, entry_id, mac, index, send):
        token = object()
        self.subscribers[token] = ((entry_id, mac, index), send, None)
        self.publish()

        @callback
        def unsubscribe():
            self.subscribers.pop(token, None)
        return unsubscribe


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/subscribe_rmon_history",
    vol.Optional("entry_id"): str,
    vol.Required("mac"): str,
    vol.Required("if_index"): vol.All(int, vol.Range(min=1, max=2147483647)),
})
@callback
def ws_subscribe_rmon(hass, connection, msg):
    mac = normalize_mac(msg["mac"])
    if mac is None:
        connection.send_error(msg["id"], "invalid_mac", "Invalid MAC address")
        return
    hub = hass.data[RMON_HUB]
    connection.send_result(msg["id"])
    connection.subscriptions[msg["id"]] = hub.subscribe(
        msg.get("entry_id"), mac, msg["if_index"],
        lambda snapshot: connection.send_event(msg["id"], snapshot))


@callback
def async_register_rmon(hass, coordinator):
    hub = hass.data.get(RMON_HUB)
    if hub is None:
        hub = hass.data[RMON_HUB] = RmonHub()
        websocket_api.async_register_command(hass, ws_subscribe_rmon)
    cache = getattr(coordinator, "rmon_cache", None)
    if cache is not None:
        hub.add(coordinator.entry.entry_id, cache)
