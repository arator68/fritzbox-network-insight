"""Independent periodic TR-064 router measurements.

The host list and presence resolver must not wait for WAN statistics.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from time import monotonic

from fritzconnection.core.exceptions import FritzAuthorizationError, FritzSecurityError
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import DEFAULT_SCAN_INTERVAL, DOMAIN
from .router_error_history import RouterErrorHistory
from .router_monitor_view import throughput_mbps
from .router_throughput_history import RouterThroughputHistory

_LOGGER = logging.getLogger(__name__)


class RouterMetricsCoordinator(DataUpdateCoordinator):
    """Refresh router measurements without blocking the host coordinator."""

    def __init__(self, hass, entry, parent):
        super().__init__(hass, _LOGGER, config_entry=entry,
                         name=f"{DOMAIN}_router_metrics_{entry.entry_id}",
                         update_interval=DEFAULT_SCAN_INTERVAL)
        self.parent = parent
        self.observed_at = None
        self.wan_status_observed_at = None
        self.wan_rates_observed_at = None
        self._dsl_error_history = RouterErrorHistory(
            max_gap_seconds=2.5 * DEFAULT_SCAN_INTERVAL.total_seconds())
        self.dsl_error_activity = {}
        self._throughput_history = RouterThroughputHistory(
            max_gap_seconds=2.5 * DEFAULT_SCAN_INTERVAL.total_seconds())
        self.throughput_history = {}

    async def _async_update_data(self):
        # Share the existing limit for concurrent optional reads; never take
        # the parent lifecycle lock or the host-list session lock.
        async with self.parent._optional_slots:
            diagnostics = self.parent.refresh_diagnostics
            diagnostics.optional_begin("router_metrics")
            try:
                result = await self.hass.async_add_executor_job(
                    self.parent.client.get_router_metrics)
            except asyncio.CancelledError:
                diagnostics.optional_finish("router_metrics", "cancelled")
                raise
            except (FritzAuthorizationError, FritzSecurityError) as err:
                self.parent.client.router_metrics = {}
                self.observed_at = None
                self.wan_status_observed_at = None
                self.wan_rates_observed_at = None
                self._dsl_error_history.clear()
                self.dsl_error_activity = {}
                self._throughput_history.interrupt()
                self.throughput_history = {}
                diagnostics.optional_finish("router_metrics", "failed")
                raise ConfigEntryAuthFailed("FRITZ!Box rejected router monitoring credentials") from err
            except Exception:
                self.parent.client.router_metrics = {}
                self.observed_at = None
                self.wan_status_observed_at = None
                self.wan_rates_observed_at = None
                self._dsl_error_history.clear()
                self.dsl_error_activity = {}
                self._throughput_history.interrupt()
                self.throughput_history = {}
                diagnostics.optional_finish("router_metrics", "failed")
                _LOGGER.debug("Could not read optional TR-064 router metrics", exc_info=True)
                return {}
            # Publish on the event loop, not in an executor that may finish
            # after an entry has been unloaded. Retain the identity metadata
            # interface for the parent while entities read this coordinator.
            self.parent.client.router_metrics = dict(result)
            self.observed_at = datetime.now(timezone.utc) if result else None
            self.wan_status_observed_at = (self.observed_at if "wan_connection_status" in result else None)
            self.wan_rates_observed_at = (self.observed_at if {"download_rate", "upload_rate"} & result.keys() else None)
            sample_time = monotonic()
            self.dsl_error_activity = self._dsl_error_history.observe(result, sample_time)
            if result:
                self.throughput_history = self._throughput_history.observe(
                    {direction: throughput_mbps(result.get(f"{direction}_rate"))
                     for direction in ("download", "upload")},
                    observed_at=self.observed_at, monotonic_at=sample_time,
                    device_uptime=result.get("device_uptime"),
                )
            else:
                self._throughput_history.interrupt()
                self.throughput_history = {}
            diagnostics.optional_finish("router_metrics", "completed" if result else "no_observations")
            return result


def async_start_router_monitoring(hass, entry, parent, on_metrics):
    """Subscribe before requesting the initial background refresh."""
    coordinator = parent.router_monitoring
    entry.async_on_unload(coordinator.async_add_listener(on_metrics))
    entry.async_create_background_task(
        hass, coordinator.async_request_refresh(),
        f"{DOMAIN}_router_metrics_initial", eager_start=False,
    )
