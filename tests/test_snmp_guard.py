"""Manual SNMP operations use the same per-entry lock and topology priority."""
import asyncio
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight"
PKG = "_snmp_guard_test"
package = types.ModuleType(PKG)
package.__path__ = [str(ROOT)]
sys.modules[PKG] = package
guard = importlib.import_module(PKG + ".discovery.snmp_guard")
manual = importlib.import_module(PKG + ".discovery.manual")
discovery = importlib.import_module(PKG + ".discovery")
MAC = "00:11:22:33:44:55"
OTHER = "00:11:22:33:44:66"


class ManualSnmpTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.host = {"mac": MAC, "ip_address": "192.168.1.2"}
        self.settings = {"enabled": True}
        self.c = types.SimpleNamespace(
            last_update_success=True, data={MAC: dict(self.host)},
            entry=types.SimpleNamespace(options={"snmp_devices": {MAC: dict(self.settings)}}),
            snmp_topology_pending=Mock(return_value=False), _snmp_scan_lock=asyncio.Lock())

    async def probe(self, operation, **kwargs):
        return await guard.async_guarded_snmp(
            self.c, MAC, self.host, self.settings, operation, **kwargs)

    async def test_priority_and_changed_target_prevent_probe(self):
        read = AsyncMock(return_value="ok")
        self.c.snmp_topology_pending.side_effect = [False, True]
        with self.assertRaises(guard.SnmpDeferred):
            await self.probe(read)
        self.c.snmp_topology_pending.side_effect = None
        self.c.data[MAC]["ip_address"] = "192.168.1.3"
        with self.assertRaises(guard.SnmpTargetChanged):
            await self.probe(read)
        read.assert_not_awaited()
        self.assertFalse(self.c._snmp_scan_lock.locked())

    async def test_busy_slot_returns_deferred_without_read(self):
        read = AsyncMock()
        async with self.c._snmp_scan_lock:
            with patch.object(guard, "LOCK_WAIT", .01):
                with self.assertRaises(guard.SnmpDeferred):
                    await self.probe(read)
            read.assert_not_awaited()
            self.assertTrue(self.c._snmp_scan_lock.locked())

    async def test_cancelled_worker_keeps_lock_until_done(self):
        started = asyncio.Event()
        finish = asyncio.Event()
        async def read():
            started.set()
            await finish.wait()
            return "ok"
        request = asyncio.create_task(self.probe(read))
        await started.wait()
        request.cancel()
        await asyncio.sleep(0)
        self.assertTrue(self.c._snmp_scan_lock.locked())
        self.assertFalse(request.done())
        finish.set()
        with self.assertRaises(asyncio.CancelledError):
            await request
        self.assertFalse(self.c._snmp_scan_lock.locked())

    async def test_timeout_keeps_lock_until_actual_worker_finishes(self):
        started = asyncio.Event()
        finish = asyncio.Event()
        async def read():
            started.set()
            await finish.wait()
            return "ok"
        request = asyncio.create_task(self.probe(read, timeout=.01))
        await started.wait()
        await asyncio.sleep(.03)
        self.assertTrue(self.c._snmp_scan_lock.locked())
        self.assertFalse(request.done())
        finish.set()
        with self.assertRaises(TimeoutError):
            await request
        self.assertFalse(self.c._snmp_scan_lock.locked())

    async def test_changed_configuration_during_read_rejects_result(self):
        async def read():
            self.assertTrue(self.c._snmp_scan_lock.locked())
            self.c.entry.options["snmp_devices"][MAC]["enabled"] = False
            return "ok"
        with self.assertRaises(guard.SnmpTargetChanged):
            await self.probe(read)

    async def test_manual_runner_serializes_snmp_but_not_ssdp(self):
        other = {"mac": OTHER, "ip_address": "192.168.1.3"}
        self.c.data[OTHER] = other
        self.c.entry.options["snmp_devices"][OTHER] = dict(self.settings)
        reads = []
        async def snmp(host):
            self.assertTrue(self.c._snmp_scan_lock.locked())
            reads.append(host["mac"])
            await asyncio.sleep(0)
            return discovery.DiscoveryEvidence(source="snmp_v3", protocol="snmp")
        adapter = types.SimpleNamespace(name="snmp", async_discover=snmp)
        ssdp = types.SimpleNamespace(name="ssdp", async_discover=AsyncMock(return_value=None))
        runner = manual.ManualDiscoveryRunner((ssdp, adapter), snmp_coordinator=self.c,
            snmp_devices=self.c.entry.options["snmp_devices"])
        result = await runner.async_run(self.c.data)
        self.assertEqual(set(reads), {MAC, OTHER})
        self.assertEqual(result.status, "responded")
        self.assertEqual(result.protocols, ("snmp",))
        self.assertEqual(ssdp.async_discover.await_count, 2)
        self.assertFalse(self.c._snmp_scan_lock.locked())

    async def test_manual_runner_busy_not_no_response_and_disabled_no_probe(self):
        snmp = types.SimpleNamespace(name="snmp", async_discover=AsyncMock(return_value=None))
        ssdp = types.SimpleNamespace(name="ssdp", async_discover=AsyncMock(return_value=None))
        runner = manual.ManualDiscoveryRunner((ssdp, snmp), snmp_coordinator=self.c,
            snmp_devices=self.c.entry.options["snmp_devices"])
        self.c.snmp_topology_pending.return_value = True
        with self.assertRaises(guard.SnmpDeferred):
            await runner.async_run(self.c.data, MAC)
        snmp.async_discover.assert_not_awaited()
        self.c.entry.options["snmp_devices"][MAC]["enabled"] = False
        result = await runner.async_run(self.c.data, MAC)
        self.assertEqual(result.status, "no_response")
        snmp.async_discover.assert_not_awaited()
