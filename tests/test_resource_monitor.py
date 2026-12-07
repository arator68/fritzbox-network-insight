"""Resource monitoring uses observed instances and the shared low-priority dispatcher."""
import ast
import importlib
import re
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
PKG = "_resource_monitor_test"
package = types.ModuleType(PKG)
package.__path__ = [str(ROOT)]
sys.modules[PKG] = package
discovery = types.ModuleType(PKG + ".discovery")
discovery.__path__ = [str(ROOT / "discovery")]
sys.modules[discovery.__name__] = discovery
m = importlib.import_module(PKG + ".discovery.resource_monitoring_model")
reader = importlib.import_module(PKG + ".discovery.resource_monitoring_reader")
monitor = importlib.import_module(PKG + ".resource_monitor")
scheduler = importlib.import_module(PKG + ".snmp_scheduler")
NS = types.SimpleNamespace
MAC = "00:11:22:33:44:55"
IP = "192.168.178.52"
OID = "1.3.6.1.4.1.11863.5.364"


def standard(cpu=None, storage=None):
    return {"result": "ok" if cpu or storage else "no_readable_values",
            "tables": {"processor_load": {"status": "ok", "rows": cpu or {}},
                       "storage_table": {"status": "ok", "rows": storage or {}}}}


def vendor(index="7"):
    return {"result": "ok", "provider": "tplink",
            "sys_object_id": {"status": "ok", "value": OID},
            "tables": {name: {"status": "ok", "values_percent": {index: 0}}
                       for name in m.TPLINK}}


class Plans(unittest.TestCase):
    def test_standard_preferred_and_only_physical_ram(self):
        rows = {"2.4": m.RAM_TYPE, "4.4": "1024", "5.4": "100", "6.4": "38",
                "2.5": "1.3.6.1.2.1.25.2.1.3", "4.5": "1024",
                "5.5": "100", "6.5": "90",
                "2.6": m.RAM_TYPE, "4.6": "1024", "5.6": "0", "6.6": "0"}
        plan = m.standard_plan(standard({"9": "0", "10": "101", "11.2": "25"}, rows))
        self.assertEqual({(p.kind, p.index) for p in plan},
                         {("cpu_1_minute", "9"), ("memory_utilization", "4")})
        self.assertEqual(m.vendor_plan(vendor(), plan), ())
        ram = next(p for p in plan if p.kind == "memory_utilization")
        observations = dict(zip(ram.oids, (m.RAM_TYPE, "1024", "100", "38")))
        self.assertEqual(m.evaluate(plan, observations)[ram.key]["value"], 38)
        observations[ram.oids[0]] = "1.3.6.1.2.1.25.2.1.3"
        self.assertEqual(m.evaluate(plan, observations), {})

    def test_vendor_only_missing_category_and_dynamic_index(self):
        cpu = m.standard_plan(standard({"4": "12"}))
        fallback = m.vendor_plan(vendor("91"), cpu)
        self.assertEqual(len(fallback), 1)
        self.assertEqual(fallback[0].kind, "memory_utilization")
        self.assertEqual(fallback[0].oids, (m.TPLINK["memory_utilization"] + ".91",))
        self.assertEqual(m.evaluate(fallback, {fallback[0].oids[0]: "50"}), {})
        observations = {m.SYS_OBJECT_ID: OID, fallback[0].oids[0]: "0"}
        self.assertEqual(m.evaluate(fallback, observations)[fallback[0].key]["value"], 0)
        observations[m.SYS_OBJECT_ID] = "1.3.6.1.4.1.11863.5.338"
        self.assertEqual(m.evaluate(fallback, observations), {})

    def test_tplink_only_five_minute_cpu_and_ram(self):
        plan = m.vendor_plan(vendor("7"), ())
        self.assertEqual({metric.kind for metric in plan},
                         {"cpu_5_minutes", "memory_utilization"})
        self.assertEqual(set(m.read_oids(plan)), {m.SYS_OBJECT_ID,
                         m.TPLINK["cpu_5_minutes"] + ".7",
                         m.TPLINK["memory_utilization"] + ".7"})
        data = vendor("7")
        del data["tables"]["cpu_5_minutes"]
        self.assertEqual({metric.kind for metric in m.vendor_plan(data, ())},
                         {"memory_utilization"})

    def test_invalid_identity_and_bounded_plan(self):
        data = vendor()
        data["sys_object_id"]["status"] = "timeout"
        self.assertEqual(m.vendor_plan(data, ()), ())
        plan = m.standard_plan(standard({str(i): "1" for i in range(1, 34)}))
        self.assertIsNone(m.bounded_plan(plan, ()))

    def test_ram_requires_current_valid_denominator_and_type(self):
        rows = {"2.8": m.RAM_TYPE, "4.8": "1024", "5.8": "100", "6.8": "20"}
        metric, = m.standard_plan(standard(storage=rows))
        for values in ((m.RAM_TYPE, "1024", "0", "0"),
                       (m.RAM_TYPE, "1024", "100", "101"),
                       (m.RAM_TYPE, "0", "100", "20")):
            self.assertEqual(m.evaluate((metric,), dict(zip(metric.oids, values))), {})


