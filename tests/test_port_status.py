"""Test live IF-MIB diagnostics without Home Assistant or network access."""
import importlib.util
import importlib
import asyncio
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch, AsyncMock

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight" / "discovery"
BASE_PACKAGE = "port_status_test_package"
base_package = types.ModuleType(BASE_PACKAGE)
base_package.__path__ = [str(ROOT.parent)]
sys.modules[BASE_PACKAGE] = base_package
PACKAGE = BASE_PACKAGE + ".discovery"
package = types.ModuleType(PACKAGE)
package.__path__ = [str(ROOT)]
sys.modules[PACKAGE] = package
spec = importlib.util.spec_from_file_location(PACKAGE + ".port_status", ROOT / "port_status.py")
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)

SW = "02:00:00:00:00:01"
MAC = "02:00:00:00:00:02"
OTHER = "02:00:00:00:00:03"
NAME = "gigabitEthernet 1/0/6"


def row(mac=MAC, index=6, name=NAME):
    return {"mac": mac, "if_index": str(index), "interface_name": name,
            "connection": "reachable_via_port"}


def snapshot(rows):
    return {"fdb_status": "ok", "fdb_truncated": "false", "port_telemetry_status": "ok",
            "fdb_entries": json.dumps(rows),
            "port_telemetry": json.dumps([{"if_index": 6, "interface_name": NAME, "oper_status": "up"},
                {"if_index": 7, "interface_name": "port7", "oper_status": "up"}])}


def hosts():
    return {SW: {"mac": SW, "device_type": "switch", "ip_address": "192.168.1.2"},
            MAC: {"mac": MAC, "interface_type": "Ethernet", "active": True, "status_active": True}}


