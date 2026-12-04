"""RMON cache scheduling and read-only snapshots, independent of dashboard clients."""
import asyncio
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight"
PKG = "_rmon_cache_test"
for name, path in ((PKG, ROOT), (PKG + ".discovery", ROOT / "discovery")):
    module = types.ModuleType(name)
    module.__path__ = [str(path)]
    sys.modules[name] = module
m = importlib.import_module(PKG + ".rmon_cache")

MAC = "00:11:22:33:44:55"
OTHER = "00:11:22:33:44:66"
PORT = 49153


class CacheTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.now = 100
        self.clock = patch.object(m, "monotonic", lambda: self.now)
        self.clock.start()
        self.addCleanup(self.clock.stop)
        self.parent = types.SimpleNamespace(
            data={MAC: {"mac": MAC, "device_type": "switch", "ip_address": "192.168.1.2"},
                  OTHER: {"mac": OTHER, "device_type": "switch", "ip_address": "192.168.1.3"}},
            entry=types.SimpleNamespace(entry_id="entry", options={"snmp_devices": {
                MAC: {"enabled": True}, OTHER: {"enabled": True}}}),
            retired_macs=set(), last_update_success=True,
            _snmp_scan_lock=asyncio.Lock(), snmp_topology_pending=Mock(return_value=False),
            refresh_diagnostics=Mock())
        self.cache = m.RmonCache(self.parent)
        self.cache.invalidate()

    def control(self, *ports):
        return {"result": "controls_observed", "history_controls": [
            {"history_index": i+1, "if_index": port, "status": 1}
            for i, port in enumerate(ports)]}

    async def test_control_then_port_round_robin_and_cache_only(self):
        self.assertEqual(self.cache.next_job(self.now), (MAC, None))
        control = self.control(PORT, PORT+1)
        history = {"result": "history_observed", "history_controls": [
            {"history_index": 1, "if_index": PORT, "points": [{"minimum_rate_mbps": 1.0}]}]}
        reads = AsyncMock(side_effect=[control, history])
        with patch.object(m, "_read_monitoring", reads):
            await self.cache.read((MAC, None))
            self.assertEqual(self.cache.next_job(self.now), (MAC, PORT))
            self.now += 60
            await self.cache.read((MAC, PORT))
            self.assertEqual(self.cache.next_job(self.now), (MAC, PORT+1))
            self.assertEqual(reads.await_count, 2)
            result = self.cache.snapshot(MAC, PORT)
            self.assertEqual(result["result"], "history_observed")
            result["history_controls"][0]["points"][0]["minimum_rate_mbps"] = 99
            self.assertEqual(self.cache.snapshot(MAC, PORT)["history_controls"][0]["points"][0]["minimum_rate_mbps"], 1.0)
            self.assertEqual(self.cache.snapshot(MAC)["cached_ports"], [PORT])
            self.assertEqual(self.cache.snapshot(MAC, PORT+2)["result"], "no_history_for_port")
            self.assertEqual(reads.await_count, 2)
            self.now += m.MAX_CACHE_AGE
            self.assertEqual(self.cache.snapshot(MAC, PORT)["result"], "waiting_for_controls")

    async def test_priority_and_startup_skip_without_network_read(self):
        read = AsyncMock()
        entry = types.SimpleNamespace(async_create_background_task=Mock())
        monitor = types.SimpleNamespace(_startup_finished=False,
            data={MAC: {"monitoring_refresh_status": "observed"}})
        with patch.object(m, "_read_monitoring", read):
            self.cache.schedule(None, entry, monitor)
            monitor._startup_finished = True
            self.parent.snmp_topology_pending.return_value = True
            self.cache.schedule(None, entry, monitor)
            await self.cache.read((MAC, None))
            self.parent.snmp_topology_pending.return_value = False
            async with self.parent._snmp_scan_lock:
                self.cache.schedule(None, entry, monitor)
                await self.cache.read((MAC, None))
            entry.async_create_background_task.assert_not_called()
            read.assert_not_awaited()
            self.assertIsNone(self.cache.last_job)

    async def test_scheduler_one_task_and_minimum_interval(self):
        tasks = []
        def create(hass, coro, name, **kwargs):
            task = asyncio.create_task(coro)
            tasks.append(task)
            return task
        entry = types.SimpleNamespace(async_create_background_task=create)
        monitor = types.SimpleNamespace(_startup_finished=True,
            data={MAC: {"monitoring_refresh_status": "observed"}})
        ports = tuple(range(PORT, PORT+10))
        history = {"result": "history_observed"}
        results = [self.control(*ports)] + [history]*10 + [self.control(*ports)] + [history]*30
        with patch.object(m, "_read_monitoring", AsyncMock(side_effect=results)) as read:
            self.cache.schedule(None, entry, monitor)
            self.cache.schedule(None, entry, monitor)
            self.assertEqual(len(tasks), 1)
            await tasks[0]
            self.assertEqual(read.await_count, 22)
            self.assertEqual(self.cache.snapshot(MAC)["cached_ports"], list(ports))
            self.assertEqual(self.cache.snapshot(OTHER)["cached_ports"], list(ports))
            self.cache.schedule(None, entry, monitor)
            self.assertEqual(len(tasks), 1)
            self.now += m.MIN_JOB_INTERVAL
            self.cache.schedule(None, entry, monitor)
            self.assertEqual(len(tasks), 1)
            self.now += m.PORT_INTERVAL - m.MIN_JOB_INTERVAL
            self.cache.schedule(None, entry, monitor)
            self.assertEqual(len(tasks), 2)
            await tasks[1]
            self.assertEqual(read.await_count, 42)
        self.cache.close()
        self.cache.schedule(None, entry, monitor)
        self.assertEqual(len(tasks), 2)

    async def test_batch_yields_to_topology_between_reads(self):
        async def sample(*args, **kwargs):
            self.assertTrue(self.parent._snmp_scan_lock.locked())
            self.parent.snmp_topology_pending.return_value = True
            return self.control(PORT)
        with patch.object(m, "_read_monitoring", AsyncMock(side_effect=sample)) as read:
            await self.cache.read_batch()
            self.assertEqual(read.await_count, 1)
            self.assertFalse(self.parent._snmp_scan_lock.locked())
            self.assertEqual(self.cache.next_job(self.now), (MAC, PORT))

    async def test_batch_reads_all_due_ports_without_shared_time_budget(self):
        self.parent.entry.options["snmp_devices"].pop(OTHER)
        self.cache.controls[MAC] = (self.now, self.control(*range(PORT, PORT+10)))
        self.cache.attempts[(MAC, None)] = self.now
        durations = []
        async def sample(*args, **kwargs):
            durations.append(kwargs["scan_timeout"])
            self.assertTrue(self.parent._snmp_scan_lock.locked())
            self.now += 3
            return {"result": "history_observed"}
        with patch.object(m, "_read_monitoring", AsyncMock(side_effect=sample)) as read:
            await self.cache.read_batch()
            self.assertEqual(read.await_count, 10)
        self.assertEqual(durations, [14]*10)
        self.assertEqual(self.now, 130)
        self.assertFalse(self.parent._snmp_scan_lock.locked())
        self.parent.refresh_diagnostics.record_snmp_activity.assert_called_with(
            "rmon_cache_batch", "cycle", result="completed",
            elapsed_seconds=30, attempted_jobs=10, completed_jobs=10)

    async def test_long_pass_does_not_repeat_already_attempted_jobs(self):
        self.parent.entry.options["snmp_devices"].pop(OTHER)
        self.cache.controls[MAC] = (self.now, self.control(PORT, PORT+1))
        self.cache.attempts[(MAC, None)] = self.now
        async def sample(*args, **kwargs):
            self.now += m.PORT_INTERVAL+1
            return {"result": "history_observed"}
        with patch.object(m, "_read_monitoring", AsyncMock(side_effect=sample)) as read:
            await self.cache.read_batch()
            self.assertEqual(read.await_count, 2)
        self.assertFalse(self.parent._snmp_scan_lock.locked())

    async def test_batch_stops_after_transport_failure(self):
        with patch.object(m, "_read_monitoring", AsyncMock(return_value={"result": "timeout"})) as read:
            await self.cache.read_batch()
            self.assertEqual(read.await_count, 1)
        self.assertEqual(self.cache.attempts[(MAC, None)], self.now)
        self.assertFalse(self.parent._snmp_scan_lock.locked())

    async def test_changed_target_and_removed_controls_invalidate_history(self):
        self.cache.controls[MAC] = (self.now, self.control(PORT))
        self.cache.history[(MAC, PORT)] = (self.now, {"result": "history_observed"})
        with patch.object(m, "_read_monitoring", AsyncMock(return_value=self.control(PORT+1))):
            await self.cache.read((MAC, None))
        self.assertNotIn((MAC, PORT), self.cache.history)
        self.cache.history[(MAC, PORT+1)] = (self.now, {"result": "history_observed"})
        self.parent.data[MAC]["ip_address"] = "192.168.1.4"
        self.assertEqual(self.cache.snapshot(MAC, PORT+1)["result"], "waiting_for_controls")
        self.assertNotIn((MAC, PORT+1), self.cache.history)
        self.parent.entry.options["snmp_devices"][MAC]["enabled"] = False
        self.assertEqual(self.cache.snapshot(MAC)["result"], "invalid_target")

    async def test_failed_history_does_not_replace_valid_cache(self):
        self.cache.controls[MAC] = (self.now, self.control(PORT))
        self.cache.history[(MAC, PORT)] = (self.now, {"result": "history_observed"})
        self.now += 60
        with patch.object(m, "_read_monitoring", AsyncMock(return_value={"result": "timeout"})):
            await self.cache.read((MAC, PORT))
        self.assertEqual(self.cache.snapshot(MAC, PORT)["cache_age_seconds"], 60)
        self.parent.refresh_diagnostics.record_snmp_activity.assert_called_once()
