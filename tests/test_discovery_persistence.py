import ast
import asyncio
import json
from typing import Any
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

ROOT = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight"

def method(file, cls, name):
    tree = ast.parse((ROOT / file).read_text())
    node = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls)
    fn = next(n for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name)
    fn.decorator_list = []
    ns = {"Any": Any}
    if file == "discovery_result.py":
        ns.update(discovery_helpers())
    exec(compile(ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[])), "<method>", "exec"), ns)
    return ns[name]

def discovery_helpers():
    tree = ast.parse((ROOT / "discovery_result.py").read_text())
    device_tree = ast.parse((ROOT / "device.py").read_text())
    import re
    import importlib.util
    spec = importlib.util.spec_from_file_location("host_compaction_discovery_test", ROOT / "entity_compaction.py")
    compaction = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(compaction)
    ns = {"Any": Any, "re": re, "discovery_registry_plan": compaction.discovery_registry_plan,
          "connection_registry_plan": compaction.connection_registry_plan}
    nodes = [node for node in device_tree.body if getattr(node, "name", "") == "normalize_mac"]
    nodes.extend(node for node in tree.body if (
        isinstance(node, ast.FunctionDef) and node.name in (
            "discovery_record", "discovery_status_attributes", "discovery_diagnostics_snapshot")
        or isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "DISCOVERY_STATUSES" for t in node.targets)
    ))
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<discovery helpers>", "exec"), ns)
    return ns


