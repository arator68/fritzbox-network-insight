"""Low-priority backend-only RMON cache; no work triggered by consumers."""
from __future__ import annotations

import asyncio
from copy import deepcopy
from time import monotonic

from .discovery.rmon import async_rmon_session
from .discovery.switch_monitoring import _read_monitoring, select_target
from .discovery.snmp_guard import async_guarded_snmp, SnmpDeferred, SnmpTargetChanged
from .device import normalize_mac

CONTROL_INTERVAL = 900
PORT_INTERVAL = 300
MIN_JOB_INTERVAL = 60
MAX_CACHE_AGE = 1800


class RmonCache:
    """One bounded job after normal monitoring, round-robin over observed ports."""

    def __init__(self, parent):
        self.parent = parent
        self.controls = {}
        self.history = {}
        self.attempts = {}
        self.generations = {}
        self.last_job = None
        self.task = None
        self.closed = False
        self.notify = lambda: None

    def targets(self):
        parent = self.parent
        entry = parent.entry
        configured = entry.options.get("snmp_devices", {})
        targets = {}
        for mac in configured if isinstance(configured, dict) else ():
            if mac in parent.retired_macs or (parent.data or {}).get(mac, {}).get("device_type") != "switch":
                continue
            _, ip, settings, error = select_target({entry.entry_id: parent}, entry.entry_id, mac)
            if error is None:
                targets[mac] = (str(ip), settings)
        return targets

    def invalidate(self):
        targets = self.targets()
        changed = {mac for mac, generation in self.generations.items()
                   if targets.get(mac) != generation}
        for mac in changed:
            self.controls.pop(mac, None)
        self.history = {key: value for key, value in self.history.items() if key[0] not in changed}
        self.attempts = {key: value for key, value in self.attempts.items() if key[0] not in changed}
        self.generations = targets
        return targets

    @staticmethod
    def ports(result):
        return {row["if_index"] for row in result.get("history_controls", [])
                if row.get("status") == 1 and type(row.get("if_index")) is int}

    def next_job(self, now):
        targets = self.invalidate()
        candidates = []
        for mac in targets:
            key = (mac, None)
            last = self.attempts.get(key)
            if last is None or now - last >= CONTROL_INTERVAL:
                candidates.append((last if last is not None else -1, mac, 0, key))
            control = self.controls.get(mac)
            if control is None or now - control[0] >= MAX_CACHE_AGE:
                continue
            for index in self.ports(control[1]):
                key = (mac, index)
                last = self.attempts.get(key)
                if last is None or now - last >= PORT_INTERVAL:
                    candidates.append((last if last is not None else -1, mac, index, key))
        return min(candidates)[-1] if candidates else None

    def schedule(self, hass, entry, monitoring):
        # Refresh subscribers' cache validity even on cycles without RMON I/O.
        self.notify()
        # Called by the monitoring publication, never by a browser.
        if self.closed or not monitoring._startup_finished:
            return
        if not any(row.get("monitoring_refresh_status") == "observed"
                   for row in (monitoring.data or {}).values()):
            return
        now = monotonic()
        if self.task is not None and not self.task.done():
            return
        if self.last_job is not None and now - self.last_job < MIN_JOB_INTERVAL:
            return
        if self.parent.snmp_topology_pending() or self.parent._snmp_scan_lock.locked():
            return
        key = self.next_job(now)
        if key is not None:
            self.task = entry.async_create_background_task(
                hass, self.read(key), "fritzbox_network_insight_rmon_cache", eager_start=False)

    def close(self):
        self.closed = True
        self.notify()
        if self.task is not None and not self.task.done():
            self.task.cancel()

    async def read(self, key):
        mac, index = key
        targets = self.invalidate()
        generation = targets.get(mac)
        if (self.closed or generation is None or self.parent.snmp_topology_pending()
                or self.parent._snmp_scan_lock.locked()):
            return
        ip, settings = generation
        host = dict(self.parent.data[mac])
        self.last_job = monotonic()
        async def session(engine, user, target):
            return await async_rmon_session(engine, user, target,
                                            if_index=index, controls_only=index is None)

        async def operation():
            return await asyncio.to_thread(lambda: asyncio.run(
                _read_monitoring(ip, settings, session_reader=session,
                                 scan_timeout=12 if index is None else 14)))

        try:
            result = await async_guarded_snmp(self.parent, mac, host, settings, operation)
        except (SnmpDeferred, SnmpTargetChanged):
            return
        except Exception:
            result = {"result": "snmp_error"}
        if self.closed or self.invalidate().get(mac) != generation:
            return
        now = monotonic()
        self.attempts[key] = now
        status = result.get("result")
        if index is None and status == "controls_observed":
            self.controls[mac] = (now, deepcopy(result))
            ports = self.ports(result)
            for old in list(self.history):
                if old[0] == mac and old[1] not in ports:
                    self.history.pop(old)
                    self.attempts.pop(old, None)
        elif index is not None:
            if status == "history_observed":
                self.history[key] = (now, deepcopy(result))
            elif status in {"no_history_for_port", "no_valid_history_controls"}:
                self.history.pop(key, None)
        self.parent.refresh_diagnostics.record_snmp_activity(
            "rmon_cache", mac, result=status, if_index=index,
            cached_ports=sum(k[0] == mac for k in self.history))
        self.notify()

    def snapshot(self, requested_mac, if_index=None):
        """Read cache only. Never return expired or changed-target data."""
        mac = normalize_mac(requested_mac)
        if self.closed or mac not in self.invalidate():
            return {"result": "invalid_target"}
        now = monotonic()
        control = self.controls.get(mac)
        if control is None or now - control[0] >= MAX_CACHE_AGE:
            return {"result": "waiting_for_controls", "mac": mac}
        ports = self.ports(control[1])
        if if_index is None:
            return {"result": "controls_observed", "mac": mac,
                    "controls": deepcopy(control[1]),
                    "cached_ports": sorted(index for index in ports
                        if (row := self.history.get((mac, index))) is not None
                        and now - row[0] < MAX_CACHE_AGE)}
        if if_index not in ports:
            return {"result": "no_history_for_port", "mac": mac, "if_index": if_index}
        row = self.history.get((mac, if_index))
        if row is None or now - row[0] >= MAX_CACHE_AGE:
            return {"result": "waiting_for_history", "mac": mac, "if_index": if_index}
        return {"mac": mac, "if_index": if_index, **deepcopy(row[1]),
                "cache_age_seconds": round(now - row[0], 1)}
