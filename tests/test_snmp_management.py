"""Exercise the actual options methods without requiring Home Assistant."""
import ast
import asyncio
import runpy
from pathlib import Path
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight"

class Marker:
    def __init__(self, name, **kwargs):
        self.name = name

class Vol:
    Required = Optional = Marker
    Schema = staticmethod(lambda value: value)
    In = staticmethod(lambda value: value)

selector = SimpleNamespace(
    TextSelector=lambda value: value,
    TextSelectorConfig=lambda **kwargs: kwargs,
    TextSelectorType=SimpleNamespace(PASSWORD="password"),
    SelectSelector=lambda value: value,
    SelectSelectorConfig=lambda **kwargs: kwargs,
    SelectSelectorMode=SimpleNamespace(LIST="list", DROPDOWN="dropdown"),
)
tree = ast.parse((ROOT / "config_flow.py").read_text())
original = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "SnmpOptionsFlow")
methods = [n for n in original.body if isinstance(n, ast.AsyncFunctionDef) or isinstance(n, ast.FunctionDef) if "snmp" in n.name]
cls = ast.ClassDef(name="Flow", bases=[], keywords=[], body=methods, decorator_list=[])
help_module = runpy.run_path(str(ROOT / "configuration_help.py"))
ns = {"vol": Vol, "selector": selector,
      "show_help_form": help_module["show_help_form"]}
exec(compile(ast.fix_missing_locations(ast.Module(body=[cls], type_ignores=[])), "<options>", "exec"), ns)

class SnmpManagementTests(unittest.TestCase):
    def setUp(self):
        self.mac = "00:11:22:33:44:55"
        self.old = {"username":"admin", "auth_password":"auth-secret", "priv_password":"priv-secret", "auth_protocol":"MD5", "priv_protocol":"DES"}
        self.flow = ns["Flow"]()
        self.flow.config_entry = SimpleNamespace(options={"snmp_devices":{self.mac:dict(self.old)}, "repeaters":{"keep":{}}})
        self.flow._snmp_hosts = lambda: {self.mac:{"name":"Printer"}}
        self.flow.async_create_entry = lambda **kwargs: kwargs["data"]
        self.flow.async_show_form = lambda **kwargs: kwargs
        self.flow._editing_snmp_mac = self.mac

    def test_edit_preserves_passwords_and_other_options(self):
        result = asyncio.run(self.flow.async_step_snmp_edit({"snmp_username":"admin", "auth_protocol":"MD5", "priv_protocol":"DES", "enabled":True}))
        self.assertEqual(result["snmp_devices"][self.mac], self.old)
        self.assertEqual(result, self.flow.config_entry.options)
        self.assertEqual(result["repeaters"], {"keep":{}})

    def test_legacy_config_without_enabled_flag_disables_without_losing_credentials(self):
        form = asyncio.run(self.flow.async_step_snmp({"action": "disable"}))
        self.assertEqual(form["step_id"], "snmp_target")
        self.assertEqual(self.flow.config_entry.options["snmp_devices"][self.mac], self.old)
        result = asyncio.run(self.flow.async_step_snmp_target({"mac": self.mac}))
        self.assertEqual(result["snmp_devices"][self.mac], {**self.old, "enabled": False})
        self.assertEqual(result["repeaters"], {"keep": {}})

    def test_remove_preserves_other_options(self):
        form = asyncio.run(self.flow.async_step_snmp({"action": "remove"}))
        self.assertEqual(form["step_id"], "snmp_target")
        self.assertEqual(self.flow.config_entry.options["snmp_devices"][self.mac], self.old)
        result = asyncio.run(self.flow.async_step_snmp_target({"mac": self.mac}))
        self.assertEqual(result["snmp_devices"], {})
        self.assertEqual(result["repeaters"], {"keep": {}})

    def test_enable_preserves_credentials_and_other_options(self):
        self.flow.config_entry.options["snmp_devices"][self.mac]["enabled"] = False
        form = asyncio.run(self.flow.async_step_snmp({"action": "enable"}))
        self.assertEqual(form["step_id"], "snmp_target")
        result = asyncio.run(self.flow.async_step_snmp_target({"mac": self.mac}))
        self.assertEqual(result["snmp_devices"][self.mac], {**self.old, "enabled": True})
        self.assertEqual(result["repeaters"], {"keep": {}})

    def test_changed_username_preserves_passwords(self):
        result = asyncio.run(self.flow.async_step_snmp_edit({"snmp_username":"new-user", "auth_protocol":"MD5", "priv_protocol":"DES", "enabled":True}))
        self.assertEqual(result["snmp_devices"][self.mac], {**self.old,"username":"new-user","enabled":True})

    def test_connection_test_uses_coordinator_guard_and_reports_busy(self):
        self.flow.config_entry.entry_id = "entry"
        self.flow._testing_snmp_mac = self.mac
        coordinator = object()
        self.flow.hass = SimpleNamespace(data={"fritzbox_network_insight": {"entry": coordinator}})
        class Deferred(Exception):
            pass
        class TargetChanged(Exception):
            pass
        read = AsyncMock(return_value="ok")
        async def guarded(c, mac, host, config, operation, *, timeout, kind):
            self.assertEqual(timeout, 12)
            self.assertEqual(kind, "config_test")
            self.assertIs(c, coordinator)
            self.assertEqual(mac, self.mac)
            self.assertEqual(config, self.old)
            return await operation()
        fake_guard = AsyncMock(side_effect=guarded)
        with patch.dict(ns, {"DOMAIN": "fritzbox_network_insight",
                "async_guarded_snmp": fake_guard, "async_test_connection": read,
                "SnmpDeferred": Deferred, "SnmpTargetChanged": TargetChanged,
                "Kind": SimpleNamespace(CONFIG_TEST="config_test")}):
            form = asyncio.run(self.flow.async_step_snmp_test())
            self.assertEqual(form["step_id"], "snmp_test")
            read.assert_awaited_once()
            read.reset_mock()
            fake_guard.side_effect = Deferred
            form = asyncio.run(self.flow.async_step_snmp_test())
            self.assertEqual(form["errors"], {"base": "snmp_busy"})
            fake_guard.side_effect = TargetChanged
            form = asyncio.run(self.flow.async_step_snmp_test())
            self.assertEqual(form["errors"], {"base": "snmp_target_changed"})
            read.assert_not_awaited()