class PortStatusTests(unittest.TestCase):
    def setUp(self):
        self.monitor = module.PortStatusMonitor()
        self.hosts = hosts()
        self.config = {SW: {"enabled": True}}

    def seed(self, rows=None):
        self.monitor.record_snapshot(SW, snapshot([row()] if rows is None else rows),
                                     self.hosts, now=100, timestamp="stamp")

    def test_live_binding_and_expiration(self):
        self.seed()
        self.assertEqual(self.monitor.plan(self.hosts, self.config, 101)[SW][0][0], MAC)
        self.assertEqual(self.monitor.plan(self.hosts, self.config, 700), {})

    def test_shared_port_or_moved_mac_rejects_binding(self):
        self.seed()
        self.seed([row(), row(OTHER)])
        self.assertEqual(self.monitor.plan(self.hosts, self.config, 101), {})
        self.seed()
        self.seed([row(index=7, name="port7")])
        self.assertEqual(self.monitor.plan(self.hosts, self.config, 101)[SW][0][1].if_index, 7)

    def test_missing_fdb_keeps_bounded_historical_binding(self):
        self.seed()
        self.hosts[MAC]["interface_type"] = None
        self.seed([])
        self.assertEqual(self.monitor.plan(self.hosts, self.config, 101)[SW][0][1].monotonic_at, 100)
        self.assertEqual(self.monitor.plan(self.hosts, self.config, 700), {})

    def test_wifi_and_disabled_switch_excluded(self):
        self.seed()
        self.hosts[MAC]["interface_type"] = "802.11"
        self.assertEqual(self.monitor.plan(self.hosts, self.config, 101), {})
        self.hosts[MAC]["interface_type"] = "Ethernet"
        self.seed()
        self.assertEqual(self.monitor.plan(self.hosts, {SW: {"enabled": False}}, 101), {})

    def test_incomplete_snapshot_not_seeded(self):
        details = snapshot([row()])
        details["fdb_truncated"] = "true"
        self.monitor.record_snapshot(SW, details, self.hosts, now=100)
        self.assertEqual(self.monitor.plan(self.hosts, self.config, 101), {})

    def test_unrelated_unresolved_interface_does_not_block_valid_port(self):
        self.seed([row(), row(OTHER, index=8, name="unresolved")])
        self.assertEqual(self.monitor.plan(self.hosts, self.config, 101)[SW][0][0], MAC)

    def test_unresolved_same_bridge_port_rejects_binding(self):
        self.seed([{**row(), "bridge_port": "6"},
                   {**row(OTHER, index=8, name="unresolved"), "bridge_port": "6"}])
        self.assertEqual(self.monitor.plan(self.hosts, self.config, 101), {})

    def test_unscoped_unresolved_row_rejects_binding(self):
        self.seed([row(), {**row(OTHER), "if_index": ""}])
        self.assertEqual(self.monitor.plan(self.hosts, self.config, 101), {})

    def test_first_scan_before_endpoint_interface_is_known_is_reconciled(self):
        self.hosts[MAC]["interface_type"] = None
        self.seed()
        self.assertEqual(self.monitor.plan(self.hosts, self.config, 101), {})
        self.hosts[MAC]["interface_type"] = "Ethernet"
        with patch.object(module, "monotonic", return_value=101):
            self.monitor.reconcile(self.hosts, {}, {})
        binding = self.monitor.plan(self.hosts, self.config, 101)[SW][0][1]
        self.assertEqual(binding.monotonic_at, 100)
        self.assertTrue(binding.fresh)
        with patch.object(module, "monotonic", return_value=700):
            self.monitor.reconcile(self.hosts, {}, {})
        self.assertEqual(self.monitor.plan(self.hosts, self.config, 700), {})

    def test_restored_port_is_diagnostic_only_and_does_not_refresh_age(self):
        from datetime import datetime, timezone, timedelta
        stamp = (datetime.now(timezone.utc) - timedelta(seconds=60)).isoformat()
        details = {SW: {**snapshot([]), "last_run": stamp}}
        fdb = {SW: [{**row(), "target_mac": MAC, "observed_at": stamp}]}
        with patch.object(module, "monotonic", return_value=100):
            self.monitor.reconcile(self.hosts, details, fdb)
        binding = self.monitor.plan(self.hosts, self.config, 100)[SW][0][1]
        self.assertFalse(binding.fresh)
        self.assertAlmostEqual(binding.monotonic_at, 40, delta=2)
        self.seed()
        self.assertTrue(self.monitor.plan(self.hosts, self.config, 101)[SW][0][1].fresh)

    def test_new_discovery_timestamp_does_not_rejuvenate_old_port_measurements(self):
        from datetime import datetime, timezone, timedelta
        now = datetime.now(timezone.utc)
        old = (now - timedelta(seconds=700)).isoformat()
        new = now.isoformat()
        details = {SW: {**snapshot([]), "last_run": new, "port_telemetry_observed_at": old}}
        fdb = {SW: [{**row(), "target_mac": MAC, "observed_at": new}]}
        with patch.object(module, "monotonic", return_value=1000):
            self.monitor.reconcile(self.hosts, details, fdb)
        self.assertEqual(self.monitor.plan(self.hosts, self.config, 1000), {})

    def test_exact_ifindex_and_name_required(self):
        values = {f"{module.IF_NAME}.6": NAME, f"{module.IF_OPER_STATUS}.6": "2"}
        self.assertEqual(module.parse_readings(values, {6: NAME}), {6: "down"})
        self.assertEqual(module.parse_readings(values, {6: "wrong"}), {})
        self.assertEqual(module.parse_readings({}, {6: NAME}), {})


class PortStatusAsyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_down_is_diagnostic_only_and_failed_poll_clears_it(self):
        monitor = module.PortStatusMonitor()
        devices = hosts()
        monitor.record_snapshot(SW, snapshot([row()]), devices)
        with patch.object(module, "_read_ports", new=AsyncMock(return_value={6: "down"})):
            await monitor.async_update(devices, {SW: {}})
        reading = devices[MAC]["switch_port_observations"][0]
        self.assertEqual(reading["oper_status"], "down")
        self.assertFalse(reading["direct_link_verified"])
        self.assertTrue(devices[MAC]["active"])
        self.assertTrue(devices[MAC]["status_active"])
        with patch.object(module, "_read_ports", new=AsyncMock(return_value={})):
            await monitor.async_update(devices, {SW: {}})
        self.assertNotIn("switch_port_observations", devices[MAC])


    async def test_opt_in_uses_snapshot_up_then_down_and_does_not_retime_loss(self):
        monitor = module.PortStatusMonitor()
        devices = hosts()
        monitor.record_snapshot(SW, snapshot([row()]), devices)
        with patch.object(module, "_read_ports", new=AsyncMock(return_value={6: "down"})):
            await monitor.async_update(devices, {SW: {}}, {MAC})
            self.assertTrue(devices[MAC]["switch_port_observations"][0]["transition_armed"])
            self.assertEqual(devices[MAC]["_port_loss"]["oper_status"], "down")
            event = devices[MAC]["_port_loss"]["loss_monotonic"]
            await monitor.async_update(devices, {SW: {}}, {MAC})
            self.assertEqual(devices[MAC]["_port_loss"]["loss_monotonic"], event)
            await monitor.async_update(devices, {SW: {}}, set())
            self.assertNotIn("_port_loss", devices[MAC])

    async def test_old_snapshot_cannot_arm_first_down(self):
        monitor = module.PortStatusMonitor()
        devices = hosts()
        monitor.record_snapshot(SW, snapshot([row()]), devices, now=100)
        with patch.object(module, "monotonic", return_value=280), patch.object(
            module, "_read_ports", new=AsyncMock(return_value={6: "down"})
        ):
            await monitor.async_update(devices, {SW: {}}, {MAC})
        self.assertNotIn("_port_loss", devices[MAC])
        self.assertFalse(devices[MAC]["switch_port_observations"][0]["transition_armed"])

    async def test_snapshot_is_not_replayed_after_failed_poll(self):
        monitor = module.PortStatusMonitor()
        devices = hosts()
        monitor.record_snapshot(SW, snapshot([row()]), devices, now=100)
        with patch.object(module, "monotonic", return_value=110), patch.object(
            module, "_read_ports", new=AsyncMock(return_value={})
        ):
            await monitor.async_update(devices, {SW: {}}, {MAC})
        with patch.object(module, "monotonic", return_value=120), patch.object(
            module, "_read_ports", new=AsyncMock(return_value={6: "down"})
        ):
            await monitor.async_update(devices, {SW: {}}, {MAC})
        self.assertNotIn("_port_loss", devices[MAC])

    async def test_new_snapshot_can_arm_after_failed_poll(self):
        monitor = module.PortStatusMonitor()
        devices = hosts()
        monitor.record_snapshot(SW, snapshot([row()]), devices, now=100)
        with patch.object(module, "monotonic", return_value=110), patch.object(
            module, "_read_ports", new=AsyncMock(return_value={})
        ):
            await monitor.async_update(devices, {SW: {}}, {MAC})
        monitor.record_snapshot(SW, snapshot([row()]), devices, now=115)
        with patch.object(module, "monotonic", return_value=120), patch.object(
            module, "_read_ports", new=AsyncMock(return_value={6: "down"})
        ):
            await monitor.async_update(devices, {SW: {}}, {MAC})
        self.assertEqual(devices[MAC]["_port_loss"]["oper_status"], "down")

    async def test_ambiguous_switch_paths_cannot_arm_from_snapshot(self):
        monitor = module.PortStatusMonitor()
        devices = hosts()
        devices[OTHER] = {"mac": OTHER, "device_type": "switch", "ip_address": "192.168.1.3"}
        for switch in (SW, OTHER):
            monitor.record_snapshot(switch, snapshot([row()]), devices, now=100)
        with patch.object(module, "monotonic", return_value=110), patch.object(
            module, "_read_ports", new=AsyncMock(return_value={6: "down"})
        ):
            await monitor.async_update(devices, {SW: {}, OTHER: {}}, {MAC})
        self.assertNotIn("_port_loss", devices[MAC])
        self.assertTrue(all(not row["transition_armed"] for row in devices[MAC]["switch_port_observations"]))

    async def test_up_starts_bounded_recovery(self):
        monitor = module.PortStatusMonitor()
        devices = hosts()
        monitor.record_snapshot(SW, snapshot([row()]), devices)
        for status in ("up", "down", "up"):
            with patch.object(module, "_read_ports", new=AsyncMock(return_value={6: status})):
                await monitor.async_update(devices, {SW: {}}, {MAC})
                if "_port_loss" in devices[MAC]:
                    self.assertEqual(devices[MAC]["_port_loss"]["oper_status"], status)
        self.assertEqual(devices[MAC]["_port_loss"]["oper_status"], "up")


    async def test_restored_port_cannot_arm_offline_transition(self):
        from datetime import datetime, timezone
        monitor = module.PortStatusMonitor()
        devices = hosts()
        stamp = datetime.now(timezone.utc).isoformat()
        monitor.reconcile(devices, {SW: {**snapshot([]), "last_run": stamp}},
                          {SW: [{**row(), "target_mac": MAC, "observed_at": stamp}]})
        for status in ("up", "down"):
            with patch.object(module, "_read_ports", new=AsyncMock(return_value={6: status})):
                await monitor.async_update(devices, {SW: {}}, {MAC})
            self.assertEqual(devices[MAC]["switch_port_observations"][0]["binding_evidence"],
                             "fdb_restored")
            self.assertFalse(devices[MAC]["switch_port_observations"][0]["presence_monitoring"])
            self.assertFalse(devices[MAC]["switch_port_observations"][0]["transition_armed"])
            self.assertNotIn("_port_loss", devices[MAC])


