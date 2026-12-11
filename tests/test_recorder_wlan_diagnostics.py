"""Guard the narrow Recorder exclusion and preservation of live diagnostics."""
import ast
from pathlib import Path
from types import SimpleNamespace
from typing import Any
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight/sensor.py"


class RecorderWlanDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        tree = ast.parse(SOURCE.read_text())
        self.cls = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                        and node.name == "FritzBoxHostStatusSensor")

    def test_only_approved_diagnostics_excluded(self):
        node = next(node for node in self.cls.body if isinstance(node, ast.Assign)
                    and any(isinstance(target, ast.Name)
                            and target.id == "_unrecorded_attributes" for target in node.targets))
        ns = {}
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE), "exec"), ns)
        self.assertEqual(ns["_unrecorded_attributes"], frozenset({
            "wlan_details", "ha_registry", "registry_identity_sources",
        }))

    def test_current_wlan_registry_diagnostics_and_connection_attributes_preserved(self):
        node = next(node for node in self.cls.body if isinstance(node, ast.FunctionDef)
                    and node.name == "extra_state_attributes")
        node.decorator_list = []
        ns = {"Any": Any, "avm_lan_metrics": lambda *args: {}}
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE), "exec"), ns)
        mac = "00:11:22:33:44:55"
        rows = [{"field": "wifi_signal_strength", "value": 70, "source": "tr064",
                 "observed_at": "2026-12-08T08:00:00+00:00"}]
        connection = {"connection_type": "wlan", "connections": []}
        online = {"tr064": {"active": True}}
        registry = {"status": "external_registry", "integrations": ["shelly"],
                    "metadata": {"manufacturer": "Shelly", "model": "Plus Plug S"}}
        sources = {"device_model": {"source": "ha_registry", "integrations": ["shelly"]}}
        host = {"mac": mac, "name": "WLAN device", "ip_address": "192.168.1.23",
                "active": True, "interface_type": "802.11",
                "online_observations": online, "ha_registry": registry,
                "registry_identity_sources": sources,
                "device_manufacturer": "Shelly", "device_model": "Plus Plug S",
                "device_software_version": "1.7.0", "device_serial_number": "TEST123"}
        coordinator = SimpleNamespace(
            entry=SimpleNamespace(options={}), device_details={
                mac: SimpleNamespace(values=lambda key: ())},
            get_device_connection_view=lambda key: ({}, connection),
            get_device_wlan_view=lambda key: {"rows": rows})
        sensor = SimpleNamespace(_host=host, _mac=mac, coordinator=coordinator)
        result = ns["extra_state_attributes"](sensor)
        self.assertEqual(result["wlan_details"], rows)
        self.assertEqual(result["connection_details"], connection)
        self.assertEqual(result["online_observations"], online)
        self.assertEqual(result["ha_registry"], registry)
        self.assertEqual(result["registry_identity_sources"], sources)
        self.assertEqual(result["device_manufacturer"], "Shelly")
        self.assertEqual(result["device_model"], "Plus Plug S")
        self.assertEqual(result["device_software_version"], "1.7.0")
        self.assertEqual(result["device_serial_number"], "TEST123")
        self.assertTrue(result["active"])
