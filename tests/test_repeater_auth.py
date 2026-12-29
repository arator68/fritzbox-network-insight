"""Authentication regression tests, without a Home Assistant runtime."""
import ast
import asyncio
import logging
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
from inspect import signature
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
DOMAIN = "fritzbox_network_insight"
FritzAuthorizationError = type("FritzAuthorizationError", (Exception,), {})
FritzSecurityError = type("FritzSecurityError", (Exception,), {})


def load_function(filename, name, ns):
    tree = ast.parse((ROOT / filename).read_text(encoding="utf-8"))
    fn = next(node for node in ast.walk(tree)
              if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
              and node.name == name)
    exec(compile(ast.Module(body=[fn], type_ignores=[]), filename, "exec"), ns)
    return ns[name]


class RepeaterReaderTests(unittest.TestCase):
    def setUp(self):
        self.connection = Mock()
        self.ns = {
            "FritzConnection": Mock(return_value=self.connection),
            "FritzAuthorizationError": FritzAuthorizationError,
            "FritzSecurityError": FritzSecurityError,
            "HTTPError": HTTPError,
            "datetime": datetime, "timezone": timezone,
            "MAX_PAYLOAD_CHARS": 1000000,
            "normalize_mac": lambda mac: mac,
            "_LOGGER": logging.getLogger(__name__),
        }
        self.read = load_function("repeater_raw_store.py", "fetch_repeater_raw", self.ns)
        self.wlan = load_function("wlan_details.py", "fetch_wlan_devices", self.ns)
        self.ns["fetch_wlan_devices"] = Mock(return_value={})
        self.legacy = load_function("repeater_wlan_diagnostics.py",
                                    "fetch_repeater_wlan_diagnostics", self.ns)

    def test_auth_failure_stops_first_action(self):
        for error in (FritzAuthorizationError, FritzSecurityError):
            for reader, args in (
                (self.read, ("repeater", "user", "secret")),
                (self.wlan, ("repeater", "user", "secret")),
                (self.legacy, ("repeater", "user", "secret", "00:11:22:33:44:55")),
            ):
                with self.subTest(error=error, reader=reader.__name__):
                    self.connection.call_action.reset_mock()
                    self.connection.call_action.side_effect = error("rejected")
                    with self.assertRaises(error):
                        reader(*args)
                    self.assertEqual(self.connection.call_action.call_count, 1)

    def test_auth_failure_inside_association_loop_stops_polling(self):
        for error in (FritzAuthorizationError, FritzSecurityError):
            with self.subTest(error=error):
                self.connection.call_action.reset_mock()
                self.connection.call_action.side_effect = [
                    {}, {"NewTotalAssociations": 2}, error("rejected"),
                ]
                with self.assertRaises(error):
                    self.read("repeater", "user", "secret")
                self.assertEqual(self.connection.call_action.call_count, 3)

    def test_unsupported_action_does_not_suspend_other_reads(self):
        def read(service, action, **kwargs):
            if (service, action) == ("WLANConfiguration2", "GetInfo"):
                return {"NewEnable": True}
            raise RuntimeError("unsupported")
        self.connection.call_action.side_effect = read
        with self.assertLogs(__name__, level="DEBUG") as log:
            self.assertIn("WLANConfiguration2",
                          self.read("repeater", "user", "secret")["services"])
        self.assertTrue(any("WLANConfiguration1/GetInfo unavailable (RuntimeError)"
                            in message for message in log.output))
        self.assertFalse(any("unsupported)" in message for message in log.output))
        self.assertGreater(self.connection.call_action.call_count, 1)

    def test_wlan_association_errors_are_logged_and_do_not_stop_later_instances(self):
        def read(service, action, **kwargs):
            if service == "WLANConfiguration1":
                if action == "GetInfo":
                    return {"NewX_AVM-DE_FrequencyBand": "2400"}
                if action == "GetTotalAssociations":
                    return {"NewTotalAssociations": 1}
            if service == "WLANConfiguration2" and action == "GetInfo":
                return {}
            raise RuntimeError("fixture-only-do-not-log")
        self.connection.call_action.side_effect = read
        with self.assertLogs(__name__, level="DEBUG") as log:
            self.assertEqual(self.wlan("repeater", "user", "secret"), {})
        for expected in ("WLANConfiguration1 association index 0 unavailable (RuntimeError)",
                         "WLANConfiguration2 association list unavailable (RuntimeError)",
                         "WLANConfiguration4 device list unavailable (RuntimeError)"):
            self.assertTrue(any(expected in message for message in log.output), expected)
        self.assertFalse(any("fixture-only-do-not-log" in message for message in log.output))

    def test_specific_association_failure_keeps_later_measurement(self):
        self.connection.call_action.side_effect = [RuntimeError("fixture-only-do-not-log"),
                                                  {"NewX_AVM-DE_Speed": 72}, {}]
        with self.assertLogs(__name__, level="DEBUG") as log:
            observed = self.legacy("repeater", "user", "secret", "00:11:22:33:44:55")
        self.assertEqual(observed, {"repeater_tr064_associated_speed_mbps": 72})
        self.assertTrue(any("WLANConfiguration1 specific association unavailable (RuntimeError)"
                            in message for message in log.output))
        self.assertFalse(any("fixture-only-do-not-log" in message for message in log.output))