class ScheduledPortTests(unittest.IsolatedAsyncioTestCase):
    async def test_scheduled_live_port_uses_guard_and_preserves_transition(self):
        scheduler = importlib.import_module(BASE_PACKAGE + ".snmp_scheduler")
        dispatch = importlib.import_module(BASE_PACKAGE + ".snmp_dispatch")
        devices = hosts()
        monitor = module.PortStatusMonitor()
        now = 100.0
        guard = asyncio.Lock()
        driver = dispatch.SnmpDispatch(scheduler.EndpointOwners(), clock=lambda: now, guard=guard)
        self.addAsyncCleanup(driver.close)
        monitor.record_snapshot(SW, snapshot([row()]), devices, now=99, timestamp="stamp")

        async def read(*args):
            self.assertTrue(guard.locked())
            return {6: "down"}

        with patch.object(module, "monotonic", lambda: now), patch.object(module, "_read_ports", read):
            await monitor.async_update(devices, {SW: {}}, {MAC}, dispatch=driver,
                                       current_settings=lambda mac: {})
        self.assertEqual(devices[MAC]["_port_loss"]["oper_status"], "down")
        self.assertEqual(driver.snapshot()["last_by_kind"]["live_port"]["status"], "success")
        self.assertFalse(guard.locked())

    async def test_changed_credentials_prevent_scheduled_live_port(self):
        scheduler = importlib.import_module(BASE_PACKAGE + ".snmp_scheduler")
        dispatch = importlib.import_module(BASE_PACKAGE + ".snmp_dispatch")
        devices = hosts()
        monitor = module.PortStatusMonitor()
        driver = dispatch.SnmpDispatch(scheduler.EndpointOwners(), clock=lambda: 100)
        self.addAsyncCleanup(driver.close)
        monitor.record_snapshot(SW, snapshot([row()]), devices, now=99, timestamp="stamp")
        with patch.object(module, "monotonic", lambda: 100), patch.object(module, "_read_ports", AsyncMock()) as read:
            await monitor.async_update(devices, {SW: {}}, {MAC}, dispatch=driver,
                                       current_settings=lambda mac: {"enabled": False})
            read.assert_not_awaited()
        self.assertNotIn("_port_loss", devices[MAC])
        self.assertNotIn("switch_port_observations", devices[MAC])
        self.assertFalse(monitor.attempts)
