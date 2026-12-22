"""Independent, entry-owned DNS monitoring using HA resolver configuration."""
from __future__ import annotations

import asyncio
import logging

from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import DOMAIN
from .dns_monitor import (
    DNS_INTERVAL,
    configured_targets,
    probe_dns,
    read_resolv_conf_targets,
    unknown_observation,
)

_LOGGER = logging.getLogger(__name__)


async def async_supervisor_dns_info(hass):
    """Read the same Supervisor DNS info as 'ha dns info', without credentials.

    Core-only installations have no authoritative upstream configuration here.
    The caller may inspect HA's effective resolver configuration instead.
    """
    if "hassio" not in hass.config.components:
        return None
    # Current HA exposes a shared transport supporting both tokens and sockets.
    # Older supported versions keep the handler in hass.data.
    from homeassistant.components.hassio import handler
    if hasattr(handler, "get_supervisor_passthrough_client"):
        client = handler.get_supervisor_passthrough_client(hass)
    else:
        from homeassistant.components.hassio.const import DATA_COMPONENT
        client = hass.data[DATA_COMPONENT]
    response = await client.send_command("/dns/info", method="get", timeout=5)
    if not isinstance(response, dict) or response.get("result") != "ok":
        raise ValueError("Supervisor DNS configuration unavailable")
    return response["data"]


class DnsMonitoringCoordinator(DataUpdateCoordinator):
    """Poll independently every five minutes; no effect on host scans."""

    def __init__(self, hass, entry):
        super().__init__(hass, _LOGGER, config_entry=entry,
                         name=f"{DOMAIN}_dns_{entry.entry_id}", update_interval=DNS_INTERVAL)

    async def _async_update_data(self):
        try:
            info = await async_supervisor_dns_info(self.hass)
            if info is None:
                targets = await self.hass.async_add_executor_job(read_resolv_conf_targets)
                if not targets:
                    return {"configuration": "unavailable", "items": []}
            else:
                targets = configured_targets(info)
        except Exception:
            _LOGGER.debug("Could not read HA DNS configuration", exc_info=True)
            return {"configuration": "unknown", "items": [
                unknown_observation(row, "configuration_unknown")
                for row in (self.data or {}).get("items", ())
            ]}
        slots = asyncio.Semaphore(2)

        async def sample(target):
            if not target["can_probe"]:
                return unknown_observation(target, "unsupported")
            async with slots:
                try:
                    return {**target, **await self.hass.async_add_executor_job(probe_dns, target)}
                except Exception:
                    _LOGGER.debug("Optional DNS probe unavailable", exc_info=True)
                    return unknown_observation(target, "unknown")

        return {"configuration": "success", "items": await asyncio.gather(
            *(sample(target) for target in targets))}
