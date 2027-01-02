"""Exercise the passive router publication and independent entry lifecycle."""
import ast
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import logging
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight"


def load_node(file, name, namespace, *, drop_decorators=False):
    tree = ast.parse((ROOT / file).read_text())
    node = next(n for n in tree.body if getattr(n, "name", None) == name)
    if drop_decorators:
        node.decorator_list = []
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(file),"exec"),namespace)
    return namespace[name]


class RouterPublicationTests(unittest.TestCase):
    def setUp(self):
        self.builder = Mock(side_effect=lambda coordinator: deepcopy(coordinator.view))
        namespace = {"callback":lambda fn:fn, "deepcopy":deepcopy,
                     "_LOGGER":logging.getLogger(__name__), "build_snapshot":self.builder}
        load_node("network_center_publication.py","NetworkCenterHub",namespace)
        cls = load_node("router_monitor_publication.py","RouterMonitorHub",namespace)
        self.hub = cls(object())

    def coordinator(self, entry_id, value):
        listeners = []
        def listen(fn):
            listeners.append(fn)
            return lambda:listeners.remove(fn)
        return SimpleNamespace(
            entry=SimpleNamespace(entry_id=entry_id), view={"router_monitor":{"entry_id":entry_id,"data":value}},
            async_add_listener=Mock(side_effect=AssertionError("host listener forbidden")),
            router_monitoring=SimpleNamespace(listeners=listeners,async_add_listener=listen))

    def test_independent_publication_and_multiple_entries(self):
        a = self.coordinator("a",1)
        b = self.coordinator("b",2)
        self.hub.add(a)
        auto, chosen = Mock(),Mock()
        stop = self.hub.subscribe(None,auto)
        stop_chosen = self.hub.subscribe("a",chosen)
        self.builder.assert_called_once_with(a)
        a.router_monitoring.listeners[0]()
        self.assertEqual(chosen.call_count,1)
        a.view["router_monitor"]["data"]=3
        a.router_monitoring.listeners[0]()
        self.assertEqual(chosen.call_count,2)
        self.assertEqual(chosen.call_args_list[0].args[0]["router_monitor"]["data"],1)
        self.hub.add(b)
        self.assertEqual(auto.call_args.args[0],{"error":"entry_multiple"})
        self.assertEqual(chosen.call_count,2)
        self.hub.remove("a")
        self.assertFalse(a.router_monitoring.listeners)
        self.assertEqual(chosen.call_args.args[0],{"error":"missing_data"})
        self.assertEqual(auto.call_args.args[0],b.view)
        self.hub.add(a)
        self.assertEqual(chosen.call_args.args[0],a.view)
        self.assertEqual(len(a.router_monitoring.listeners),1)
        stop(); stop_chosen()
        self.assertFalse(self.hub._subscribers)
        a.async_add_listener.assert_not_called()
        b.async_add_listener.assert_not_called()

    def test_subscription_only_reads_cache(self):
        a=self.coordinator("a",1)
        self.hub.add(a)
        handler=load_node("router_monitor_publication.py","ws_subscribe_router_monitor",
            {"ROUTER_MONITOR_HUB":"hub"},drop_decorators=True)
        connection=SimpleNamespace(send_result=Mock(),send_event=Mock(),subscriptions={})
        handler(SimpleNamespace(data={"hub":self.hub}),connection,{"id":7,"entry_id":"a"})
        connection.send_result.assert_called_once_with(7)
        connection.send_event.assert_called_once_with(7,a.view)
        self.builder.assert_called_once_with(a)
        connection.subscriptions[7]()
        self.assertFalse(self.hub._subscribers)

    def test_builder_never_accesses_topology_or_raw_client(self):
        model=Mock(return_value={"schema_version":1})
        now=datetime.now(timezone.utc)
        monitor=SimpleNamespace(data={"download_rate":0},observed_at=now,last_update_success=True,dsl_error_activity={"crc_local":{"window_count":0}},throughput_history={"window_minutes":60})
        client=SimpleNamespace(router_model="7590 AX",get_router_metrics=Mock(side_effect=AssertionError))
        coordinator=SimpleNamespace(entry=SimpleNamespace(entry_id="a",title="title"),client=client,router_monitoring=monitor)
        fn=load_node("router_monitor_publication.py","build_snapshot",{
            "datetime":datetime,"timezone":timezone,"build_router_monitor":model,
            "DEFAULT_SCAN_INTERVAL":timedelta(seconds=60),"GRACE_SECONDS":30})
        self.assertEqual(fn(coordinator),{"router_monitor":{"schema_version":1}})
        self.assertEqual(model.call_args.kwargs["model"],"FRITZ!Box 7590 AX")
        self.assertIs(model.call_args.kwargs["observed_at"],now)
        self.assertEqual(model.call_args.kwargs["max_age_seconds"],150)
        self.assertEqual(model.call_args.kwargs["error_activity"], monitor.dsl_error_activity)
        self.assertEqual(model.call_args.kwargs["throughput_history"], monitor.throughput_history)
        client.get_router_metrics.assert_not_called()
