"""Exercise cached Network Center push lifecycle without Home Assistant."""
import ast
from copy import deepcopy
import logging
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight"
SOURCE = ROOT / "network_center_publication.py"


class PublicationTests(unittest.TestCase):
    def setUp(self):
        tree = ast.parse(SOURCE.read_text())
        cls = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                   and node.name == "NetworkCenterHub")
        self.builder = Mock(side_effect=lambda hass, coordinator: coordinator.view)
        ns = {"deepcopy": deepcopy, "callback": lambda fn: fn,
              "build_snapshot": self.builder, "_LOGGER": logging.getLogger(__name__)}
        exec(compile(ast.Module(body=[cls], type_ignores=[]), "<publication>", "exec"), ns)
        self.hub = ns[cls.name](object())

    def coordinator(self, entry_id, value):
        c = SimpleNamespace(entry=SimpleNamespace(entry_id=entry_id),
                            view={"network_center": {"nodes": [value]}},
                            listeners=[])
        def add(listener):
            c.listeners.append(listener)
            return lambda: c.listeners.remove(listener)
        c.async_add_listener = add
        return c

    def test_one_projection_per_publication_independent_of_card_count(self):
        c = self.coordinator("a", "initial")
        self.hub.add(c)
        self.assertEqual(self.builder.call_count, 1)
        first, second = Mock(), Mock()
        stop_first = self.hub.subscribe("a", first)
        stop_second = self.hub.subscribe(None, second)
        self.assertEqual(self.builder.call_count, 1)
        first.assert_called_once_with(c.view)
        second.assert_called_once_with(c.view)
        c.listeners[0]()
        self.assertEqual(self.builder.call_count, 2)
        self.assertEqual(first.call_count, 1)
        c.view["network_center"]["nodes"].append("new")
        c.listeners[0]()
        self.assertEqual(self.builder.call_count, 3)
        self.assertEqual(first.call_count, 2)
        self.assertEqual(second.call_count, 2)
        self.assertEqual(first.call_args_list[0].args[0]["network_center"]["nodes"], ["initial"])
        stop_first()
        c.view["network_center"]["nodes"].append("later")
        c.listeners[0]()
        self.assertEqual(first.call_count, 2)
        self.assertEqual(second.call_count, 3)
        stop_second()
        self.assertFalse(self.hub._subscribers)

    def test_unload_reload_and_multiple_entries(self):
        a, b = self.coordinator("a", "A"), self.coordinator("b", "B")
        auto, selected = Mock(), Mock()
        self.hub.subscribe(None, auto)
        self.hub.subscribe("a", selected)
        auto.assert_called_once_with({"error": "missing_data"})
        self.hub.add(a)
        self.assertEqual(auto.call_args.args[0], a.view)
        self.assertEqual(selected.call_args.args[0], a.view)
        self.hub.add(b)
        self.assertEqual(auto.call_args.args[0], {"error": "entry_multiple"})
        self.assertEqual(selected.call_count, 2)
        self.hub.remove("a")
        self.assertFalse(a.listeners)
        self.assertEqual(auto.call_args.args[0], b.view)
        self.assertEqual(selected.call_args.args[0], {"error": "missing_data"})
        self.hub.remove("b")
        self.assertFalse(b.listeners)
        self.assertEqual(auto.call_args.args[0], {"error": "missing_data"})
        replacement = self.coordinator("a", "A again")
        self.hub.add(replacement)
        self.assertEqual(auto.call_args.args[0], replacement.view)
        self.assertEqual(selected.call_args.args[0], replacement.view)

    def test_snapshot_failure_and_recovery(self):
        c = self.coordinator("a", "A")
        self.hub.add(c)
        receive = Mock()
        self.hub.subscribe("a", receive)
        self.builder.side_effect = RuntimeError("projection failed")
        with self.assertLogs(__name__, "ERROR"):
            c.listeners[0]()
        self.assertEqual(receive.call_args.args[0], {"error": "missing_data"})
        self.builder.side_effect = lambda hass, coordinator: coordinator.view
        c.listeners[0]()
        self.assertEqual(receive.call_args.args[0], c.view)

    def test_snapshot_builder_passes_matching_wlan_views(self):
        tree = ast.parse(SOURCE.read_text())
        fn = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                  and node.name == "build_snapshot")
        published = {"A": {"rows": [], "metadata": {}, "metrics": {}}}
        coordinator = SimpleNamespace(data={"A": {}}, entry=object(), device_details={},
                        mesh_topology={}, get_combined_topology_snapshot=Mock(return_value={}),
                        get_published_wlan_views=Mock(return_value=published))
        builder = Mock(return_value={"nodes": [{"mac": "A", "map_icon_source": "vesync_runtime"}]})
        status = {"snmp": {"state": "success"}}
        reader = Mock(return_value=status)
        registry = SimpleNamespace(async_get_entity_id=Mock(return_value=None))
        ns = {"er": SimpleNamespace(async_get=lambda hass: registry), "DOMAIN": "test",
              "router_mac": lambda *args: None, "build_network_center": builder,
              "read_map_status": reader, "read_vesync_map_identity": Mock(return_value={"A": {"icon": "humidifier", "model": "Classic300S"}}),
              "_LOGGER": logging.getLogger(__name__), "logging": logging}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), "<snapshot>", "exec"), ns)
        with self.assertLogs(__name__, "DEBUG") as logs:
            result = ns[fn.name](object(), coordinator)
        self.assertIn("candidates=1 matched_hosts=1 rendered=1", " ".join(logs.output))
        self.assertEqual(result["network_center"]["network_status"], status)
        reader.assert_called_once_with(coordinator)
        self.assertIs(builder.call_args.kwargs["wlan_views"], published)
        self.assertEqual(builder.call_args.kwargs["vesync_identity"], {"A": {"icon": "humidifier", "model": "Classic300S"}})
        ns["read_vesync_map_identity"].assert_called_once()
        coordinator.get_published_wlan_views.assert_called_once_with()

    def test_coordinator_reuses_wlan_views_only_on_success(self):
        tree = ast.parse((ROOT / "coordinator.py").read_text())
        cls = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                   and node.name == "FritzBoxDataUpdateCoordinator")
        fn = next(node for node in cls.body if isinstance(node, ast.FunctionDef)
                  and node.name == "get_published_wlan_views")
        ns = {}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), "<coordinator>", "exec"), ns)
        cache = Mock()
        coordinator = SimpleNamespace(last_update_success=False, data={}, device_details={},
                                      mesh_topology={}, _wlan_views=cache)
        self.assertIsNone(ns[fn.name](coordinator))
        cache.for_snapshot.assert_not_called()
        coordinator.last_update_success = True
        self.assertIs(ns[fn.name](coordinator), cache.for_snapshot.return_value)
        cache.for_snapshot.assert_called_once_with(
            coordinator.data, coordinator.device_details, coordinator.mesh_topology)

    def test_subscription_handler_only_reads_cached_projection(self):
        tree = ast.parse(SOURCE.read_text())
        fn = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                  and node.name == "ws_subscribe_network_center")
        fn.decorator_list = []
        ns = {"NETWORK_CENTER_HUB": "hub"}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), "<ws>", "exec"), ns)
        c = self.coordinator("a", "A")
        self.hub.add(c)
        connection = SimpleNamespace(send_result=Mock(), send_event=Mock(), subscriptions={})
        ns[fn.name](SimpleNamespace(data={"hub": self.hub}), connection,
                    {"id": 3, "entry_id": "a"})
        connection.send_result.assert_called_once_with(3)
        connection.send_event.assert_called_once_with(3, c.view)
        self.assertEqual(self.builder.call_count, 1)
        connection.subscriptions[3]()
        self.assertFalse(self.hub._subscribers)
