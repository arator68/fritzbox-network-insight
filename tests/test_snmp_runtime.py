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
