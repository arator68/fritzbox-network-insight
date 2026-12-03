"""Published device connections are resolved once per publication."""
import ast
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
PKG = "_published_connection_test"
pkg = types.ModuleType(PKG)
pkg.__path__ = [str(ROOT)]
sys.modules[PKG] = pkg
spec = importlib.util.spec_from_file_location(PKG + ".connection_details", ROOT / "connection_details.py")
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
A, B = "00:11:22:33:44:55", "00:11:22:33:44:66"


class PublishedConnectionTests(unittest.TestCase):
    def setUp(self):
        self.hosts = {A: {"interface_type": "Ethernet"}, B: {"interface_type": "802.11"}}
        self.snapshot = {
            "nodes": [{"mac": A, "name": "A"}, {"mac": B, "name": "B"}],
            "mesh_links": [{"source_mac": A, "target_mac": B,
                            "link_type": "WLAN", "link_state": "CONNECTED"}],
            "reachable_via_port": [], "direct_links": [],
        }
        self.cache = module.PublishedConnectionViews()

    def test_one_resolution_per_mac_and_no_resolution_on_sensor_reads(self):
        resolver = module.connection_details
        with patch.object(module, "connection_details", wraps=resolver) as mocked:
            self.cache.publish(self.hosts, self.snapshot)
            self.assertEqual(mocked.call_count, 2)
            for _ in range(100):
                snapshot, view = self.cache.view(A)
                self.assertIs(snapshot, self.snapshot)
                self.assertEqual(view, resolver(A, self.hosts[A], self.snapshot))
                self.assertEqual(self.cache.view(B)[1], resolver(B, self.hosts[B], self.snapshot))
            self.assertEqual(mocked.call_count, 2)

    def test_in_place_host_change_and_new_evidence_publish_together(self):
        self.cache.publish(self.hosts, self.snapshot)
        old = self.cache.view(A)[1]
        self.hosts[A]["interface_type"] = "802.11"
        self.assertEqual(self.cache.view(A)[1]["connection_type"], "lan")
        new = {**self.snapshot, "mesh_links": []}
        self.cache.publish(self.hosts, new)
        self.assertIs(self.cache.view(A)[0], new)
        self.assertEqual(self.cache.view(A)[1]["connection_type"], "wlan")
        self.assertEqual(old["connection_type"], "lan")

    def test_retired_device_not_retained_and_failed_publication_is_atomic(self):
        self.cache.publish(self.hosts, self.snapshot)
        with patch.object(module, "connection_details", side_effect=ValueError("test")):
            with self.assertRaises(ValueError):
                self.cache.publish({B: self.hosts[B]}, {})
        self.assertEqual(self.cache.view(A)[1]["connection_type"], "lan")
        self.cache.publish({B: self.hosts[B]}, self.snapshot)
        self.assertEqual(self.cache.view(A)[1], {})

    def test_manual_publish_before_notification_and_sensor_reads_use_view(self):
        tree = ast.parse((ROOT / "coordinator.py").read_text())
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "FritzBoxDataUpdateCoordinator")
        manual = next(n for n in cls.body if isinstance(n, ast.AsyncFunctionDef)
                      and any(isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                              and c.func.attr == "async_update_listeners" for c in ast.walk(n)))
        calls = sorted((n.lineno, n.func.attr) for n in ast.walk(manual)
                       if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                       and n.func.attr in {"_publish_connection_views", "async_update_listeners"})
        self.assertEqual([name for _, name in calls], ["_publish_connection_views", "async_update_listeners"])
        for path, class_name, method in (
            ("device_connection_sensors.py", "FritzBoxDeviceConnectionSensor", "_reading"),
            ("sensor.py", "FritzBoxHostStatusSensor", "extra_state_attributes"),
        ):
            tree = ast.parse((ROOT / path).read_text())
            cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == class_name)
            fn = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == method)
            attrs = {n.attr for n in ast.walk(fn) if isinstance(n, ast.Attribute)}
            self.assertIn("get_device_connection_view", attrs)
            self.assertNotIn("get_combined_topology_snapshot", attrs)
