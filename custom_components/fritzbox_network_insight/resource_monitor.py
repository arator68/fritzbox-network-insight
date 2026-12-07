"""Optional low-priority resource monitoring using the existing SNMP dispatcher."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from time import monotonic

from .discovery.resource_diagnostics import SCAN_TIMEOUT, async_resource_session
from .discovery.resource_monitoring_model import bounded_plan, standard_plan, vendor_plan
from .discovery.resource_monitoring_reader import DIRECT_TIMEOUT, async_direct_resource_session
from .discovery.switch_monitoring import _read_monitoring, select_target
from .snmp_scheduler import Job, Kind, Status

INTERVAL = 300
REDISCOVERY_INTERVAL = 1800
MAX_SAMPLE_AGE = 660
QUEUE_LIMIT = 120


@dataclass(eq=False)
class Target:
    ip: object
    settings: dict = field(repr=False)
    plan: tuple | None = None
    discovered_at: float | None = None


class ResourceMonitor:
    """Runtime-only capabilities, tied to the exact current MAC/IP/configuration."""

    def __init__(self, parent, *, clock=monotonic):
        self.parent = parent
        self.clock = clock
        self.targets = {}
        self.samples = {}
        self.sample_times = {}

    def target(self, mac):
        host = (self.parent.data or {}).get(mac, {})
        if mac in self.parent.retired_macs or host.get("device_type") != "switch":
            return None
        entry_id = self.parent.entry.entry_id
        _, ip, settings, error = select_target({entry_id: self.parent}, entry_id, mac)
        enabled = self.parent.entry.options.get("resource_devices", {})
        if error or not isinstance(enabled, dict) or enabled.get(mac) is not True:
            return None
        return ip, settings

    def sync_targets(self):
        configured = self.parent.entry.options.get("snmp_devices", {})
        targets = {mac: target for mac in (configured if isinstance(configured, dict) else {})
                   if (target := self.target(mac)) is not None}
        changed = False
        for mac, generation in tuple(self.targets.items()):
            if targets.get(mac) != (generation.ip, generation.settings):
                self.targets.pop(mac)
                self.samples.pop(mac, None)
                self.sample_times.pop(mac, None)
                changed = True
        added = False
        for mac, (ip, settings) in targets.items():
            if mac not in self.targets:
                self.targets[mac] = Target(ip, settings)
                added = True
        for mac, observed in tuple(self.sample_times.items()):
            if self.clock() - observed >= MAX_SAMPLE_AGE:
                self.samples.pop(mac, None)
                self.sample_times.pop(mac, None)
                changed = True
        return changed, added

    def current(self, mac, generation):
        return (self.targets.get(mac) is generation
                and self.target(mac) == (generation.ip, generation.settings))

    def sample(self, mac):
        generation = self.targets.get(mac)
        observed = self.sample_times.get(mac)
        if (generation is None or observed is None or not self.current(mac, generation)
                or not 0 <= self.clock() - observed < MAX_SAMPLE_AGE):
            return None
        return self.samples.get(mac)

    def snapshot(self):
        return {mac: sample for mac in self.samples
                if (sample := self.sample(mac)) is not None}

    async def _read(self, mac, generation, session, timeout):
        if not self.current(mac, generation):
            return None

        async def operation():
            return await asyncio.to_thread(lambda: asyncio.run(
                _read_monitoring(generation.ip, generation.settings,
                                 session_reader=session, scan_timeout=timeout)))

        due = self.clock()
        outcome = await self.parent.snmp_dispatch.submit(Job(
            key=(Kind.RESOURCE, mac, object()), kind=Kind.RESOURCE,
            endpoints=(str(generation.ip),), due=due, budget=timeout + 2,
            operation=operation, current=lambda: self.current(mac, generation),
            latest_start=due + QUEUE_LIMIT,
        ))
        if outcome.status != Status.SUCCESS or not self.current(mac, generation):
            return None
        return outcome.value if isinstance(outcome.value, dict) else None

    async def _discover(self, mac, generation):
        async def standard_session(engine, user, target):
            return await async_resource_session(engine, user, target, profile="standard")

        standard = await self._read(mac, generation, standard_session, SCAN_TIMEOUT)
        if standard is None or standard.get("result") not in {"ok", "no_readable_values"}:
            return None
        standard_metrics = standard_plan(standard)
        categories = {"cpu" if m.kind.startswith("cpu_") else "ram" for m in standard_metrics}
        vendor_metrics = ()
        if categories != {"cpu", "ram"}:
            async def vendor_session(engine, user, target):
                return await async_resource_session(engine, user, target, profile="monitor_vendor")

            vendor = await self._read(mac, generation, vendor_session, SCAN_TIMEOUT)
            if vendor is None or vendor.get("result") not in {
                "ok", "no_readable_values", "no_matching_provider"
            }:
                # A failed vendor lookup does not erase available standard values.
                # A missing category is retried at the next regular cycle.
                return bounded_plan(standard_metrics, ()), None
            vendor_metrics = vendor_plan(vendor, standard_metrics)
        return bounded_plan(standard_metrics, vendor_metrics), self.clock()

    async def refresh(self):
        self.sync_targets()
        for mac, generation in tuple(self.targets.items()):
            if not self.current(mac, generation):
                continue
            if (generation.plan is None or generation.discovered_at is None
                    or self.clock() - generation.discovered_at >= REDISCOVERY_INTERVAL):
                discovery = await self._discover(mac, generation)
                if not self.current(mac, generation):
                    continue
                if discovery is None:
                    self.samples.pop(mac, None)
                    self.sample_times.pop(mac, None)
                    continue
                generation.plan, generation.discovered_at = discovery
            plan = generation.plan
            if not plan:
                self.samples.pop(mac, None)
                self.sample_times.pop(mac, None)
                # A bounded-plan overflow must not become a tight retry loop.
                if generation.discovered_at is not None:
                    generation.plan = ()
                continue

            async def direct_session(engine, user, target, selected=plan):
                return await async_direct_resource_session(engine, user, target, selected)

            result = await self._read(mac, generation, direct_session, DIRECT_TIMEOUT)
            if not self.current(mac, generation):
                continue
            if result is None or result.get("result") not in {"ok", "partial"}:
                self.samples.pop(mac, None)
                self.sample_times.pop(mac, None)
                # A local deferral is not a capability change.
                if result is not None and result.get("result") == "no_readable_values":
                    generation.discovered_at = None
                continue
            if result["result"] == "partial":
                generation.discovered_at = None
            self.samples[mac] = result
            self.sample_times[mac] = self.clock()
        self.sync_targets()
        return self.snapshot()
