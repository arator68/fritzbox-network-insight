"""Entry-owned ICMP priority clock, independent of host and SNMP polling."""
from __future__ import annotations

import asyncio
import logging
from time import monotonic

from .icmp_policy import icmp_priority_settings

_LOGGER = logging.getLogger(__name__)


class PriorityIcmpMonitor:
    """One bounded, non-overlapping background loop, only when opted in."""

    def __init__(self, hass, entry, probe):
        self.hass = hass
        self.entry = entry
        self.probe = probe
        self._task = None
        self._settings = None
        self._lock = asyncio.Lock()
        self._closed = False

    async def async_configure(self):
        async with self._lock:
            if self._closed:
                return
            settings = icmp_priority_settings(self.entry.options)
            if settings == self._settings and self._task is not None and not self._task.done():
                return
            await self._stop()
            self._settings = settings
            if settings[0]:
                self._task = self.entry.async_create_background_task(
                    self.hass, self._run(settings), "fritzbox_network_insight_priority_icmp",
                    eager_start=False,
                )

    async def _stop(self):
        if self._task is not None:
            task, self._task = self._task, None
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def async_close(self):
        async with self._lock:
            self._closed = True
            await self._stop()

    async def _run(self, settings):
        devices, interval = settings
        while not self._closed and icmp_priority_settings(self.entry.options) == settings:
            started = monotonic()
            try:
                await self.probe(devices, interval)
            except asyncio.CancelledError:
                raise
            except Exception:
                _LOGGER.debug("Optional priority ICMP cycle unavailable", exc_info=True)
            # Fixed start-to-start cadence, never overlapping or catching up.
            await asyncio.sleep(max(0, interval - (monotonic() - started)))