class Direct(unittest.IsolatedAsyncioTestCase):
    async def test_discovery_only_queries_monitored_vendor_columns(self):
        module = importlib.import_module(PKG + ".discovery.resource_vendor_tplink")
        scalar = AsyncMock(return_value=("42", "ok"))
        walk = AsyncMock(return_value=([], "empty"))
        result = await module.collect_resources(scalar, walk, monitoring_only=True)
        self.assertEqual(set(result["tables"]), {"cpu_5_minutes", "memory_utilization"})
        self.assertEqual([call.args[0] for call in walk.await_args_list],
                         [module.WALKS[k] for k in module.MONITORING_KINDS])
        scalar.assert_not_awaited()
        self.assertNotIn("temperature", result)
        walk.reset_mock()
        full = await module.collect_resources(scalar, walk)
        self.assertEqual(set(full["tables"]), set(module.WALKS))
        scalar.assert_awaited_once_with(module.TEMPERATURE)


    async def test_exact_gets_and_duplicate_rejected(self):
        plan = m.vendor_plan(vendor("4"), ())
        expected = m.read_oids(plan)
        responses = [(m.SYS_OBJECT_ID, OID), (plan[0].oids[0], "44"),
                     (plan[0].oids[0], "45"), (plan[1].oids[0], "0"),
                     ("1.3.6.1.2.1.99.1.1.1.4.9", "42")]
        read = AsyncMock(return_value=responses)
        result = await reader.collect_direct(plan, read)
        read.assert_awaited_once_with(expected)
        self.assertEqual(result["result"], "partial")
        self.assertEqual(set(result["values"]), {plan[1].key})
        self.assertEqual(result["values"][plan[1].key]["value"], 0)


class Lifecycle(unittest.IsolatedAsyncioTestCase):
    def setup_monitor(self, enabled=False):
        self.now = 100.0
        self.config = {"enabled": True, "username": "private",
                       "auth_password": "secret", "priv_password": "secret2"}
        parent = NS(data={MAC: {"mac": MAC, "ip_address": IP, "device_type": "switch"}},
                    retired_macs=set(), last_update_success=True,
                    entry=NS(entry_id="entry", options={"snmp_devices": {MAC: self.config},
                           "resource_devices": {MAC: True} if enabled else {}}),
                    snmp_dispatch=NS(submit=AsyncMock()))
        return monitor.ResourceMonitor(parent, clock=lambda: self.now), parent

    async def test_default_off_and_toggle_invalidates(self):
        resource, parent = self.setup_monitor()
        self.assertEqual(await resource.refresh(), {})
        parent.snmp_dispatch.submit.assert_not_awaited()
        parent.entry.options["resource_devices"] = {MAC: True}
        resource.sync_targets()
        original = resource.targets[MAC]
        self.assertTrue(resource.current(MAC, original))
        parent.entry.options["resource_devices"] = {}
        resource.sync_targets()
        self.assertFalse(resource.current(MAC, original))
        self.assertEqual(parent.entry.options["snmp_devices"][MAC], self.config)
        self.assertEqual(resource.snapshot(), {})

    async def test_discovery_then_direct_only_and_freshness(self):
        resource, parent = self.setup_monitor(True)
        direct = {"result": "ok", "observed_at": "observed", "values": {"key": {"value": 44}}}
        parent.snmp_dispatch.submit.side_effect = [
            scheduler.Outcome(scheduler.Status.SUCCESS, standard()),
            scheduler.Outcome(scheduler.Status.SUCCESS, vendor()),
            scheduler.Outcome(scheduler.Status.SUCCESS, direct),
            scheduler.Outcome(scheduler.Status.SUCCESS, direct),
        ]
        self.assertEqual(await resource.refresh(), {MAC: direct})
        self.assertEqual(parent.snmp_dispatch.submit.await_count, 3)
        for call in parent.snmp_dispatch.submit.await_args_list:
            job = call.args[0]
            self.assertEqual(job.kind, scheduler.Kind.RESOURCE)
            self.assertEqual(job.endpoints, (IP,))
            self.assertTrue(job.current())
            self.assertLessEqual(job.budget, scheduler.WORK_SECONDS)
        self.now += monitor.INTERVAL
        self.assertEqual(await resource.refresh(), {MAC: direct})
        self.assertEqual(parent.snmp_dispatch.submit.await_count, 4)
        self.assertNotIn("secret", str(resource.snapshot()))
        self.now += monitor.MAX_SAMPLE_AGE
        self.assertEqual(resource.snapshot(), {})
        resource.sync_targets()
        self.assertEqual(resource.samples, {})

    async def test_ip_change_during_job_discards_result(self):
        resource, parent = self.setup_monitor(True)
        async def submit(job):
            parent.data[MAC]["ip_address"] = "192.168.178.53"
            self.assertFalse(job.current())
            return scheduler.Outcome(scheduler.Status.SUCCESS, standard({"1": "42"}))
        parent.snmp_dispatch.submit.side_effect = submit
        self.assertEqual(await resource.refresh(), {})
        self.assertEqual(parent.snmp_dispatch.submit.await_count, 1)
        self.assertEqual(str(resource.targets[MAC].ip), "192.168.178.53")


