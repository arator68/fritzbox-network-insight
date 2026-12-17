"""Protect live device data, modern DeviceInfo, and reload ownership."""
import ast
import asyncio
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"


def cls(name):
    tree = ast.parse((ROOT / "sensor.py").read_text())
    return next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == name)


class ReleaseWarningTests(unittest.TestCase):
    def test_device_count_keeps_live_list_out_of_recorder(self):
        node = cls("FritzBoxDeviceCountSensor")
        methods = [n for n in node.body if isinstance(n, ast.FunctionDef) and
                   n.name in {"native_value", "extra_state_attributes"}]
        excluded = next(n for n in node.body if isinstance(n, ast.Assign)
                        and any(isinstance(t, ast.Name) and t.id == "_unrecorded_attributes"
                                for t in n.targets))
        fake = ast.ClassDef(name="Sensor", bases=[], keywords=[], body=[excluded, *methods],
                            decorator_list=[])
        ns = {"Any": object}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[fake], type_ignores=[])),
                     "<device-count>", "exec"), ns)
        sensor = ns["Sensor"]()
        sensor.coordinator = SimpleNamespace(data={
            str(i): {"mac": str(i), "name": "Device " + str(i), "ip_address": "192.0.2.1",
                     "active": True, "interface_type": "Ethernet"} for i in range(100)})
        self.assertEqual(sensor.native_value, 100)
        self.assertEqual(len(sensor.extra_state_attributes["devices"]), 100)
        self.assertEqual(sensor._unrecorded_attributes, frozenset({"devices"}))

    def test_device_info_accepts_non_mapping_dataclass(self):
        node = next(n for n in cls("FritzBoxHostStatusSensor").body
                    if isinstance(n, ast.FunctionDef) and n.name == "device_info")
        fake = ast.ClassDef(name="Sensor", bases=[], keywords=[], body=[node], decorator_list=[])
        # A non-mapping stand-in, as in the modern HA DeviceInfo dataclass.
        ns = {"DeviceInfo": SimpleNamespace, "DOMAIN": "fritzbox_network_insight",
              "router_display_name": lambda *args: None,
              "router_identity": lambda *args: {"manufacturer": "AVM", "model": "Router"}}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[fake], type_ignores=[])),
                     "<device-info>", "exec"), ns)
        sensor = ns["Sensor"]()
        sensor._mac = "00:11:22:33:44:55"
        sensor._host = {"name": "Router", "device_manufacturer": "Old",
                        "device_hardware_version": "1", "device_firmware_version": "2",
                        "device_software_version": "3", "device_serial_number": "serial"}
        sensor.coordinator = SimpleNamespace(entry=object(), device_identifications={})
        info = sensor.device_info
        self.assertEqual(info.manufacturer, "AVM")
        self.assertEqual(info.model, "Router")
        self.assertEqual(info.hw_version, "1")
        self.assertEqual(info.sw_version, "3")
        self.assertEqual(info.serial_number, "serial")
        self.assertEqual(info.identifiers, {("fritzbox_network_insight", sensor._mac)})

    def test_listener_handles_credentials_without_reloading_live_options(self):
        tree = ast.parse((ROOT / "__init__.py").read_text())
        setup = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef)
                     and n.name == "async_setup_entry")
        listener = next(n for n in setup.body if isinstance(n, ast.AsyncFunctionDef)
                        and n.name == "options_updated")
        # Extract closure initializers and the actual listener unchanged.
        initializers = [n for n in setup.body if isinstance(n, ast.Assign)
                        and any(isinstance(t, ast.Name) and t.id in
                                {"previous_options", "previous_data"} for t in n.targets)]
        factory = ast.parse("def make(entry, coordinator):\n    return options_updated\n").body[0]
        factory.body = [*initializers, listener, *factory.body]
        ns = {"HomeAssistant": object, "ConfigEntry": object}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[factory], type_ignores=[])),
                     "<listener>", "exec"), ns)
        entry = SimpleNamespace(entry_id="entry", data={"password": "old"}, options={})
        coordinator = SimpleNamespace(_snmp_last_attempt=42, snmp_dispatch=Mock(),
                                      repeater_auth=SimpleNamespace(async_sync=AsyncMock()))
        hass = SimpleNamespace(config_entries=SimpleNamespace(
            async_reload=AsyncMock(), async_schedule_reload=Mock()))
        update = ns["make"](entry, coordinator)
        entry.options = {"snmp_devices": {"switch": {}}}
        asyncio.run(update(hass, entry))
        self.assertEqual(coordinator._snmp_last_attempt, 0)
        coordinator.snmp_dispatch.request_periodic.assert_called_once_with("topology")
        hass.config_entries.async_reload.assert_not_called()
        hass.config_entries.async_schedule_reload.assert_not_called()
        entry.data = {"password": "new"}
        asyncio.run(update(hass, entry))
        hass.config_entries.async_schedule_reload.assert_called_once_with("entry")
        asyncio.run(update(hass, entry))
        hass.config_entries.async_schedule_reload.assert_called_once_with("entry")
        entry.options = {**entry.options, "repeaters": {"repeater": {}}}
        asyncio.run(update(hass, entry))
        hass.config_entries.async_reload.assert_awaited_once_with("entry")
