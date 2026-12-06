"""Exercise periodic switch scheduling and isolation without HA installation."""
import ast
import asyncio
from datetime import timedelta
import importlib.util
import logging
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock
from test_snmp_scheduler import s as scheduler, PKG as SCHEDULER_PKG
import importlib

dispatch = importlib.import_module(SCHEDULER_PKG + ".snmp_dispatch")

ROOT = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight"
spec = importlib.util.spec_from_file_location("switch_monitoring_model_coordinator", ROOT / "switch_monitoring_model.py")
model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(model)
port_spec = importlib.util.spec_from_file_location("switch_port_devices_coordinator", ROOT / "switch_port_devices.py")
port_devices = importlib.util.module_from_spec(port_spec)
port_spec.loader.exec_module(port_devices)
MAC = "00:11:22:33:44:55"
OTHER = "00:11:22:33:44:66"
THIRD = "00:11:22:33:44:77"


class FakeCoordinator:
    def __init__(self, hass, logger, **kwargs):
        self.data = None
        self.last_update_success = True
        self.async_update_listeners = Mock()
        self.init_kwargs = kwargs
        self.update_interval = kwargs["update_interval"]


def snapshot(t, rx):
    return {"result": "ok", "source": "snmp_v3_standard_mibs",
            "snmp_agent_uptime_ticks": int((t+10000)*100),
            "snmp_agent_uptime_seconds": t+10000,
            "_uptime_sample": t, "_uptime_end_sample": t+1,
            "_uptime_end_ticks": int((t+10001)*100),
            "_sample_times": {"if_hc_in_octets": t+.5, "if_hc_out_octets": t+.5},
            "interfaces": [{"if_index": 1, "if_name": "port 1", "if_admin_status": "up",
                "if_oper_status": "up", "if_high_speed_mbps": 1000,
                "if_counter_discontinuity_ticks": 0, "if_last_change_ticks": 0,
                "if_hc_in_octets": str(rx), "if_hc_out_octets": str(rx)}]}


class CoordinatorTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        node = next(n for n in ast.parse((ROOT / "switch_monitoring_sensors.py").read_text()).body
                    if isinstance(n, ast.ClassDef) and n.name == "SwitchMonitoringCoordinator")
        self.read = AsyncMock()
        self.clock = 10.0
        self.entry = SimpleNamespace(entry_id="entry", options={"snmp_devices": {
            MAC: {"enabled": True}, OTHER: {"enabled": True}, THIRD: {"enabled": True}}})
        self.parent = SimpleNamespace(data={
            MAC: {"device_type": "switch", "ip_address": "192.168.1.1"},
            OTHER: {"device_type": "switch", "ip_address": "192.168.1.2"},
            THIRD: {"device_type": "printer", "ip_address": "192.168.1.3"}},
            _snmp_scan_lock=asyncio.Lock(), retired_macs=set(), last_update_success=True,
            snmp_topology_pending=Mock(return_value=False),
            record_switch_monitoring_response=Mock(), forget_switch_monitoring_responses=Mock())

        self.parent.snmp_dispatch = dispatch.SnmpDispatch(scheduler.EndpointOwners(),
                                                        clock=lambda: self.clock, guard=self.parent._snmp_scan_lock)

        def select(entries, entry_id, mac):
            host = self.parent.data.get(mac)
            settings = self.entry.options["snmp_devices"].get(mac)
            if not self.parent.last_update_success or not host or not settings or not settings["enabled"]:
                return self.parent, None, None, "invalid"
            return self.parent, host["ip_address"], dict(settings), None

        ns = {"DataUpdateCoordinator": FakeCoordinator, "callback": lambda f: f,
              "CounterHistory": model.CounterHistory, "PortDeviceProjection": port_devices.PortDeviceProjection,
              "interface_labels": model.interface_labels, "_LOGGER": logging.getLogger(__name__),
              "DOMAIN": "test", "SWITCH_SCAN_INTERVAL": timedelta(seconds=60),
              "MAX_PARALLEL_SWITCHES": 2, "asyncio": asyncio, "select_target": select,
              "Job": scheduler.Job, "Kind": scheduler.Kind, "Status": scheduler.Status,
              "SNMP_LOCK_WAIT": .02, "MAX_SAMPLE_GAP": model.MAX_SAMPLE_GAP,
              "STARTUP_SAMPLE_INTERVAL": timedelta(seconds=10),
              "STARTUP_DEFER_INTERVAL": timedelta(seconds=5),
              "STARTUP_MAX_SECONDS": 120, "STARTUP_MAX_ATTEMPTS": 4,
              "monotonic": lambda: self.clock,
              "_read_monitoring": self.read,
              "SnmpResponse": SimpleNamespace(observed=lambda ip: SimpleNamespace(
                  ip=ip, observed_monotonic=self.clock, observed_at=str(self.clock)))}
        exec(compile(ast.Module(body=[node], type_ignores=[]), "<coordinator>", "exec"), ns)
        self.coordinator = ns[node.name](None, self.entry, self.parent)

    async def asyncTearDown(self):
        await self.parent.snmp_dispatch.close()

    async def poll(self):
        self.coordinator.data = await self.coordinator._async_update_data()
        return self.coordinator.data

    async def test_only_fresh_accepted_samples_publish_reachability(self):
        self.read.return_value = snapshot(10, 100)
        await self.poll()
        published = self.parent.record_switch_monitoring_response
        self.assertEqual(published.call_count, 2)
        for call in published.call_args_list:
            mac, target, response = call.args
            self.assertIn(mac, (MAC, OTHER))
            self.assertEqual(response.ip, target[0])
            self.assertEqual(response.observed_monotonic, 10)
        published.reset_mock()
        self.clock = 70
        async with self.parent._snmp_scan_lock:
            await self.poll()
        published.assert_not_called()
        for failure in ("timeout", "snmp_error", "unavailable"):
            self.read.return_value = {"result": failure}
            await self.poll()
            published.assert_not_called()
        self.clock = 130
        self.read.return_value = {"result": "partial", "interfaces": [],
                                  "snmp_agent_uptime_ticks": 0}
        await self.poll()
        self.assertEqual(published.call_count, 2)
        self.assertTrue(all(call.args[2].observed_monotonic == 130
                            for call in published.call_args_list))

    async def test_changed_target_during_read_is_not_published(self):
        async def read(ip, settings):
            if ip.endswith(".1"):
                self.parent.data[MAC]["ip_address"] = "192.168.1.4"
            return snapshot(10, 100)
        self.read.side_effect = read
        await self.poll()
        published = self.parent.record_switch_monitoring_response
        self.assertEqual([call.args[0] for call in published.call_args_list], [OTHER])

    async def test_invalidation_forgets_monitoring_reachability(self):
        self.read.return_value = snapshot(10, 100)
        await self.poll()
        self.parent.last_update_success = False
        self.coordinator.invalidate()
        self.parent.forget_switch_monitoring_responses.assert_called_once_with({MAC, OTHER})

    async def test_dispatch_reports_real_monitoring_attempts(self):
        self.read.return_value = snapshot(10, 100)
        result = await self.poll()
        self.assertEqual(set(result), {MAC, OTHER})
        metrics = self.parent.snmp_dispatch.snapshot()
        self.assertEqual(metrics["counts"]["attempted"], 1)
        self.assertEqual(metrics["counts"]["success"], 1)
        self.assertEqual(metrics["last_by_kind"]["monitoring"]["status"], "success")
        self.assertFalse(self.parent._snmp_scan_lock.locked())

    async def test_startup_second_sample_after_ten_seconds_then_normal_interval(self):
        self.read.return_value = snapshot(10, 100)
        first = await self.poll()
        self.assertNotIn("rx_rate_mbps", first[MAC]["interfaces"][1])
        self.assertEqual(self.coordinator._startup_delay, 10)
        self.clock = 20
        self.read.return_value = snapshot(20, 1350)
        second = await self.poll()
        for mac in (MAC, OTHER):
            self.assertEqual(second[mac]["interfaces"][1]["rx_sample_seconds"], 10)
            self.assertEqual(second[mac]["interfaces"][1]["rx_rate_mbps"], .001)
        self.assertTrue(self.coordinator._startup_finished)
        self.assertEqual(self.coordinator._startup_delay, None)
        self.parent.snmp_topology_pending.return_value = True
        self.clock = 80
        await self.poll()
        self.assertEqual(self.coordinator._startup_delay, None)

    async def test_startup_deferrals_do_not_consume_measurement_budget(self):
        async with self.parent._snmp_scan_lock:
            for now in (10, 15, 20, 25, 30):
                self.clock = now
                self.assertEqual(await self.poll(), {})
                self.assertEqual(self.coordinator._startup_delay, 5)
        self.read.assert_not_awaited()
        self.assertEqual(self.coordinator._startup_attempts, 0)
        self.parent.snmp_topology_pending.return_value = False
        self.clock = 35
        self.read.return_value = snapshot(35, 100)
        await self.poll()
        self.assertEqual(self.coordinator._startup_delay, 10)
        self.clock = 45
        self.read.return_value = snapshot(45, 1350)
        await self.poll()
        self.assertEqual(self.coordinator._startup_delay, None)

    async def test_startup_bounds_failed_reads_and_busy_wait(self):
        self.read.return_value = {"result": "timeout"}
        for now in (10, 20, 30, 40):
            self.clock = now
            await self.poll()
        self.assertTrue(self.coordinator._startup_finished)
        self.assertEqual(self.coordinator._startup_delay, None)

    async def test_startup_busy_deadline_restores_normal_interval(self):
        async with self.parent._snmp_scan_lock:
            await self.poll()
            self.clock = 130
            await self.poll()
        self.read.assert_not_awaited()
        self.assertTrue(self.coordinator._startup_finished)
        self.assertEqual(self.coordinator._startup_delay, None)

    async def test_startup_no_targets_does_not_consume_budget(self):
        self.parent.last_update_success = False
        await self.poll()
        self.assertIsNone(self.coordinator._startup_started)
        self.assertEqual(self.coordinator._startup_delay, None)
        self.parent.last_update_success = True
        self.clock = 200
        self.read.return_value = snapshot(200, 100)
        await self.poll()
        self.assertEqual(self.coordinator._startup_started, 200)
        self.assertEqual(self.coordinator._startup_delay, 10)

    async def test_only_switches_and_separate_mac_baselines(self):
        async def read(ip, settings):
            return snapshot(10, 100 if ip.endswith(".1") else 10000)
        self.read.side_effect = read
        first = await self.poll()
        self.assertEqual(set(first), {MAC, OTHER})
        self.assertNotIn("rx_rate_mbps", first[MAC]["interfaces"][1])
        async def read_next(ip, settings):
            return snapshot(70, 7600 if ip.endswith(".1") else 15010000)
        self.read.side_effect = read_next
        second = await self.poll()
        self.assertEqual(second[MAC]["interfaces"][1]["rx_rate_mbps"], .001)
        self.assertEqual(second[OTHER]["interfaces"][1]["rx_rate_mbps"], 2)
        self.assertEqual(self.coordinator.init_kwargs["update_interval"], None)

    async def test_monitoring_never_joins_topology_session(self):
        self.parent.async_join_due_snmp_monitoring = AsyncMock(return_value={MAC: snapshot(10, 999)})
        self.read.return_value = snapshot(10, 100)
        first = await self.poll()
        self.assertEqual(set(first), {MAC, OTHER})
        self.assertEqual(self.read.await_count, 2)
        self.parent.async_join_due_snmp_monitoring.assert_not_awaited()
        self.clock = 70
        self.read.return_value = snapshot(70, 7600)
        self.read.reset_mock()
        second = await self.poll()
        self.assertEqual(self.read.await_count, 2)
        self.parent.async_join_due_snmp_monitoring.assert_not_awaited()
        self.assertEqual(second[MAC]["interfaces"][1]["rx_sample_seconds"], 60)
        self.assertEqual(second[MAC]["interfaces"][1]["rx_rate_mbps"], .001)

    async def test_due_topology_does_not_discard_monitoring_cycle(self):
        self.read.return_value = snapshot(10, 100)
        await self.poll()
        self.read.reset_mock()
        self.clock = 70
        self.parent.snmp_topology_pending.return_value = True
        self.read.return_value = snapshot(70, 7600)
        observed = await self.poll()
        self.assertEqual(self.read.await_count, 2)
        self.assertEqual(observed[MAC]["monitoring_refresh_status"], "observed")
        self.assertEqual(observed[MAC]["interfaces"][1]["rx_sample_seconds"], 60)
        self.assertFalse(self.parent._snmp_scan_lock.locked())

    async def test_topology_becomes_due_while_monitoring_waits_for_guard(self):
        self.read.return_value = snapshot(10, 100)
        await self.poll()
        self.read.reset_mock()
        self.clock = 70
        self.parent.snmp_topology_pending.return_value = True
        self.read.return_value = snapshot(70, 7600)
        await self.parent._snmp_scan_lock.acquire()
        asyncio.get_running_loop().call_soon(self.parent._snmp_scan_lock.release)
        result = await self.poll()
        self.assertEqual(self.read.await_count, 2)
        self.assertEqual(result[MAC]["monitoring_refresh_status"], "observed")
        self.assertFalse(self.parent._snmp_scan_lock.locked())

    async def test_busy_lock_waits_then_samples_without_reset(self):
        self.read.return_value = snapshot(10, 100)
        await self.poll()
        self.read.return_value = snapshot(70, 7600)
        await self.parent._snmp_scan_lock.acquire()
        asyncio.get_running_loop().call_soon(self.parent._snmp_scan_lock.release)
        result = await self.poll()
        self.assertEqual(result[MAC]["interfaces"][1]["rx_rate_mbps"], .001)
        self.assertEqual(result[MAC]["monitoring_refresh_status"], "observed")
        self.assertFalse(self.parent._snmp_scan_lock.locked())

    async def test_busy_lock_defers_without_erasing_fresh_observations(self):
        self.read.return_value = snapshot(10, 100)
        await self.poll()
        self.clock = 70
        self.read.return_value = {**snapshot(70, 7600), "completed_at": "original"}
        second = await self.poll()
        self.read.reset_mock()
        self.clock = 130
        async with self.parent._snmp_scan_lock:
            deferred = await self.poll()
        self.read.assert_not_awaited()
        self.assertEqual(deferred[MAC]["monitoring_refresh_status"], "deferred_snmp_busy")
        self.assertEqual(deferred[MAC]["completed_at"], "original")
        self.assertEqual(deferred[MAC]["interfaces"], second[MAC]["interfaces"])
        self.clock = 195
        self.read.return_value = snapshot(195, 23225)
        result = await self.poll()
        self.assertEqual(result[MAC]["interfaces"][1]["rx_rate_mbps"], .001)
        self.assertEqual(result[MAC]["interfaces"][1]["rx_sample_seconds"], 125)

    async def test_repeated_busy_lock_expires_observations_and_baseline(self):
        self.read.return_value = snapshot(10, 100)
        await self.poll()
        self.clock = 70
        async with self.parent._snmp_scan_lock:
            self.assertIn(MAC, await self.poll())
            self.clock = 190
            self.assertEqual(await self.poll(), {})
        self.read.return_value = snapshot(195, 200)
        result = await self.poll()
        self.assertNotIn("rx_rate_mbps", result[MAC]["interfaces"][1])

    async def test_busy_lock_never_retains_changed_or_failed_target(self):
        self.read.return_value = snapshot(10, 100)
        await self.poll()
        self.parent.data[MAC]["ip_address"] = "192.168.1.4"
        self.clock = 70
        async with self.parent._snmp_scan_lock:
            deferred = await self.poll()
        self.assertNotIn(MAC, deferred)
        self.assertIn(OTHER, deferred)
        self.read.return_value = {"result": "timeout"}
        await self.poll()
        async with self.parent._snmp_scan_lock:
            self.assertEqual(await self.poll(), {})

    async def test_disabled_changed_ip_and_retired_clear_data(self):
        self.read.return_value = snapshot(10, 100)
        await self.poll()
        self.entry.options["snmp_devices"][MAC]["enabled"] = False
        self.parent.data[OTHER]["ip_address"] = "192.168.1.4"
        self.coordinator.invalidate()
        self.assertEqual(self.coordinator.data, {})
        self.coordinator.async_update_listeners.assert_called_once()
        self.entry.options["snmp_devices"][MAC]["enabled"] = True
        self.read.return_value = snapshot(70, 200)
        new = await self.poll()
        self.assertNotIn("rx_rate_mbps", new[MAC]["interfaces"][1])
        self.assertNotIn("rx_rate_mbps", new[OTHER]["interfaces"][1])
        self.parent.retired_macs.add(MAC)
        self.parent.data.pop(MAC)
        self.coordinator.invalidate()
        self.assertNotIn(MAC, self.coordinator.data)

    async def test_host_scan_failure_invalidates_baselines(self):
        self.read.return_value = snapshot(10, 100)
        await self.poll()
        self.parent.last_update_success = False
        self.coordinator.invalidate()
        self.assertEqual(self.coordinator.data, {})
        self.assertEqual(await self.poll(), {})
        self.parent.last_update_success = True
        self.read.return_value = snapshot(70, 200)
        new = await self.poll()
        self.assertNotIn("rx_rate_mbps", new[MAC]["interfaces"][1])

    async def test_partial_switch_failure_does_not_invalidate_other_switch(self):
        self.read.return_value = snapshot(10, 100)
        await self.poll()
        async def read(ip, settings):
            return {"result": "timeout"} if ip.endswith(".1") else snapshot(70, 7600)
        self.read.side_effect = read
        new = await self.poll()
        self.assertEqual(new[MAC]["interfaces"], {})
        self.assertEqual(new[OTHER]["interfaces"][1]["rx_rate_mbps"], .001)
        self.read.side_effect = None
        self.read.return_value = snapshot(130, 8000)
        new = await self.poll()
        self.assertNotIn("rx_rate_mbps", new[MAC]["interfaces"][1])


