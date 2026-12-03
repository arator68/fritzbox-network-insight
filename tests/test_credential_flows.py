"""Exercise the actual credential flows without requiring HA runtime."""
import ast
import asyncio
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"


class Marker:
    def __init__(self, key, **kwargs):
        self.key = key
        self.defaults = kwargs


class CredentialsTests(unittest.TestCase):
    def setUp(self):
        tree = ast.parse((ROOT / "config_flow.py").read_text())
        cls = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                   and node.name == "ConfigFlow")
        cls.bases = []
        cls.keywords = []
        cls.body = [node for node in cls.body if isinstance(node, ast.AsyncFunctionDef)
                    and node.name != "async_step_user"]
        self.validate = AsyncMock(return_value=None)
        ns = {"Any": object, "CONF_HOST": "host", "CONF_USERNAME": "username",
              "CONF_PASSWORD": "password", "_async_validate": self.validate,
              "vol": SimpleNamespace(Schema=lambda value: value, Required=Marker),
              "selector": SimpleNamespace(TextSelector=lambda x: x,
                  TextSelectorConfig=lambda **x: x,
                  TextSelectorType=SimpleNamespace(PASSWORD="password")),
              "show_help_form": lambda flow, **kwargs: kwargs}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[cls], type_ignores=[])),
                     "<credential-flow>", "exec"), ns)
        self.flow = ns["ConfigFlow"]()
        self.entry = SimpleNamespace(data={"host": "router.example", "username": "old",
                                           "password": "old-secret", "extra": "keep"},
                                     options={"icmp_mode": "all", "snmp_devices": {"keep": {}}},
                                     entry_id="current", update_listeners=[])
        self.flow.hass = SimpleNamespace(config_entries=SimpleNamespace(async_schedule_reload=Mock()))
        self.flow._get_reauth_entry = Mock(return_value=self.entry)
        self.flow._get_reconfigure_entry = Mock(return_value=self.entry)
        self.flow.async_update_reload_and_abort = Mock(return_value={"type": "abort"})
        self.flow.async_update_and_abort = Mock(return_value={"type": "abort"})

    def test_native_entry_points_do_not_prefill_password(self):
        for reauth in (True, False):
            form = asyncio.run(self.flow.async_step_reauth(self.entry.data) if reauth
                               else self.flow.async_step_reconfigure())
            self.assertEqual(form["step_id"], "reauth_confirm" if reauth else "reconfigure")
            fields = {marker.key: (marker.defaults, value)
                      for marker, value in form["data_schema"].items()}
            self.assertEqual(fields, {"username": ({"default": "old"}, str),
                                      "password": ({}, {"type": "password"})})
        self.validate.assert_not_called()
        self.flow.async_update_reload_and_abort.assert_not_called()

    def test_valid_credentials_update_only_two_fields_of_existing_entry(self):
        for reauth in (True, False):
            data = {"username": " new ", "password": "new-secret", "host": "other-router"}
            result = asyncio.run(self.flow.async_step_reauth_confirm(data) if reauth
                                 else self.flow.async_step_reconfigure(data))
            self.assertEqual(result, {"type": "abort"})
            self.validate.assert_awaited_with(self.flow.hass, {
                **self.entry.data, "username": "new", "password": "new-secret"})
            self.flow.async_update_reload_and_abort.assert_called_with(
                self.entry, data_updates={"username": "new", "password": "new-secret"})
        self.assertEqual(self.entry.data["password"], "old-secret")
        self.assertEqual(self.entry.options["icmp_mode"], "all")

    def test_loaded_entry_uses_update_listener_for_changed_credentials(self):
        self.entry.update_listeners = [object()]
        result = asyncio.run(self.flow.async_step_reconfigure(
            {"username": "new", "password": "new-secret"}))
        self.assertEqual(result, {"type": "abort"})
        self.flow.async_update_and_abort.assert_called_once_with(
            self.entry, data_updates={"username": "new", "password": "new-secret"})
        self.flow.async_update_reload_and_abort.assert_not_called()
        self.flow.hass.config_entries.async_schedule_reload.assert_not_called()

    def test_loaded_entry_with_identical_credentials_schedules_one_reload(self):
        self.entry.update_listeners = [object()]
        result = asyncio.run(self.flow.async_step_reconfigure(
            {"username": "old", "password": "old-secret"}))
        self.assertEqual(result, {"type": "abort"})
        self.flow.async_update_and_abort.assert_called_once()
        self.flow.async_update_reload_and_abort.assert_not_called()
        self.flow.hass.config_entries.async_schedule_reload.assert_called_once_with("current")

    def test_failed_validation_never_updates_or_reloads(self):
        for error in ("invalid_auth", "cannot_connect"):
            self.validate.return_value = error
            for reauth in (True, False):
                data = {"username": "new", "password": "bad-secret"}
                form = asyncio.run(self.flow.async_step_reauth_confirm(data) if reauth
                                   else self.flow.async_step_reconfigure(data))
                self.assertEqual(form["errors"], {"base": error})
                self.assertNotIn("bad-secret", repr(form))
        self.flow.async_update_reload_and_abort.assert_not_called()
        self.flow.async_update_and_abort.assert_not_called()
        self.flow.hass.config_entries.async_schedule_reload.assert_not_called()