def settings(host, password="old", **extra):
    return {"host": host, "username": "user", "password": password, **extra}


def options(*configs):
    return {"repeaters": {config["host"]: config for config in configs}}


class RepeaterGuardTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.saved = {}
        self.registry = SimpleNamespace(
            async_create_issue=Mock(), async_delete_issue=Mock(),
            IssueSeverity=SimpleNamespace(ERROR="error"),
        )

        def modern_create_issue(hass, domain, issue_id, *, config_entry_id=None, **kwargs):
            pass

        self.registry.async_create_issue.__signature__ = signature(modern_create_issue)

        def store(hass, version, key):
            async def load():
                return deepcopy(self.saved.get(key))

            async def save(data):
                self.saved[key] = deepcopy(data)

            return SimpleNamespace(async_load=load, async_save=save)

        tree = ast.parse((ROOT / "repeater_auth.py").read_text())
        nodes = [node for node in tree.body
                 if isinstance(node, (ast.FunctionDef, ast.ClassDef))]
        ns = {"asyncio": asyncio, "sha256": sha256, "DOMAIN": DOMAIN,
              "ir": self.registry, "Store": store, "signature": signature}
        exec(compile(ast.Module(body=nodes, type_ignores=[]),
                     "repeater_auth.py", "exec"), ns)
        self.guard_class = ns["RepeaterAuthGuard"]
        self.guard = self.guard_class(None, "entry")
        self.a = settings("a")
        self.b = settings("b")
        self.opts = options(self.a, self.b)

    async def test_persistent_suspension_is_scoped_and_contains_no_credentials(self):
        await self.guard.async_sync(self.opts)
        await self.guard.async_block(self.a, self.opts)
        await self.guard.async_block(self.a, self.opts)
        self.assertTrue(self.guard.blocked(self.a))
        self.assertFalse(self.guard.blocked(self.b))
        self.registry.async_create_issue.assert_called_once()
        self.assertEqual(self.saved[f"{DOMAIN}.repeater_auth.entry"],
                         {"blocked_hosts": ["a"]})
        self.assertEqual(self.registry.async_create_issue.call_args.kwargs[
            "translation_placeholders"], {"host": "a"})
        self.assertEqual(self.registry.async_create_issue.call_args.kwargs[
            "config_entry_id"], "entry")
        issue_id = self.registry.async_create_issue.call_args.args[2]
        restored = self.guard_class(None, "entry")
        await restored.async_sync(self.opts)
        self.assertTrue(restored.blocked(self.a))
        # A previously persisted global issue gets recreated with the same ID
        # and associated entry on startup, without a new login attempt.
        self.assertEqual(self.registry.async_create_issue.call_args.args[2], issue_id)
        self.assertEqual(self.registry.async_create_issue.call_args.kwargs[
            "config_entry_id"], "entry")
        other_entry = self.guard_class(None, "other")
        await other_entry.async_sync(self.opts)
        self.assertFalse(other_entry.blocked(self.a))

    async def test_old_issue_registry_still_creates_global_repair(self):
        def legacy_create_issue(hass, domain, issue_id, *, is_fixable,
                                is_persistent, severity, translation_key,
                                translation_placeholders):
            pass

        self.registry.async_create_issue.__signature__ = signature(legacy_create_issue)
        await self.guard.async_sync(self.opts)
        await self.guard.async_block(self.a, self.opts)
        self.assertTrue(self.guard.blocked(self.a))
        self.registry.async_create_issue.assert_called_once()
        self.assertNotIn("config_entry_id",
                         self.registry.async_create_issue.call_args.kwargs)
        self.assertEqual(self.registry.async_create_issue.call_args.kwargs[
            "translation_key"], "repeater_authentication_failed")

    async def test_only_changed_or_removed_repeater_unblocks(self):
        await self.guard.async_sync(self.opts)
        await self.guard.async_block(self.a, self.opts)
        await self.guard.async_block(self.b, self.opts)
        await self.guard.async_sync({**self.opts, "snmp_devices": {"switch": {}}})
        self.assertTrue(self.guard.blocked(self.a))
        new_a = settings("a", "new")
        await self.guard.async_sync(options(new_a, self.b))
        self.assertFalse(self.guard.blocked(new_a))
        self.assertTrue(self.guard.blocked(self.b))
        self.registry.async_delete_issue.assert_called_once()
        await self.guard.async_sync(options(new_a))
        self.assertFalse(self.guard.blocked(self.b))
        self.assertEqual(self.saved[f"{DOMAIN}.repeater_auth.entry"],
                         {"blocked_hosts": []})

    async def test_obsolete_failure_does_not_block_corrected_settings(self):
        await self.guard.async_sync(self.opts)
        new_a = settings("a", "new")
        await self.guard.async_block(self.a, options(new_a, self.b))
        self.assertFalse(self.guard.blocked(new_a))
        self.registry.async_create_issue.assert_not_called()

    async def test_legacy_and_current_configuration_share_suspension(self):
        legacy = {**self.a, "target_mac": "00:11:22:33:44:55"}
        opts = {**self.opts, "repeater_wlan_diagnostics": legacy}
        await self.guard.async_sync(opts)
        await self.guard.async_block(legacy, opts)
        self.assertTrue(self.guard.blocked(self.a))
        self.assertFalse(self.guard.blocked(self.b))

    async def test_periodic_reads_stop_after_one_rejection_and_resume_after_edit(self):
        calls = []
        clock = [1000.0]
        def fetch(host, username, password, timeout):
            calls.append((host, password))
            if host == "a" and password == "old":
                raise FritzAuthorizationError("rejected")
            return {"observed_at": "now", "services": {}}

        async def execute(fn, *args):
            return fn(*args)

        ns = {
            "monotonic": lambda: clock[0],
            "datetime": datetime, "timezone": timezone, "_LOGGER": Mock(),
            "FritzAuthorizationError": FritzAuthorizationError,
            "FritzSecurityError": FritzSecurityError,
            "fetch_repeater_raw": fetch,
            "fetch_repeater_wlan_diagnostics": Mock(),
        }
        update = load_function("coordinator.py", "_async_optional_repeaters", ns)
        c = SimpleNamespace(
            entry=SimpleNamespace(options=self.opts),
            repeater_auth=self.guard,
            _repeater_diag_last_attempt=0,
            _repeater_raw_last_attempt=0,
            client=SimpleNamespace(timeout=10),
            hass=SimpleNamespace(async_add_executor_job=execute),
            _device_lifecycle_lock=asyncio.Lock(), last_update_success=True,
            data={}, repeater_raw_store=SimpleNamespace(
                update=Mock(), client_values=lambda: {}),
        )
        self.assertEqual(await update(c, {}), "partial")
        clock[0] += 301
        self.assertEqual(await update(c, {}), "partial")
        self.assertEqual(calls, [("a", "old"), ("b", "old"), ("b", "old")])
        c.entry.options = options(settings("a", "new"), self.b)
        clock[0] += 301
        self.assertEqual(await update(c, {}), "completed")
        self.assertEqual(calls[-2:], [("a", "new"), ("b", "old")])