class RegistryMigration(unittest.TestCase):
    def test_only_active_short_window_tplink_entries_disabled(self):
        domain = "fritzbox_network_insight"
        def row(key, disabled=None, platform=domain, domain_name="sensor"):
            return NS(domain=domain_name, platform=platform, disabled_by=disabled,
                      entity_id="sensor." + key, unique_id="host_001122334455_resource_" + key)
        short = row("tplink_cpu_5_seconds_1")
        already_disabled = row("tplink_cpu_1_minute_1", "user")
        other = row("tplink_cpu_1_minute_2", platform="other")
        retained = [row("tplink_cpu_5_minutes_1"), row("tplink_memory_utilization_1"),
                    row("standard_cpu_1_minute_1")]
        rows = [short, already_disabled, other, *retained]
        registry = NS(async_update_entity=Mock(), async_remove=Mock())
        dispatch = NS(register_periodic=Mock(), request_periodic=Mock())
        parent = NS(data={MAC: {}}, retired_macs=set(), snmp_dispatch=dispatch,
                    async_add_listener=Mock(return_value=lambda: None))
        coordinator = NS(
            monitor=NS(snapshot=lambda: {}, parent=parent),
            targets_changed=lambda: None, async_add_listener=Mock(return_value=lambda: None),
            async_refresh=AsyncMock())
        entry = NS(entry_id="entry", async_on_unload=Mock())
        added = []
        tree = ast.parse((ROOT / "resource_sensors.py").read_text())
        nodes = [node for node in tree.body
                 if (isinstance(node, ast.Assign) and any(isinstance(t, ast.Name)
                     and t.id == "KEY_PATTERN" for t in node.targets))
                 or getattr(node, "name", "") == "async_setup_resource_monitoring"]
        ns = dict(re=re, DOMAIN=domain, INTERVAL=300, callback=lambda fn: fn,
                  ResourceCoordinator=lambda *args: coordinator,
                  ResourceSensor=lambda coord, mac, key, kind, index: key,
                  er=NS(async_get=lambda hass: registry,
                        async_entries_for_config_entry=lambda reg, eid: rows,
                        RegistryEntryDisabler=NS(INTEGRATION="integration")))
        exec(compile(ast.Module(body=nodes, type_ignores=[]), "resource_sensors.py", "exec"), ns)
        ns["async_setup_resource_monitoring"](object(), entry, parent, added.extend)
        registry.async_update_entity.assert_called_once_with(
            short.entity_id, disabled_by="integration")
        registry.async_remove.assert_not_called()
        self.assertEqual(set(added), {"tplink_cpu_5_minutes_1",
                                     "tplink_memory_utilization_1", "standard_cpu_1_minute_1"})
