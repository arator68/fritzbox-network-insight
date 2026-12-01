"""Test the IP display without requiring a running Home Assistant."""
import ast
from ipaddress import ip_address
from pathlib import Path
from types import SimpleNamespace
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight/sensor.py"
TREE = ast.parse(SOURCE.read_text())


class CoordinatorEntity:
    @classmethod
    def __class_getitem__(cls, item):
        return cls

    def __init__(self, coordinator):
        self.coordinator = coordinator


class SensorEntity:
    pass


ns = dict(ip_address=ip_address, CoordinatorEntity=CoordinatorEntity,
          SensorEntity=SensorEntity, FritzBoxDataUpdateCoordinator=object,
          DeviceInfo=dict, DOMAIN="fritzbox_network_insight")
nodes = [node for node in TREE.body if getattr(node, "name", "") in
         {"_host_ip", "FritzBoxHostIpSensor"}]
exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), ns)
host_ip = ns["_host_ip"]
Sensor = ns["FritzBoxHostIpSensor"]


class HostIpTests(unittest.TestCase):
    def test_reported_address_even_when_offline(self):
        self.assertEqual(host_ip({"ip_address": "192.168.178.23", "active": False}),
                         "192.168.178.23")
        self.assertEqual(host_ip({"ip_address": "fd00::1"}), "fd00::1")

    def test_missing_invalid_unspecified(self):
        for host in (None, {}, {"ip_address": ""}, {"ip_address": "invalid"},
                     {"ip_address": "0.0.0.0"}, {"ip_address": "::"}):
            self.assertIsNone(host_ip(host))

    def test_stable_identity_on_address_change(self):
        mac = "AA:BB:CC:DD:EE:FF"
        coordinator = SimpleNamespace(data={mac: {"ip_address": "192.168.1.23"}})
        sensor = Sensor(coordinator, mac)
        self.assertEqual(sensor.native_value, "192.168.1.23")
        self.assertEqual(sensor._attr_unique_id, "host_aabbccddeeff_ip_address")
        coordinator.data[mac]["ip_address"] = "192.168.1.24"
        self.assertEqual(sensor.native_value, "192.168.1.24")
        coordinator.data = {}
        self.assertIsNone(sensor.native_value)

    def test_registration_at_start_and_later_scan(self):
        setup = next(node for node in TREE.body if getattr(node, "name", "") == "async_setup_entry")
        self.assertTrue(any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                            and node.func.id == "_ip_entities" for node in ast.walk(setup)))
        later = next(node for node in ast.walk(setup) if isinstance(node, ast.FunctionDef)
                     and node.name == "_add_new_hosts")
        self.assertTrue(any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                            and node.func.id == "_ip_entities" for node in ast.walk(later)))