if __name__ == "__main__":
    unittest.main()


class InitialMonitoringTests(unittest.TestCase):
    def test_waits_for_targets_and_schedules_only_once(self):
        node = next(n for n in ast.parse((ROOT / "switch_monitoring_sensors.py").read_text()).body
                    if isinstance(n, ast.FunctionDef) and n.name == "schedule_initial_monitoring")
        ns = {"DOMAIN": "test"}
        exec(compile(ast.Module(body=[node], type_ignores=[]), "<initial>", "exec"), ns)
        schedule = ns[node.name]
        driver = Mock()
        coordinator = SimpleNamespace(_initial_refresh_requested=False,
            targets=Mock(return_value={}), parent=SimpleNamespace(snmp_dispatch=driver))
        entry = SimpleNamespace(async_create_background_task=Mock())
        schedule(None, entry, coordinator)
        driver.request_periodic.assert_not_called()
        coordinator.targets.return_value = {MAC: ("192.168.1.1", {})}
        schedule(None, entry, coordinator)
        schedule(None, entry, coordinator)
        driver.request_periodic.assert_called_once_with("monitoring")
        entry.async_create_background_task.assert_not_called()

class MonitoringEvidenceBoundaryTests(unittest.TestCase):
    def setUp(self):
        tree = ast.parse((ROOT / "coordinator.py").read_text())
        cls = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                   and node.name == "FritzBoxDataUpdateCoordinator")
        methods = [node for node in cls.body if isinstance(node, ast.FunctionDef)
                   and node.name in {"record_switch_monitoring_response", "forget_switch_monitoring_responses"}]
        ns = {"SnmpResponse": object}
        exec(compile(ast.Module(body=methods, type_ignores=[]), "<boundary>", "exec"), ns)
        self.record = ns["record_switch_monitoring_response"]
        self.settings = {"enabled": True, "auth_protocol": "SHA-1"}
        self.ip = "192.168.1.1"
        self.response = SimpleNamespace(ip=self.ip)
        self.parent = SimpleNamespace(
            data={MAC: {"mac": MAC, "ip_address": self.ip, "device_type": "switch"}},
            last_update_success=True, retired_macs=set(),
            entry=SimpleNamespace(options={"snmp_devices": {MAC: self.settings}}),
            _device_status=SimpleNamespace(record_monitoring_snmp=Mock(), forget_monitoring_snmp=Mock()))
        self.forget = ns["forget_switch_monitoring_responses"]

    def publish(self, target=None, response=None):
        self.record(self.parent, MAC, target or (self.ip, dict(self.settings)),
                    response or self.response)

    def test_accepts_current_unique_identity_and_settings(self):
        from ipaddress import IPv4Address
        self.publish((IPv4Address(self.ip), dict(self.settings)))
        self.parent._device_status.record_monitoring_snmp.assert_called_once_with(
            MAC, self.response, self.settings)
        self.forget(self.parent, {MAC})
        self.parent._device_status.forget_monitoring_snmp.assert_called_once_with({MAC})

    def test_rejects_stale_or_ambiguous_evidence(self):
        for case in ("host_scan_failed", "retired", "duplicate_ip", "wrong_ip",
                     "wrong_mac", "changed_settings", "disabled", "non_switch", "missing"):
            with self.subTest(case=case):
                self.setUp()
                if case == "host_scan_failed":
                    self.parent.last_update_success = False
                elif case == "retired":
                    self.parent.retired_macs.add(MAC)
                elif case == "duplicate_ip":
                    self.parent.data[OTHER] = {"mac": OTHER, "ip_address": self.ip}
                elif case == "wrong_ip":
                    self.response.ip = "192.168.1.99"
                elif case == "wrong_mac":
                    self.parent.data[MAC]["mac"] = OTHER
                elif case == "changed_settings":
                    self.publish((self.ip, {"enabled": True, "auth_protocol": "SHA256"}))
                    self.parent._device_status.record_monitoring_snmp.assert_not_called()
                    continue
                elif case == "disabled":
                    self.settings["enabled"] = False
                elif case == "non_switch":
                    self.parent.data[MAC]["device_type"] = "printer"
                elif case == "missing":
                    self.parent.data.clear()
                self.publish()
                self.parent._device_status.record_monitoring_snmp.assert_not_called()

