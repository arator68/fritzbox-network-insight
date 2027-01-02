"""Check entry-scoped cleanup and masked initial password without HA runtime."""
import ast
import asyncio
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
DOMAIN = "fritzbox_network_insight"
RMON_HUB = "_fritzbox_network_insight_rmon_hub"
HEALTH_HUB = "_fritzbox_network_insight_health_hub"
ROUTER_MONITOR_HUB = "_fritzbox_network_insight_router_monitor_hub"


def load_function(name, namespace, *, drop_imports=False):
    tree = ast.parse((ROOT / "__init__.py").read_text())
    node = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == name)
    if drop_imports:
        node.body = [n for n in node.body if not isinstance(n, ast.ImportFrom)]
    module = ast.Module(body=[node], type_ignores=[])
    namespace.update({"HomeAssistant": object, "ConfigEntry": object,
                      "DOMAIN": DOMAIN, "RMON_HUB": RMON_HUB, "HEALTH_HUB": HEALTH_HUB,
                      "ROUTER_MONITOR_HUB": ROUTER_MONITOR_HUB,
                      "_LOGGER": Mock(), "PLATFORMS": ["sensor", "button"]})
    exec(compile(ast.fix_missing_locations(module), "<lifecycle>", "exec"), namespace)
    return namespace[name]


class ReleaseLifecycleTests(unittest.TestCase):
    def test_removal_deletes_only_current_entry_stores(self):
        keys = []
        def store(hass, version, key):
            keys.append(key)
            return SimpleNamespace(async_remove=AsyncMock())
        remove_cards = AsyncMock()
        hass = object()
        guard = SimpleNamespace(async_sync=AsyncMock())
        guard_factory = Mock(return_value=guard)
        remove = load_function("async_remove_entry", {
            "Store": store, "async_remove_card_resources": remove_cards,
            "RepeaterAuthGuard": guard_factory,
        }, drop_imports=True)
        asyncio.run(remove(hass, SimpleNamespace(entry_id="current")))
        remove_cards.assert_awaited_once_with(hass)
        guard_factory.assert_called_once_with(hass, "current")
        guard.async_sync.assert_awaited_once_with({})
        self.assertEqual(set(keys), {f"{DOMAIN}.{kind}.current" for kind in (
            "identifications", "topology", "fdb", "port_history", "discovery_results", "switch_ports", "dns_identity", "health_history", "repeater_auth")})
        self.assertEqual(len(keys), 9)

    def test_last_unload_removes_all_registered_services(self):
        current = SimpleNamespace(snmp_dispatch=SimpleNamespace(close=AsyncMock()),
                                  priority_icmp=SimpleNamespace(async_close=AsyncMock()))
        hass = SimpleNamespace(data={DOMAIN: {"current": current}},
                               config_entries=SimpleNamespace(async_unload_platforms=AsyncMock(return_value=True)),
                               services=SimpleNamespace(async_remove=Mock()))
        unload = load_function("async_unload_entry", {})
        self.assertTrue(asyncio.run(unload(hass, SimpleNamespace(entry_id="current"))))
        current.snmp_dispatch.close.assert_awaited_once_with()
        current.priority_icmp.async_close.assert_awaited_once_with()
        self.assertNotIn(DOMAIN, hass.data)
        tree = ast.parse((ROOT / "__init__.py").read_text())
        registered = {n.args[1].value for n in ast.walk(tree) if isinstance(n, ast.Call)
                      and isinstance(n.func, ast.Attribute) and n.func.attr == "async_register"
                      and len(n.args) >= 2 and isinstance(n.args[1], ast.Constant)}
        removed = {call.args[1] for call in hass.services.async_remove.call_args_list}
        self.assertEqual(removed, registered)

    def test_unload_preserves_other_entry_services(self):
        rmon_hub = Mock()
        health_hub = SimpleNamespace(async_remove=AsyncMock())
        router_hub = Mock()
        current = SimpleNamespace(snmp_dispatch=SimpleNamespace(close=AsyncMock()),
                                  priority_icmp=SimpleNamespace(async_close=AsyncMock()))
        other = SimpleNamespace(snmp_dispatch=SimpleNamespace(close=AsyncMock()),
                                  priority_icmp=SimpleNamespace(async_close=AsyncMock()))
        hass = SimpleNamespace(data={DOMAIN: {"current": current, "other": other},
                                     RMON_HUB: rmon_hub, HEALTH_HUB: health_hub,
                                     ROUTER_MONITOR_HUB: router_hub},
                               config_entries=SimpleNamespace(async_unload_platforms=AsyncMock(return_value=True)),
                               services=SimpleNamespace(async_remove=Mock()))
        unload = load_function("async_unload_entry", {})
        asyncio.run(unload(hass, SimpleNamespace(entry_id="current")))
        current.snmp_dispatch.close.assert_awaited_once_with()
        current.priority_icmp.async_close.assert_awaited_once_with()
        other.snmp_dispatch.close.assert_not_awaited()
        other.priority_icmp.async_close.assert_not_awaited()
        self.assertEqual(set(hass.data[DOMAIN]), {"other"})
        hass.services.async_remove.assert_not_called()
        rmon_hub.remove.assert_called_once_with("current")
        health_hub.async_remove.assert_awaited_once_with("current")
        router_hub.remove.assert_called_once_with("current")

    def test_initial_password_uses_password_selector(self):
        tree = ast.parse((ROOT / "config_flow.py").read_text())
        step = next(n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef)
                    and n.name == "async_step_user")
        matches = [value for n in ast.walk(step) if isinstance(n, ast.Dict)
                   for key, value in zip(n.keys, n.values) if isinstance(key, ast.Call)
                   and key.args and isinstance(key.args[0], ast.Name)
                   and key.args[0].id == "CONF_PASSWORD"]
        self.assertEqual(len(matches), 1)
        self.assertIn("TextSelectorType.PASSWORD", ast.unparse(matches[0]))
