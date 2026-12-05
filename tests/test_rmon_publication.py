"""Test the passive, cache-only RMON publication independently of Home Assistant."""
import ast
import logging
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

SOURCE = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight/rmon_publication.py"
MAC = "00:11:22:33:44:55"


class PublicationTests(unittest.TestCase):
    def setUp(self):
        tree = ast.parse(SOURCE.read_text())
        node = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "RmonHub")
        self.ns = {"callback": lambda fn: fn, "_LOGGER": logging.getLogger(__name__)}
        exec(compile(ast.Module(body=[node], type_ignores=[]), "<rmon>", "exec"), self.ns)
        self.hub = self.ns[node.name]()

    def cache(self):
        return SimpleNamespace(closed=False, targets=Mock(return_value={MAC: None}),
            snapshot=Mock(return_value={"result": "waiting_for_history"}))

    def test_one_projection_per_key_and_no_redundant_updates(self):
        cache = self.cache()
        self.hub.add("a", cache)
        first, second = Mock(), Mock()
        stop = self.hub.subscribe(None, MAC, 1, first)
        stop2 = self.hub.subscribe(None, MAC, 1, second)
        first.assert_called_once_with({"result": "waiting_for_history"})
        second.assert_called_once_with({"result": "waiting_for_history"})
        cache.snapshot.reset_mock()
        cache.notify()
        cache.snapshot.assert_called_once_with(MAC, 1)
        self.assertEqual(first.call_count, 1)
        cache.snapshot.return_value = {"result": "history_observed", "cache_age_seconds": 1}
        cache.notify()
        self.assertEqual(first.call_args.args[0], {"result": "history_observed"})
        self.assertEqual(second.call_count, 2)
        cache.snapshot.return_value = {"result": "history_observed", "cache_age_seconds": 10}
        cache.notify()
        self.assertEqual(first.call_count, 2)
        stop()
        stop2()
        self.assertFalse(self.hub.subscribers)

    def test_entry_ambiguity_close_unload_and_reload(self):
        a,b = self.cache(),self.cache()
        auto,explicit = Mock(),Mock()
        self.hub.subscribe(None, MAC, 1, auto)
        self.hub.subscribe("a", MAC, 1, explicit)
        self.hub.add("a",a)
        self.assertEqual(auto.call_args.args[0]["result"], "waiting_for_history")
        self.hub.add("b",b)
        self.assertEqual(auto.call_args.args[0]["result"], "invalid_entry")
        self.assertEqual(explicit.call_args.args[0]["result"], "waiting_for_history")
        a.closed=True
        a.notify()
        self.assertEqual(explicit.call_args.args[0]["result"], "invalid_entry")
        self.assertEqual(auto.call_args.args[0]["result"], "waiting_for_history")
        self.hub.remove("a")
        self.hub.remove("b")
        self.assertEqual(auto.call_args.args[0]["result"], "invalid_target")
        self.hub.add("a",self.cache())
        self.assertEqual(explicit.call_args.args[0]["result"], "waiting_for_history")

    def test_different_ports_remain_separate(self):
        cache=self.cache()
        cache.snapshot.side_effect=lambda mac,index: {"result":"history_observed","if_index":index}
        self.hub.add("a",cache)
        a,b=Mock(),Mock()
        self.hub.subscribe("a",MAC,1,a)
        self.hub.subscribe("a",MAC,2,b)
        self.assertEqual(a.call_args.args[0]["if_index"],1)
        self.assertEqual(b.call_args.args[0]["if_index"],2)
