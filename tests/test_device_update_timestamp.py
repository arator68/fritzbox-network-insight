"""Separate genuine TR-064 observations from protocol discovery timestamps."""
import ast
from datetime import datetime
import json
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight"
TREE = ast.parse((ROOT / "sensor.py").read_text())
MAC = "AA:BB:CC:DD:EE:FF"
STAMP = "2026-12-03T16:50:42.308563+00:00"


class CoordinatorEntity:
    @classmethod
    def __class_getitem__(cls, item):
        return cls

    def __init__(self, coordinator):
        self.coordinator = coordinator

    @property
    def available(self):
        return self.coordinator.last_update_success


class SensorEntity:
    pass


ns = dict(CoordinatorEntity=CoordinatorEntity, SensorEntity=SensorEntity,
          FritzBoxDataUpdateCoordinator=object, DeviceInfo=dict, datetime=datetime,
          EntityCategory=SimpleNamespace(DIAGNOSTIC="diagnostic"),
          SensorDeviceClass=SimpleNamespace(TIMESTAMP="timestamp"),
          DOMAIN="fritzbox_network_insight", callback=lambda fn: fn)
nodes = [node for node in TREE.body if getattr(node, "name", "") in {
    "FritzBoxHostUpdateTimestampSensor", "FritzBoxRefreshTimestampSensor"}]
exec(compile(ast.Module(body=nodes, type_ignores=[]), "<timestamps>", "exec"), ns)
Sensor = ns["FritzBoxHostUpdateTimestampSensor"]


class DeviceUpdateTimestampTests(unittest.TestCase):
    def setUp(self):
        self.host = {"mac": MAC, "active": False, "tr064_observed_at": STAMP}
        self.coordinator = SimpleNamespace(data={MAC: self.host}, last_update_success=True,
            discovery_summaries={MAC: {"last_run": "2026-12-02T10:00:00+00:00"}})
        self.sensor = Sensor(self.coordinator, MAC)

    def test_offline_listed_host_has_actual_observation(self):
        self.assertEqual(self.sensor.native_value, datetime.fromisoformat(STAMP))
        self.assertTrue(self.sensor.available)
        self.assertEqual(self.sensor._attr_unique_id, "host_aabbccddeeff_update_timestamp")
        self.assertEqual(self.sensor.entity_id, "sensor.fritzbox_network_insight_aabbccddeeff_update_timestamp")
        self.assertEqual(self.sensor._attr_device_info["identifiers"], {("fritzbox_network_insight", MAC)})
        self.assertEqual(self.sensor._attr_device_class, "timestamp")

    def test_only_new_observation_updates_value(self):
        before = self.sensor.native_value
        self.host["active"] = True
        self.host["dns_name"] = "host.example.test"
        self.host["online_observations"] = {"icmp": {"responded": True}}
        self.coordinator.discovery_summaries[MAC]["last_run"] = "2026-12-03T17:00:00+00:00"
        self.assertEqual(self.sensor.native_value, before)
        new_stamp = "2026-12-03T16:51:42+00:00"
        self.host["tr064_observed_at"] = new_stamp
        self.assertEqual(self.sensor.native_value, datetime.fromisoformat(new_stamp))

    def test_absence_and_invalid_timestamps_do_not_invent_observation(self):
        for value in (None, "", 42, "bad", "2026-12-03T16:50:42"):
            self.host["tr064_observed_at"] = value
            self.assertIsNone(self.sensor.native_value)
        self.host["tr064_observed_at"] = STAMP
        self.host["mac"] = "00:00:00:00:00:01"
        self.assertIsNone(self.sensor.native_value)
        self.coordinator.data = {}
        self.assertIsNone(self.sensor.native_value)

    def test_failed_coordinator_refresh_is_unavailable_without_new_time(self):
        self.coordinator.last_update_success = False
        self.assertFalse(self.sensor.available)
        self.assertEqual(self.sensor.native_value, datetime.fromisoformat(STAMP))

    def test_registration_for_non_router_at_setup_and_later(self):
        setup = next(node for node in TREE.body if getattr(node, "name", "") == "async_setup_entry")
        later = next(node for node in ast.walk(setup) if isinstance(node, ast.FunctionDef)
                     and node.name == "_add_new_hosts")
        def calls(node):
            return [n for n in ast.walk(node) if isinstance(n, ast.Call)
                    and isinstance(n.func, ast.Name) and n.func.id == "FritzBoxHostUpdateTimestampSensor"]
        self.assertEqual(len(calls(setup)), 2)
        self.assertEqual(len(calls(later)), 1)
        for node in (setup, later):
            self.assertTrue(any(isinstance(n, ast.If) and "mac !=" in ast.unparse(n.test)
                                and any(calls(child) for child in n.body) for n in ast.walk(node)))

    def test_central_scan_keeps_existing_unique_id_and_uses_last_success(self):
        entry = SimpleNamespace(entry_id="entry")
        snapshot = {"last_success": STAMP, "last_attempt": "2026-12-03T17:00:00+00:00",
                    "result": "failed"}
        self.coordinator.refresh_diagnostics = SimpleNamespace(snapshot=lambda source: snapshot)
        ns["router_device_info"] = lambda *args: {}
        central = ns["FritzBoxRefreshTimestampSensor"](self.coordinator, entry, "tr064")
        self.assertEqual(central._attr_unique_id, "entry_refresh_tr064")
        self.assertEqual(central._attr_translation_key, "refresh_tr064")
        self.assertEqual(central.native_value, datetime.fromisoformat(STAMP))
        self.assertEqual(central.extra_state_attributes, snapshot)

    def test_translations_keep_discovery_and_update_distinct(self):
        for file in ("strings.json", "translations/de.json", "translations/en.json"):
            sensors = json.loads((ROOT / file).read_text())["entity"]["sensor"]
            names = [sensors[k]["name"] for k in ("discovery_timestamp", "host_update_timestamp", "refresh_tr064")]
            self.assertEqual(len(set(names)), 3)