class DiscoveryProjectionTests(unittest.TestCase):
    def setUp(self):
        self.mac = "AA:BB:CC:DD:EE:FF"
        self.stamp = "2026-12-04T13:00:00+00:00"
        self.record = {"status": "responded", "last_run": self.stamp,
                       "protocols": ["snmp"], "discovery_mode": "automatic",
                       "fdb_entries": "x" * 20000, "port_telemetry": "raw"}
        self.c = SimpleNamespace(data={self.mac: {}}, discovery_results={self.mac: self.record},
                                 discovery_summaries={})
        self.helpers = discovery_helpers()
        self.attrs = self.helpers["discovery_status_attributes"]
        self.snapshot = self.helpers["discovery_diagnostics_snapshot"]

    def test_compact_projection_uses_same_result_and_excludes_raw_tables(self):
        self.assertEqual(self.attrs(self.c, self.mac), {
            "discovery_result": "responded", "discovery_timestamp": self.stamp,
            "discovery_protocols": ["snmp"], "discovery_mode": "automatic"})
        result = self.snapshot({"entry": self.c}, None, self.mac.lower())
        self.assertEqual(result["discovery"], self.record)
        self.assertEqual(result["mac"], self.mac)
        self.assertEqual(self.c.discovery_results[self.mac], self.record)

    def test_persisted_summary_and_empty_result_preserve_semantics(self):
        self.c.discovery_summaries[self.mac] = {"status": "no_response",
                                               "last_run": self.stamp}
        self.assertEqual(self.attrs(self.c, self.mac)["discovery_result"], "no_response")
        self.c.discovery_results.clear()
        self.assertEqual(self.attrs(self.c, self.mac)["discovery_timestamp"], self.stamp)
        self.c.discovery_summaries.clear()
        self.assertEqual(self.attrs(self.c, self.mac), {
            "discovery_result": "not_started", "discovery_timestamp": None,
            "discovery_protocols": [], "discovery_mode": None})
        self.assertEqual(self.snapshot({"entry": self.c}, None, self.mac)["discovery"]["status"],
                         "not_started")
        self.c.data[self.mac]["device_type_source"] = "tplink_easy_smart_discovery"
        self.assertEqual(self.attrs(self.c, self.mac)["discovery_protocols"],
                         ["tplink_easy_smart_discovery"])

    def test_diagnostics_requires_unambiguous_entry_and_known_mac(self):
        entries = {"a": self.c, "b": SimpleNamespace(data={})}
        self.assertEqual(self.snapshot(entries, None, self.mac), {"error": "invalid_entry"})
        self.assertEqual(self.snapshot(entries, "b", self.mac), {"error": "device_not_found"})
        self.assertEqual(self.snapshot(entries, "a", "invalid"), {"error": "invalid_mac"})
        self.assertEqual(self.snapshot(entries, "a", self.mac)["discovery"], self.record)

    def test_status_sensor_uses_projection_and_only_retained_sensors_are_added(self):
        tree = ast.parse((ROOT / "sensor.py").read_text())
        cls = next(node for node in tree.body if getattr(node, "name", "") == "FritzBoxHostStatusSensor")
        self.assertTrue(any(isinstance(n, ast.Call) and getattr(n.func, "id", None) ==
                            "discovery_status_attributes" for n in ast.walk(cls)))
        setup = next(node for node in tree.body if getattr(node, "name", "") == "async_setup_entry")
        legacy = next(n for n in ast.walk(setup) if isinstance(n, ast.FunctionDef)
                      and n.name == "_legacy_discovery_entities")
        for name in ("ManualDiscoveryResultSensor", "DiscoveryTimestampSensor"):
            calls = [n for n in ast.walk(setup) if isinstance(n, ast.Call)
                     and getattr(n.func, "id", None) == name]
            self.assertEqual(sorted(len(n.args) for n in calls), [2, 3])
            self.assertTrue(any(isinstance(n, ast.If)
                                and any(isinstance(c, ast.Call) and getattr(c.func, "id", None) == name
                                        for c in ast.walk(n))
                                for n in legacy.body))
        calls = [n for n in ast.walk(setup) if isinstance(n, ast.Call)
                 and getattr(n.func, "id", None) == "_legacy_discovery_entities"]
        self.assertEqual(len(calls), 2)

    def test_connection_migration_is_scoped_and_protects_customizations(self):
        domain = "fritzbox_network_insight"
        def entity(field, **overrides):
            values = dict(config_entry_id="entry", platform=domain, domain="sensor",
                          unique_id=f"host_aabbccddeeff_connection_{field}",
                          entity_id=f"sensor.{domain}_aabbccddeeff_connection_{field}",
                          disabled_by=None)
            values.update(overrides)
            return SimpleNamespace(**values)
        role, evidence = entity("role"), entity("evidence")
        plan = self.helpers["connection_registry_plan"]
        self.assertEqual(plan([role, evidence, entity("peer"), entity("type"),
                               entity("port_speed"), entity("switch_port"),
                               entity("role", config_entry_id="other"),
                               entity("role", platform="other"),
                               entity("role", domain="button"),
                               entity("role", unique_id="host_invalid_connection_role")],
                              "entry", domain),
                         (set(), [role.entity_id, evidence.entity_id]))
        for changes in ({"entity_id": "sensor.custom_role"}, {"name": "Custom"},
                        {"disabled_by": "user"}, {"aliases": ["role alias"]},
                        {"labels": {"keep"}}, {"options": {"conversation": {"should_expose": True}}}):
            candidate = entity("role", **changes)
            self.assertEqual(plan([candidate], "entry", domain), ({candidate.unique_id}, []))

    def test_migration_removes_only_default_host_discovery_entities(self):
        domain = "fritzbox_network_insight"
        compact = "aabbccddeeff"
        computed = object()
        def entity(kind, **overrides):
            suffix = "discovery_result" if kind == "manual_discovery_result" else kind
            values = dict(config_entry_id="entry", platform=domain, domain="sensor",
                          unique_id=f"host_{compact}_{kind}",
                          entity_id=f"sensor.{domain}_{compact}_{suffix}",
                          disabled_by=None, aliases=[computed],
                          options={"conversation": {"should_expose": False}})
            values.update(overrides)
            return SimpleNamespace(**values)
        result = entity("manual_discovery_result")
        stamp = entity("discovery_timestamp")
        entries = [result, stamp,
                   entity("manual_discovery_result", unique_id="entry_manual_discovery_result"),
                   entity("discovery_timestamp", unique_id="entry_discovery_timestamp"),
                   entity("update_timestamp"),
                   entity("discovery_timestamp", config_entry_id="other"),
                   entity("discovery_timestamp", platform="other"),
                   entity("discovery_timestamp", domain="button"),
                   entity("discovery_timestamp", unique_id="host_invalid_discovery_timestamp")]
        plan = self.helpers["discovery_registry_plan"]
        self.assertEqual(plan(entries, "entry", domain, computed_alias=computed),
                         (set(), [result.entity_id, stamp.entity_id]))
        for changes in ({"entity_id": "sensor.custom"}, {"name": "Custom"},
                        {"disabled_by": "user"}, {"aliases": ["my alias"]},
                        {"labels": {"keep"}}, {"options": {"conversation": {"should_expose": True}}},
                        {"options": {"sensor": {"display_precision": 2}}}):
            candidate = entity("discovery_timestamp", **changes)
            self.assertEqual(plan([candidate], "entry", domain, computed_alias=computed),
                             ({candidate.unique_id}, []))
        self.assertEqual(plan([], "entry", domain), (set(), []))


