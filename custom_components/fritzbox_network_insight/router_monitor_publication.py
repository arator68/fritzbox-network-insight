"""Passive entry-scoped Router Monitor WebSocket publication."""
from datetime import datetime, timezone
import logging

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import callback

from .const import DEFAULT_SCAN_INTERVAL, DOMAIN
from .network_center_publication import NetworkCenterHub
from .network_health_freshness import GRACE_SECONDS
from .router_monitor_view import build_router_monitor

_LOGGER = logging.getLogger(__name__)
ROUTER_MONITOR_HUB = "_fritzbox_network_insight_router_monitor_hub"


def build_snapshot(coordinator):
    """Project only the independent router coordinator, not host scans."""
    monitor = coordinator.router_monitoring
    model = getattr(coordinator.client, "router_model", None)
    if isinstance(model, str) and model.strip():
        model = model.strip()
        if not model.casefold().startswith("fritz!box"):
            model = f"FRITZ!Box {model}"
    else:
        model = coordinator.entry.title
    return {"router_monitor": build_router_monitor(
        monitor.data, entry_id=coordinator.entry.entry_id, model=model,
        observed_at=monitor.observed_at, now=datetime.now(timezone.utc),
        available=monitor.last_update_success is True,
        error_activity=monitor.dsl_error_activity,
        throughput_history=monitor.throughput_history,
        max_age_seconds=2 * DEFAULT_SCAN_INTERVAL.total_seconds() + GRACE_SECONDS,
    )}


class RouterMonitorHub(NetworkCenterHub):
    """Reuse the cached subscriber lifecycle; listen only to router metrics."""

    def add(self, coordinator):
        entry_id = coordinator.entry.entry_id
        self.remove(entry_id, notify=False)

        @callback
        def publish():
            try:
                snapshot = build_snapshot(coordinator)
            except Exception:
                _LOGGER.exception("Router Monitor snapshot publication failed")
                snapshot = {"error": "missing_data"}
            if self.snapshots.get(entry_id) != snapshot:
                self.snapshots[entry_id] = snapshot
                self._notify()

        self._listeners[entry_id] = coordinator.router_monitoring.async_add_listener(publish)
        publish()


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/subscribe_router_monitor",
    vol.Optional("entry_id"): str,
})
@callback
def ws_subscribe_router_monitor(hass, connection, msg):
    """Subscribe to the cached view without requesting a new measurement."""
    hub = hass.data[ROUTER_MONITOR_HUB]
    connection.send_result(msg["id"])
    connection.subscriptions[msg["id"]] = hub.subscribe(
        msg.get("entry_id"), lambda snapshot: connection.send_event(msg["id"], snapshot))


@callback
def async_register_router_monitor(hass, coordinator):
    hub = hass.data.get(ROUTER_MONITOR_HUB)
    if hub is None:
        hub = hass.data[ROUTER_MONITOR_HUB] = RouterMonitorHub(hass)
        websocket_api.async_register_command(hass, ws_subscribe_router_monitor)
    hub.add(coordinator)
