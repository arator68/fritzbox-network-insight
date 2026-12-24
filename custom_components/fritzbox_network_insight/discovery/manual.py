"""Explicit, bounded protocol discovery; never called by periodic scans."""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any

from . import DiscoveryAdapter
from .snmp_guard import async_guarded_snmp, SnmpDeferred, SnmpTargetChanged
from ..device_status import SnmpResponse

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class ManualDiscoveryResult:
    """Summary of a user-requested discovery operation."""

    requested: int
    checked: int
    status: str
    protocols: tuple[str, ...] = ()
    details: dict[str, str] | None = None
    snmp_responses: dict[str, SnmpResponse] = field(default_factory=dict)


class ManualDiscoveryRunner:
    """Execute protocol adapters only when the user presses a button."""

    def __init__(self, adapters: tuple[DiscoveryAdapter, ...] = (), *,
                 snmp_coordinator=None, snmp_devices=None) -> None:
        self._adapters = adapters
        self._lock = asyncio.Lock()
        self._snmp_coordinator = snmp_coordinator
        self._snmp_devices = snmp_devices or {}

    async def async_run(
        self, hosts: dict[str, dict[str, Any]], mac: str | None = None
    ) -> ManualDiscoveryResult:
        """Probe only selected known hosts, with bounded concurrency and time."""
        targets = (
            [hosts[mac]] if mac is not None and mac in hosts
            else list(hosts.values()) if mac is None
            else []
        )
        if not targets:
            return ManualDiscoveryResult(0, 0, "no_targets")
        if not self._adapters:
            return ManualDiscoveryResult(len(targets), 0, "no_adapters_configured")

        async with self._lock:
            semaphore = asyncio.Semaphore(3)
            snmp_responses: dict[str, SnmpResponse] = {}
            deferred = set()

            async def _check(host: dict[str, Any]) -> set[str]:
                found: set[str] = set()
                async with semaphore:
                    for adapter in self._adapters:
                        try:
                            if adapter.name == "snmp" and self._snmp_coordinator is not None:
                                key = str(host.get("mac") or "").upper()
                                settings = self._snmp_devices.get(key)
                                if not isinstance(settings, dict) or not settings.get("enabled", True):
                                    continue
                                evidence = await async_guarded_snmp(
                                    self._snmp_coordinator, key, host, settings,
                                    lambda: adapter.async_discover(host), timeout=10)
                            else:
                                evidence = await asyncio.wait_for(
                                    adapter.async_discover(host),
                                    timeout=10 if adapter.name == "snmp" else 4)
                        except (SnmpDeferred, SnmpTargetChanged) as err:
                            deferred.add(type(err))
                            continue
                        except TimeoutError:
                            if adapter.name == "snmp":
                                key = host.get("mac")
                                getattr(adapter, "results", {}).pop(key, None)
                                getattr(adapter, "responses", {}).pop(key, None)
                            continue
                        except Exception as err:
                            _LOGGER.debug("Manual discovery adapter %s failed (%s)",
                                          type(adapter).__name__, type(err).__name__)
                            continue
                        if evidence is not None and evidence.protocol:
                            found.add(evidence.protocol)
                            if evidence.protocol == "snmp":
                                key = host.get("mac")
                                response = getattr(adapter, "responses", {}).get(key)
                                if isinstance(response, SnmpResponse):
                                    snmp_responses[key] = response
                return found

            discovered = await asyncio.gather(*(_check(host) for host in targets))
            # Do not publish a partial manual scan as a complete no-response
            # result merely because an eligible SNMP probe was deferred.
            if SnmpTargetChanged in deferred:
                raise SnmpTargetChanged
            if SnmpDeferred in deferred:
                raise SnmpDeferred
        protocols = tuple(sorted(set().union(*discovered)))
        details: dict[str, str] = {}
        if mac is not None:
            for adapter in self._adapters:
                if adapter.name == "snmp":
                    details = dict(getattr(adapter, "results", {}).get(mac, {}))
        return ManualDiscoveryResult(
            len(targets), len(targets),
            "responded" if protocols else "no_response", protocols, details, snmp_responses,
        )