class DiscoveryPersistenceTests(unittest.IsolatedAsyncioTestCase):
    async def test_round_trip(self):
        save = method("coordinator.py", "FritzBoxDataUpdateCoordinator", "async_save_discovery_summary")
        load = method("coordinator.py", "FritzBoxDataUpdateCoordinator", "async_load_discovery_summaries")
        store = SimpleNamespace(async_save=AsyncMock(), async_load=AsyncMock())
        c = SimpleNamespace(discovery_summary_store=store, discovery_summaries={}, _discovery_summary_lock=asyncio.Lock())
        mac = "00:11:22:33:44:55"
        record = {"status":"responded", "last_run":"2026-11-29T08:00:00+00:00", "protocols":["snmp"], "password":"secret"}
        await save(c, mac, record, "automatic")
        await save(c, None, record, "manual")
        saved = store.async_save.await_args.args[0]
        self.assertNotIn("password", saved[mac])
        store.async_load.return_value = saved
        c.discovery_summaries = {}
        await load(c)
        self.assertEqual(c.discovery_summaries[mac]["discovery_mode"], "automatic")
        self.assertEqual(c.discovery_summaries[None]["discovery_mode"], "manual")
        result = method("discovery_result.py", "ManualDiscoveryResultSensor", "_result")
        c.discovery_results = {}
        sensor = SimpleNamespace(coordinator=c, _mac=mac)
        self.assertEqual(result(sensor)["status"], "responded")
        self.assertEqual(result(sensor)["last_run"], record["last_run"])


class DiscoveryRecorderTests(unittest.TestCase):
    def test_large_discovery_details_remain_live_but_are_not_recorded(self):
        tree = ast.parse((ROOT / "discovery_result.py").read_text())
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef)
                   and n.name == "ManualDiscoveryResultSensor")
        assignment = next(n for n in cls.body if isinstance(n, ast.Assign)
                          and any(isinstance(t, ast.Name) and t.id == "_unrecorded_attributes"
                                  for t in n.targets))
        excluded = eval(compile(ast.Expression(assignment.value), "<attributes>", "eval"))
        self.assertIsInstance(excluded, frozenset)
        details = {
            "lldp_diagnostics": json.dumps({"sample": "x" * 20000}),
            "lldp_neighbors": json.dumps({"sample": "x" * 20000}),
            "fdb_entries": json.dumps({"sample": "x" * 20000}),
            "fdb_status_summary": json.dumps({"sample": "x" * 20000}),
            "port_telemetry": json.dumps({"sample": "x" * 20000}),
            "port_telemetry_columns": json.dumps({"sample": "x" * 20000}),
            "entity_mib_classes": json.dumps({"sample": "x" * 20000}),
            "entity_mib_parents": json.dumps({"sample": "x" * 20000}),
            "host_resources_mib_rows": json.dumps({"sample": "x" * 20000}),
            "printer_mib_rows": json.dumps({"sample": "x" * 20000}),
        }
        summary = {
            "status": "responded", "requested": 1, "checked": 1,
            "protocols": ["snmp"], "last_run": "2026-12-03T06:00:00+00:00",
            "discovery_mode": "automatic", "fdb_entry_count": "100",
            "lldp_neighbor_count": "4", "port_telemetry_count": "24",
            "port_telemetry_status": "ok", "fdb_status": "ok",
            "port_telemetry_observed_at": "2026-12-03T06:00:00+00:00",
        }
        record = {**summary, **details}
        sensor = SimpleNamespace(_result=lambda: record)
        live = method("discovery_result.py", "ManualDiscoveryResultSensor",
                      "extra_state_attributes")(sensor)
        self.assertEqual(live, record)
        self.assertGreater(len(json.dumps(live).encode("utf-8")), 16384)
        recorded = {key: value for key, value in live.items() if key not in excluded}
        self.assertEqual(recorded, summary)
        self.assertLess(len(json.dumps(recorded).encode("utf-8")), 16384)
        self.assertEqual(record, {**summary, **details})
