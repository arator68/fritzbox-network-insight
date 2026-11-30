import ast
import asyncio
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

ROOT = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight"

def extract(path, name, parent):
    tree = ast.parse((ROOT / path).read_text())
    setup = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == parent)
    return next(n for n in setup.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name)

class RuntimeTests(unittest.TestCase):
    def test_snmp_change_does_not_reload_but_repeater_change_does(self):
        listener = extract("__init__.py", "options_updated", "async_setup_entry")
        wrapper = ast.parse("def factory(previous_options, coordinator):\n    pass\n")
        wrapper.body[0].body = [listener, ast.Return(value=ast.Name(id="options_updated", ctx=ast.Load()))]
        ns = {"HomeAssistant": object, "ConfigEntry": object}
        exec(compile(ast.fix_missing_locations(wrapper), "<listener>", "exec"), ns)
        coordinator = SimpleNamespace(_snmp_last_attempt=123)
        reload = AsyncMock()
        hass = SimpleNamespace(config_entries=SimpleNamespace(async_reload=reload))
        callback = ns["factory"]({"snmp_devices":{"mac":{"enabled":True}}}, coordinator)
        entry = SimpleNamespace(entry_id="entry", options={"snmp_devices":{"mac":{"enabled":False}}})
        asyncio.run(callback(hass, entry))
        reload.assert_not_awaited()
        self.assertEqual(coordinator._snmp_last_attempt, 0)
        entry.options = {**entry.options, "icmp_devices":["AA:BB:CC:DD:EE:FF"]}
        asyncio.run(callback(hass, entry))
        reload.assert_not_awaited()
        entry.options = {**entry.options, "repeaters":{"host":{}}}
        asyncio.run(callback(hass, entry))
        reload.assert_awaited_once_with("entry")

    def test_manual_runner_reads_current_options(self):
        runner = extract("button.py", "runner", "async_setup_entry")
        ns = {"ManualDiscoveryRunner":lambda adapters: adapters, "SsdpDiscoveryAdapter":lambda: None, "SnmpDiscoveryAdapter":lambda settings: settings,
              "entry":SimpleNamespace(options={"snmp_devices":{"mac":{"enabled":True}}})}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[runner], type_ignores=[])), "<runner>", "exec"), ns)
        self.assertTrue(ns["runner"]()[1]["mac"]["enabled"])
        ns["entry"].options = {"snmp_devices":{"mac":{"enabled":False}}}
        self.assertFalse(ns["runner"]()[1]["mac"]["enabled"])


class AutomaticIdentityTests(unittest.IsolatedAsyncioTestCase):
    async def test_identity_recorded_without_fdb_topology_update(self):
        from unittest.mock import Mock
        tree = ast.parse((ROOT / "coordinator.py").read_text())
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef)
                   and n.name == "FritzBoxDataUpdateCoordinator")
        fn = next(n for n in cls.body if isinstance(n, ast.AsyncFunctionDef)
                  and n.name == "_async_refresh_snmp_topology")
        mac = "AA:BB:CC:DD:EE:FF"
        details = {"sys_descr": "Vendor controller Firmware Ver.1.08", "fdb_status": "unavailable"}
        response = object()
        adapter = SimpleNamespace(async_discover=AsyncMock(return_value=object()), results={mac: details}, responses={mac: response})
        import json
        from datetime import datetime, timezone
        import logging
        from typing import Any
        ns = {"asyncio": asyncio, "json": json, "datetime": datetime,
              "timezone": timezone, "Any": Any, "monotonic": lambda: 1000,
              "SnmpDiscoveryAdapter": lambda configured: adapter,
              "_LOGGER": logging.getLogger(__name__)}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[])),
                     "<automatic identity>", "exec"), ns)
        c = SimpleNamespace(
            entry=SimpleNamespace(options={"snmp_devices": {mac: {"enabled": True}}}),
            _snmp_last_attempt=0, _snmp_scan_lock=asyncio.Lock(),
            _record_snmp_identity=Mock(return_value=True),
            _device_status=SimpleNamespace(record_snmp=Mock()),
            _port_status_monitor=SimpleNamespace(record_snapshot=Mock()),
            _topology_refresh=SimpleNamespace(note_attempt=Mock(), resolve_switch=Mock()),
            _async_save_identifications=AsyncMock(),
            async_save_discovery_summary=AsyncMock(),
            async_record_manual_discovery=AsyncMock(),
            fdb_observations={mac: [{"existing": "observation"}]})
        await ns["_async_refresh_snmp_topology"](c, {mac: {"mac": mac}})
        c._device_status.record_snmp.assert_called_once_with(mac, response)
        c._port_status_monitor.record_snapshot.assert_called_once_with(mac, details, {mac: {"mac": mac}})
        c._record_snmp_identity.assert_called_once_with(mac, details)
        c._async_save_identifications.assert_awaited_once()
        c.async_save_discovery_summary.assert_awaited_once()
        c.async_record_manual_discovery.assert_not_awaited()
        self.assertEqual(c.fdb_observations[mac], [{"existing": "observation"}])
