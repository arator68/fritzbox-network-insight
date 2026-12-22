"""Network Health preserves unknowns and never derives live success rates."""
import importlib.util
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
COMP = ROOT / "custom_components/fritzbox_network_insight"
spec = importlib.util.spec_from_file_location("health_view", COMP / "network_health_view.py")
view = importlib.util.module_from_spec(spec)
spec.loader.exec_module(view)


class NetworkHealthTests(unittest.TestCase):
    def test_partial_observations_and_failed_host_scan(self):
        stamp = "2026-12-05T08:00:00+00:00"
        hosts = {
            "A": {"name": "Router", "active": True},
            "B": {"name": "Switch", "device_type": "switch", "active": True},
            "C": {"name": "Other", "device_type": "switch", "active": False},
            "D": {"name": "Wi-Fi", "interface_type": "802.11", "active": True},
            "E": {"name": "Unmeasured", "interface_type": "WLAN", "active": True},
            "F": {"name": "Sleeping", "interface_type": "WLAN", "active": False},
            "G": {"name": "Unmanaged", "device_type": "switch", "active": None},
        }
        records = {"tr064": {"router": {"result": "success", "last_success": stamp}},
                   "fdb": {"B": {"result": "pending", "last_success": stamp},
                           "Z": {"result": "success", "last_success": stamp}},
                   "icmp": {"D": {"result": "no_response"}}}
        signals = {"D": {"quality": "poor", "derived_grade": True,
                         "observation": {"value": -85, "observed_at": stamp}},
                   "F": {"quality": "poor", "observation": {"value": 20}}}
        def snapshot(ok):
            return view.build_health_view(hosts, records, signals, router="A",
                                          scan_ok=ok, enabled_snmp={"B", "C", "Z"})
        h = snapshot(True)
        self.assertEqual(h["components"]["total"], 4)
        self.assertEqual(h["components"]["online"], 2)
        self.assertEqual(h["components"]["offline"], 1)
        self.assertEqual(h["components"]["unknown"], 1)
        self.assertEqual(h["fdb"]["total"], 2)
        self.assertEqual(h["fdb"]["successful"], 0)
        self.assertEqual([x["result"] for x in h["fdb"]["items"]], ["pending", "unknown"])
        self.assertEqual(h["fdb"]["items"][0]["last_success"], stamp)
        self.assertEqual(h["wlan"]["online"], 2)
        self.assertEqual(h["wlan"]["measured"], 1)
        self.assertEqual(h["wlan"]["items"], [{"mac": "D", "name": "Wi-Fi", "value": -85,
                                               "unit": "dBm", "observed_at": stamp}])
        self.assertEqual(next(x for x in h["sources"] if x["source"] == "icmp")["results"], {"no_response": 1})
        failed = snapshot(False)
        self.assertEqual(failed["components"]["unknown"], 4)
        self.assertIsNone(failed["wlan"]["poor"])
        self.assertEqual(failed["wlan"]["items"], [])
        self.assertFalse(failed["host_scan_ok"])

    def test_empty_and_invalid_values(self):
        h = view.build_health_view({}, {}, {}, router=None, scan_ok=True, enabled_snmp=set())
        self.assertEqual(h["router"]["result"], "unknown")
        self.assertEqual(h["fdb"]["total"], 0)
        self.assertTrue(all(x["count"] == 0 for x in h["sources"]))
        self.assertEqual(view._reading({"result": "secret", "duration_seconds": float("nan"),
                                       "last_success": "bad", "password": "private"}),
                         {"result": "unknown"})

    def test_wlan_health_zero_signal_requires_same_read_positive_rate(self):
        import ast
        from math import ceil, isfinite
        from copy import deepcopy
        tree = ast.parse((COMP / "network_center_view.py").read_text())
        fn = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                  and node.name == "_signal")
        scope = {"ceil": ceil, "isfinite": isfinite}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), "<classifier>", "exec"), scope)
        classify = scope["_signal"]
        stamp = "2026-12-06T11:42:25+00:00"
        source = "tr064_repeater:192.0.2.1"
        signal = {"field": "repeater_tr064_wifi_signal_strength", "value": 0,
                  "source": source, "observed_at": stamp}
        speed = {"field": "repeater_tr064_wifi_speed_mbps", "value": 0,
                 "source": source, "observed_at": stamp}
        old_mesh = {"field": "mesh_rx_rcpi_raw", "value": -38, "source": "avm_mesh_radio",
                    "observed_at": "2026-12-06T11:35:46+00:00"}
        rows = [old_mesh, signal, speed]
        original = deepcopy(rows)
        self.assertEqual(classify(rows)["quality"], "poor")
        self.assertIsNone(view.assess_wlan_signal(rows, classify))
        self.assertEqual(rows, original)
        for replacement in ({**speed, "value": 72, "source": "other"},
                            {**speed, "value": 72, "observed_at": old_mesh["observed_at"]},
                            {**speed, "value": 72, "field": "repeater_tr064_wifi_speed_max_mbps"},
                            {**speed, "value": True}, {**speed, "value": float("inf")}):
            self.assertIsNone(view.assess_wlan_signal([old_mesh, signal, replacement], classify))
        self.assertIsNone(view.assess_wlan_signal([signal], classify))
        self.assertIsNone(view.assess_wlan_signal(
            [{**signal, "observed_at": None}, {**speed, "value": 72, "observed_at": None}], classify))
        for field in ("repeater_tr064_wifi_speed_mbps", "repeater_tr064_wifi_speed_rx_mbps"):
            self.assertEqual(view.assess_wlan_signal(
                [old_mesh, signal, {**speed, "field": field, "value": 72}], classify)["quality"], "poor")
        for value in (13, 30, 80):
            self.assertEqual(view.assess_wlan_signal(
                [{**signal, "value": value}, speed], classify)["quality"], "poor" if value < 40 else "good")
        direct = {**signal, "field": "wifi_signal_strength"}
        self.assertIsNone(view.assess_wlan_signal([direct, speed], classify))
        self.assertEqual(view.assess_wlan_signal(
            [direct, {**speed, "field": "wifi_speed_mbps", "value": 72}], classify)["quality"], "poor")
        # A genuine low dBm measurement is not a zero-percent sentinel.
        self.assertEqual(view.assess_wlan_signal(
            [{**old_mesh, "value": -100}], classify)["quality"], "poor")
        self.assertEqual(view.assess_wlan_signal([old_mesh], classify)["quality"], "good")
        health = view.build_health_view(
            {"W": {"active": True, "interface_type": "WLAN"}}, {}, {}, router=None,
            scan_ok=True, enabled_snmp=set())
        self.assertEqual(health["wlan"], {"online": 1, "measured": 0, "poor": 0, "items": []})

    def test_wlan_history_offline_ends_episode_without_recovery_claim(self):
        from datetime import datetime, timedelta, timezone
        from copy import deepcopy
        spec = importlib.util.spec_from_file_location(
            "health_history", COMP / "network_health_history.py")
        history = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(history)
        start = datetime(2026, 12, 6, 11, tzinfo=timezone.utc)
        h = history.HealthHistory()
        online = {"W": {"name": "Client", "active": True, "interface_type": "WLAN"}}
        offline = {"W": {**online["W"], "active": False, "status_active": False,
                         "seen_in_latest_scan": True}}
        poor = {"W": {"quality": "poor", "observation": {"value": 13}}}
        good = {"W": {"quality": "good", "observation": {"value": 80}}}
        def observations(hosts, signals, scan_ok=True):
            health = view.build_health_view(hosts, {}, signals, router=None,
                                            scan_ok=scan_ok, enabled_snmp=set())
            return history.collect_observations(health, signals, hosts=hosts)
        key = ("weak_wifi", "W", "")
        self.assertNotIn(key, observations(offline, {}, False))
        self.assertNotIn(key, observations({}, {}))
        self.assertNotIn(key, observations({"W": {**offline["W"], "seen_in_latest_scan": False}}, {}))
        self.assertNotIn(key, observations({"W": {**offline["W"], "status_active": None}}, {}))
        self.assertNotIn(key, observations({"W": {**offline["W"], "status_active": True}}, {}))
        self.assertFalse(h.observe(observations(online, {}), start))
        self.assertTrue(h.observe(observations(online, poor), start))
        self.assertTrue(h.observe(observations(online, {}), start + timedelta(seconds=60)))
        self.assertEqual(h.snapshot()["unconfirmed"], 1)
        self.assertTrue(h.observe(observations(offline, {}), start + timedelta(seconds=120)))
        item = h.snapshot()["items"][0]
        self.assertEqual(item["state"], "resolved")
        self.assertEqual(item["end_reason"], "device_offline")
        self.assertEqual(item["details"], {"value": 13, "unit": "%"})
        self.assertTrue(item["gap"])
        self.assertNotIn("duration_seconds", item)
        self.assertEqual(history.HealthHistory(deepcopy(h.records)).snapshot()["items"][0], item)
        self.assertFalse(h.observe(observations(offline, {}), start + timedelta(seconds=180)))
        self.assertTrue(h.observe(observations(online, poor), start + timedelta(seconds=240)))
        self.assertTrue(h.observe(observations(online, good), start + timedelta(seconds=300)))
        item = h.snapshot()["items"][0]
        self.assertEqual(item["end_reason"], "signal_recovered")
        self.assertEqual(item["duration_seconds"], 60)
        self.assertEqual(h.snapshot()["total"], 2)
        bad = deepcopy(h.records)
        bad[0]["end_reason"] = ["invalid"]
        self.assertNotIn("end_reason", history.sanitize_records(bad)[0])

    def test_port_counter_continuity_and_projection(self):
        from copy import deepcopy
        model_spec = importlib.util.spec_from_file_location(
            "monitor_model", COMP / "switch_monitoring_model.py")
        model = importlib.util.module_from_spec(model_spec)
        model_spec.loader.exec_module(model)
        fields = model.ERROR_COUNTERS
        def sample(t, values):
            return {"result": "ok", "completed_at": "2026-12-05T08:00:00+00:00",
                    "snmp_agent_uptime_ticks": 100000 + t * 100,
                    "_uptime_sample": t, "_uptime_end_sample": t + 1,
                    "_uptime_end_ticks": 100100 + t * 100,
                    "_sample_times": {field: t + .5 for field in fields},
                    "columns": {field: "ok" for field in fields},
                    "interfaces": [{"if_index": 1, "if_name": "Port 1", "if_type": 6,
                                    "if_connector_present": True, "if_high_speed_mbps": 1000,
                                    "if_admin_status": "up", "if_oper_status": "up",
                                    "if_counter_discontinuity_ticks": 0, "if_last_change_ticks": 1,
                                    **dict(zip(fields, values))}]}
        first = sample(10, [100, 8, 20, 0, 100])
        second = sample(70, [103, 8, 22, 0, 103])
        h = model.CounterHistory()
        self.assertEqual(h.observe("A", "generation", first)["port_error_intervals"], {})
        observed = h.observe("A", "generation", second)
        self.assertEqual(observed["port_error_intervals"][1]["if_in_errors"],
                         {"delta": 3, "sample_seconds": 60.0})
        self.assertEqual(observed["port_error_intervals"][1]["if_out_errors"]["delta"], 0)
        self.assertEqual(observed["port_error_intervals"][1]["dot3_fcs_errors"]["delta"], 3)
        hosts = {"A": {"device_type": "switch", "name": "Switch A"},
                 "B": {"device_type": "switch"}}
        def project(snap):
            return view.build_port_health(hosts, {"A": {
                **snap, "monitoring_refresh_status": "observed"}}, {"A", "B"}, True)
        result = project(observed)
        self.assertEqual((result["warning"], result["unknown_switches"]), (1, 1))
        self.assertEqual(result["items"][0]["counters"]["if_in_discards"]["delta"], 2)
        self.assertTrue(result["items"][0]["complete"])
        unchanged = sample(130, [103, 8, 22, 0, 103])
        self.assertEqual(project(h.observe("A", "generation", unchanged))["ok"], 1)
        reset = sample(190, [0, 8, 22, 0, 103])
        reset["interfaces"][0]["if_counter_discontinuity_ticks"] = 50
        self.assertEqual(project(h.observe("A", "generation", reset))["unknown"], 1)
        for modify in (
            lambda s: s["interfaces"][0].update(if_oper_status="down"),
            lambda s: s["interfaces"][0].update(if_last_change_ticks=99),
            lambda s: s["interfaces"][0].pop("if_counter_discontinuity_ticks"),
            lambda s: s.update(snmp_agent_uptime_ticks=20, _uptime_end_ticks=120),
            lambda s: s["interfaces"][0].update(if_connector_present=False),
        ):
            changed = deepcopy(second)
            modify(changed)
            self.assertEqual(model.derive_snapshot(first, changed)["port_error_intervals"], {})
        decreased = deepcopy(second)
        decreased["interfaces"][0]["if_in_errors"] = 1
        self.assertNotIn("if_in_errors", model.derive_snapshot(first, decreased)["port_error_intervals"][1])
        missing = deepcopy(second)
        missing["columns"]["if_in_errors"] = "timeout"
        partial = model.derive_snapshot(first, missing)
        self.assertFalse(project(partial)["items"][0]["complete"])
        self.assertEqual(h.observe("A", "new-generation", second)["port_error_intervals"], {})
        deferred = {**observed, "monitoring_refresh_status": "deferred_snmp_busy"}
        self.assertEqual(view.build_port_health(hosts, {"A": deferred}, {"A"}, True)["unknown_switches"], 1)
        self.assertEqual(view.build_port_health(hosts, {"A": observed}, {"A"}, False)["warning"], 0)

    def test_freshness_is_per_target_and_source_specific(self):
        from datetime import datetime, timedelta, timezone
        fspec = importlib.util.spec_from_file_location(
            "health_freshness", COMP / "network_health_freshness.py")
        freshness = importlib.util.module_from_spec(fspec)
        fspec.loader.exec_module(freshness)
        now = datetime(2026, 12, 5, 10, tzinfo=timezone.utc)
        def stamp(age):
            return (now - timedelta(seconds=age)).isoformat()
        hosts = {"A": {"device_type": "switch", "name": "Switch A"},
                 "B": {"device_type": "switch", "name": "Switch B"},
                 "C": {"device_type": "printer"}, "D": {"device_type": "switch"}}
        records = {
            "tr064": {"router": {"result": "success", "last_success": stamp(181)}},
            "mesh": {"router": {"result": "success", "last_success": stamp(900)}},
            "snmp": {"A": {"result": "pending", "last_success": stamp(661)},
                     "B": {"result": "success", "last_success": stamp(660)},
                     "D": {"result": "success", "last_success": stamp(0)}},
            "fdb": {"A": {"result": "pending", "last_success": stamp(100)},
                    "B": {"result": "failed", "last_success": stamp(1)}},
            "wlan": {"router": {"result": "no_observations", "last_success": stamp(5000)}},
            "tplink": {"router": {"result": "success", "last_success": stamp(-1)}},
            "icmp": {"A": {"result": "no_response"}},
        }
        def build(when):
            return freshness.build_freshness(hosts, records, {"A", "B", "C", "removed"}, when)
        result = build(now)
        items = {(x["source"], x["target"]): x for x in result["items"]}
        self.assertEqual(items["tr064", "router"]["status"], "stale")
        self.assertEqual(items["mesh", "router"]["status"], "fresh")
        self.assertEqual(items["snmp", "A"]["status"], "stale")
        self.assertTrue(items["snmp", "A"]["pending"])
        self.assertEqual(items["snmp", "B"]["status"], "fresh")
        self.assertEqual(items["snmp", "C"]["status"], "unknown")
        self.assertEqual(items["fdb", "A"]["status"], "pending")
        self.assertEqual(items["fdb", "B"]["status"], "fresh")
        self.assertEqual(items["fdb", "B"]["result"], "failed")
        self.assertEqual(items["wlan", "router"]["status"], "unknown")
        self.assertEqual(items["tplink", "router"]["status"], "unknown")
        self.assertNotIn(("snmp", "D"), items)
        self.assertNotIn(("fdb", "C"), items)
        self.assertNotIn(("snmp", "removed"), items)
        self.assertNotIn(("icmp", "A"), items)
        self.assertEqual(sum(result[k] for k in ("fresh", "stale", "pending", "unknown")), result["total"])
        self.assertGreater(build(now + timedelta(seconds=1))["stale"], result["stale"])
        records["mesh"]["router"]["last_success"] = "invalid"
        self.assertEqual(next(x for x in build(now)["items"] if x["source"] == "mesh")["status"], "unknown")

    def test_observed_link_changes_and_window_expiry(self):
        spec = importlib.util.spec_from_file_location(
            "link_monitor_model", COMP / "switch_monitoring_model.py")
        model = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(model)
        def sample(t, state, *, admin="up", connector=True, name="Port 1"):
            return {"result": "ok", "completed_at": "2026-12-05T08:00:00+00:00",
                    "snmp_agent_uptime_ticks": 100000 + t * 100,
                    "_uptime_sample": t, "_uptime_end_sample": t + 1,
                    "_uptime_end_ticks": 100100 + t * 100,
                    "_sample_times": {"if_oper_status": t + .5},
                    "columns": {"if_admin_status": "ok", "if_oper_status": "ok"},
                    "interfaces": [{"if_index": 1, "if_name": name, "if_type": 6,
                                    "if_connector_present": connector,
                                    "if_admin_status": admin, "if_oper_status": state}]}
        history = model.CounterHistory()
        def observe(t, state, **kwargs):
            return history.observe("A", "generation", sample(t, state, **kwargs))
        def reading(t, state, **kwargs):
            return observe(t, state, **kwargs)["port_link_stability"][1]
        self.assertEqual(reading(10, "up")["status"], "observing")
        self.assertEqual(reading(70, "down")["changes"], 1)
        self.assertEqual(reading(130, "up")["changes"], 2)
        warning = observe(190, "down")
        self.assertEqual(warning["port_link_stability"][1]["status"], "warning")
        self.assertEqual(warning["port_link_stability"][1]["changes"], 3)
        hosts = {"A": {"device_type": "switch", "name": "Switch A"},
                 "B": {"device_type": "switch"}}
        def project(snap):
            return view.build_link_health(hosts, {"A": snap}, {"A", "B"}, True,
                window_seconds=model.LINK_WINDOW_SECONDS,
                warning_changes=model.LINK_WARNING_CHANGES)
        observed = {**warning, "monitoring_refresh_status": "observed"}
        result = project(observed)
        self.assertEqual((result["warning"], result["unknown_switches"]), (1, 1))
        self.assertEqual(result["items"][0]["link"], "down")
        self.assertEqual(result, project(observed))  # Publication never counts a transition.
        self.assertEqual(project({**observed, "monitoring_refresh_status": "deferred_snmp_busy"})["warning"], 0)
        for t in range(250, 851, 60):
            stable = reading(t, "down")
        self.assertEqual((stable["status"], stable["changes"], stable["observed_seconds"]),
                         ("ok", 0, 600))
        self.assertEqual(observe(910, "down", admin="down")["port_link_stability"], {})
        self.assertEqual(reading(970, "up")["changes"], 0)
        self.assertEqual(reading(1030, "down", name="New interface")["changes"], 0)
        self.assertEqual(reading(1300, "up", name="New interface")["observed_seconds"], 0)
        self.assertEqual(observe(1360, "down", connector=False)["port_link_stability"], {})
        self.assertEqual(reading(1420, "up")["changes"], 0)
        missing = sample(1480, "down")
        missing["columns"]["if_oper_status"] = "timeout"
        self.assertEqual(history.observe("A", "generation", missing)["port_link_stability"], {})
        self.assertEqual(reading(1540, "up")["changes"], 0)
        reboot = sample(1600, "down")
        reboot.update(snmp_agent_uptime_ticks=20, _uptime_end_ticks=120)
        self.assertEqual(history.observe("A", "generation", reboot)["port_link_stability"][1]["changes"], 0)
        self.assertEqual(history.observe("A", "changed-target", sample(1660, "up"))["port_link_stability"][1]["changes"], 0)
        history.retain(())
        self.assertEqual(reading(1720, "down")["observed_seconds"], 0)

    def test_topology_conflicts_use_existing_graph_and_current_mesh_only(self):
        spec = importlib.util.spec_from_file_location(
            "health_topology", COMP / "network_health_topology.py")
        topology = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(topology)
        hosts = {"A": {"name": "Client"}, "B": {"name": "Repeater B"},
                 "C": {"name": "Repeater C"}}
        conflict = {"reason": "multiple_wlan_parents", "client_mac": "A",
                    "candidate_parent_macs": ["C", "B", "B"]}
        medium = {"reason": "unknown_mesh_medium", "link": {
            "source_mac": "B", "target_mac": "C", "link_type": "other",
            "link_state": "CONNECTED"}}
        graph = {"conflicts": [conflict, conflict, medium,
            {"reason": "unknown_mesh_medium", "link": {
                "source_mac": "A", "target_mac": "B", "link_state": "DISCONNECTED"}},
            {"reason": "unsupported_reason"}],
            "reachability": [{"source_mac": "B", "target_mac": "A"},
                             {"source_mac": "C", "target_mac": "A"}]}
        freshness = {"items": [{"source": "mesh", "target": "router",
                                "status": "fresh", "result": "success"}]}
        def project(g=graph, fresh=freshness, scan=True):
            return topology.build_topology_health(hosts, g, fresh, scan, unresolved_count=2)
        result = project()
        self.assertEqual((result["status"], result["warning"], result["info"], result["unresolved"]),
                         ("warning", 1, 1, 2))
        self.assertEqual(result["items"][0]["parents"], [
            {"mac": "B", "name": "Repeater B"}, {"mac": "C", "name": "Repeater C"}])
        self.assertEqual(result["items"][1]["severity"], "info")
        self.assertEqual(project({"conflicts": [], "reachability": graph["reachability"]})["warning"], 0)
        self.assertEqual(project({"conflicts": []})["status"], "info")
        self.assertEqual(topology.build_topology_health(
            hosts, {"conflicts": []}, freshness, True, unresolved_count=0)["status"], "ok")
        for state, outcome in (("stale", "success"), ("fresh", "failed"), ("pending", "pending")):
            invalid = {"items": [{"source": "mesh", "target": "router",
                                  "status": state, "result": outcome}]}
            self.assertEqual(project(fresh=invalid)["status"], "unknown")
            self.assertIsNone(project(fresh=invalid)["warning"])
        self.assertEqual(project(scan=False)["items"], [])
        self.assertEqual(project(g=None)["status"], "unknown")
        class Coordinator:
            def __init__(self):
                self.snapshot = {"mesh_unresolved_link_count": 0}
                self.calls = 0
            def get_combined_topology_snapshot(self):
                return self.snapshot
            def get_internal_topology_graph(self):
                self.calls += 1
                return graph
        coordinator = Coordinator()
        cache = topology.TopologyConflictCache()
        cache.project(coordinator, hosts, freshness, True)
        cache.project(coordinator, hosts, freshness, True)
        self.assertEqual(coordinator.calls, 1)
        cache.project(coordinator, hosts, freshness, False)
        self.assertEqual(coordinator.calls, 1)
        coordinator.snapshot = {"mesh_unresolved_link_count": 1}
        cache.project(coordinator, hosts, freshness, True)
        self.assertEqual(coordinator.calls, 2)

    def test_rmon_health_requires_contiguous_current_completed_buckets(self):
        from copy import deepcopy
        from types import SimpleNamespace
        spec = importlib.util.spec_from_file_location(
            "health_rmon", COMP / "network_health_rmon.py")
        rmon = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rmon)
        now = 1760000000000
        def recording(values, index=1):
            return {"status": 1, "history_index": index, "if_index": 7,
                    "data_source": "1.3.6.1.2.1.2.2.1.1.7", "interval_seconds": 60,
                    "time_axis": "estimated_sys_uptime", "time_diagnostics": {"result": "ok"},
                    "history_columns": {"utilization_raw": "ok"},
                    "points": [{"sample_index": i+1, "timestamp_ms": now-(len(values)-i)*60000,
                                "time_quality": "ok", "utilization_percent": value}
                               for i, value in enumerate(values)]}
        high = recording([80, 81, 92, 83, 84])
        self.assertEqual(rmon.assess_control(high, now)["status"], "warning")
        self.assertEqual(rmon.assess_control(high, now)["coverage_seconds"], 300)
        self.assertEqual(rmon.assess_control(recording([1, 0, 0, 0, 99]), now)["status"], "ok")
        self.assertEqual(rmon.assess_control(recording([99, 99]), now)["status"], "unknown")
        zero = rmon.assess_control(recording([0]*5), now)
        self.assertEqual((zero["status"], zero["mean_percent"]), ("ok", 0))
        self.assertIsNone(rmon.assess_control(high, now+661000))
        self.assertIsNone(rmon.assess_control(high, now-1))
        gap = deepcopy(high)
        gap["points"].pop(2)
        self.assertEqual(rmon.assess_control(gap, now)["status"], "unknown")
        bad = deepcopy(high)
        bad["points"][-1]["utilization_percent"] = None
        self.assertIsNone(rmon.assess_control(bad, now))
        bad = deepcopy(high)
        bad["history_columns"]["utilization_raw"] = "timeout"
        self.assertIsNone(rmon.assess_control(bad, now))
        bad = deepcopy(high)
        bad["time_axis"] = "sample_index"
        self.assertIsNone(rmon.assess_control(bad, now))
        trailing = deepcopy(high)
        trailing["points"].append({"time_quality": "completion_unconfirmed"})
        self.assertEqual(rmon.assess_control(trailing, now)["status"], "warning")
        hosts = {"A": {"device_type": "switch", "name": "Switch A"},
                 "B": {"device_type": "switch"}, "C": {"device_type": "switch"}}
        controls = {"result": "controls_observed",
                    "columns": {"data_source": "ok", "status": "ok"},
                    "history_controls": [high]}
        cache = SimpleNamespace(closed=False, targets=lambda: {"A": "generation", "B": "generation"},
            generations={"A": "generation", "B": "generation"},
            controls={"A": (1000, controls), "B": (1000, {**controls, "history_controls": []})},
            attempts={}, history={("A", 7): (1000, {"result": "history_observed",
                "time_diagnostics": {"anchor_result": "ok"}, "history_controls": [high]})})
        monitor = {"A": {"monitoring_refresh_status": "observed",
                         "interfaces": {7: {"if_name": "Port 7"}}}}
        def project():
            return rmon.build_rmon_health(hosts, monitor, {"A", "B", "C"}, True,
                cache, now_mono=1100, now_ms=now, control_max_age=1800)
        result = project()
        self.assertEqual((result["warning"], result["without_controls"], result["unknown_switches"]), (1, 1, 1))
        self.assertEqual(result["items"][0]["interface"], "Port 7")
        cache.attempts[("A", 7)] = 1050
        self.assertEqual(project()["unknown"], 1)
        cache.attempts.clear()
        cache.generations["A"] = "old generation"
        self.assertEqual(project()["unknown_switches"], 2)

    def test_history_transitions_restart_and_capacity(self):
        from datetime import datetime, timedelta, timezone
        from copy import deepcopy
        spec = importlib.util.spec_from_file_location(
            "health_history", COMP / "network_health_history.py")
        history = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(history)
        start = datetime(2026, 12, 5, 10, tzinfo=timezone.utc)
        h = history.HealthHistory()
        def obs(status, name="Switch A"):
            return history.collect_observations({"host_scan_ok": True,
                "port_health": {"items": [{"mac": "A", "name": name, "if_index": 1,
                    "interface": "Port 1", "status": status, "counters": {
                        "if_in_errors": {"delta": 3}}}]}}, {})
        self.assertTrue(h.observe(obs("warning"), start))
        self.assertFalse(h.observe(obs("warning", "Renamed"), start + timedelta(seconds=60)))
        self.assertEqual(h.snapshot()["total"], 1)
        self.assertEqual(h.snapshot()["items"][0]["details"], {"if_in_errors": 3})
        self.assertTrue(h.observe({}, start + timedelta(seconds=120)))
        self.assertEqual(h.snapshot()["unconfirmed"], 1)
        self.assertFalse(h.observe(obs("unknown"), start + timedelta(seconds=180)))
        self.assertTrue(h.observe(obs("warning"), start + timedelta(seconds=240)))
        self.assertEqual(h.snapshot()["total"], 1)
        self.assertTrue(h.observe(obs("ok"), start + timedelta(seconds=300)))
        item = h.snapshot()["items"][0]
        self.assertEqual(item["state"], "resolved")
        self.assertTrue(item["gap"])
        self.assertNotIn("duration_seconds", item)
        self.assertTrue(h.observe(obs("warning"), start + timedelta(seconds=360)))
        self.assertTrue(h.observe(obs("ok"), start + timedelta(seconds=420)))
        self.assertEqual(h.snapshot()["items"][0]["duration_seconds"], 60)
        h.observe(obs("warning"), start + timedelta(seconds=480))
        restored = history.HealthHistory(deepcopy(h.records))
        self.assertEqual(restored.snapshot()["unconfirmed"], 1)
        self.assertTrue(restored.observe(obs("warning"), start + timedelta(seconds=540)))
        self.assertEqual(restored.snapshot()["total"], 3)
        restored.observe(obs("ok"), start + timedelta(seconds=600))
        self.assertNotIn("duration_seconds", restored.snapshot()["items"][0])
        self.assertEqual(history.sanitize_records([{"category": [], "state": {}}]), [])
        history.MAX_EPISODES = 2
        limited = history.HealthHistory()
        for i in range(3):
            limited.observe(obs("warning"), start + timedelta(seconds=i*120))
            limited.observe(obs("ok"), start + timedelta(seconds=i*120+60))
        self.assertEqual(limited.snapshot()["total"], 2)
        self.assertEqual(limited.snapshot()["resolved"], 2)

    def test_history_collects_explicit_evidence_only(self):
        spec = importlib.util.spec_from_file_location(
            "health_history", COMP / "network_health_history.py")
        history = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(history)
        health = {"host_scan_ok": True, "router": {"result": "failed"},
                  "components": {"items": [{"mac": "A", "online": False}, {"mac": "B", "online": None}]},
                  "fdb": {"items": [{"mac": "A", "result": "incomplete"}, {"mac": "B", "result": "pending"}]},
                  "wlan": {"items": [{"mac": "W", "value": -85, "unit": "dBm"}]},
                  "freshness": {"items": [{"source": "mesh", "target": "router", "status": "stale"},
                                            {"source": "fdb", "target": "A", "status": "fresh", "result": "failed"}]},
                  "link_stability": {"items": [{"mac": "A", "if_index": 2, "status": "observing"}]},
                  "rmon_utilization": {"items": [{"mac": "A", "if_index": 3, "status": "warning",
                                                  "latest_percent": 85, "coverage_seconds": 300}]},
                  "topology_conflicts": {"status": "unknown"}}
        signals = {"W": {"quality": "poor", "observation": {"value": -85}},
                   "G": {"quality": "good", "observation": {"value": -55}},
                   "M": {"quality": "good", "observation": {"value": None}}}
        rows = history.collect_observations(health, signals)
        self.assertEqual(rows["router_query", "router", ""]["status"], "warning")
        self.assertEqual(rows["component_offline", "A", ""]["status"], "warning")
        self.assertNotIn(("component_offline", "B", ""), rows)
        self.assertNotIn(("fdb_query", "B", ""), rows)
        self.assertEqual(rows["weak_wifi", "W", ""]["status"], "warning")
        self.assertEqual(rows["weak_wifi", "G", ""]["status"], "ok")
        self.assertNotIn(("weak_wifi", "M", ""), rows)
        self.assertNotIn(("freshness", "A", "fdb"), rows)
        self.assertNotIn(("link_stability", "A", "2"), rows)
        self.assertEqual(rows["rmon_utilization", "A", "3"]["status"], "warning")
        self.assertNotIn(("topology_conflicts", "router", ""), rows)
        self.assertNotIn(("weak_wifi", "W", ""), history.collect_observations(
            {**health, "host_scan_ok": False}, signals))

    def test_card_passive_subscription_and_language(self):
        script = r"""
global.HTMLElement=class{attachShadow(){this.shadowRoot={innerHTML:""};}};
global.customElements={get:()=>undefined,define:()=>{}};
global.window={};
const assert=require("node:assert/strict");
const {HealthCard,HealthCardEditor,DISPLAY_OPTIONS,formatTimestamp}=require(process.argv[1]);
const {formatTimestamp:switchTimestamp}=require(require("node:path").join(require("node:path").dirname(process.argv[1]),"fritz-network-insight-switch-card.js"));
const subs=[];
const connection={subscribeMessage:(receive,msg)=>new Promise(resolve=>{
  const sub={receive,msg,stop:0};sub.resolve=()=>resolve(()=>sub.stop++);subs.push(sub);
})};
const flush=async()=>{for(let i=0;i<8;i++)await Promise.resolve();};
(async()=>{
  const card=new HealthCard();
  card.setConfig({entry_id:"one"});card.hass={connection,language:"de"};card.connectedCallback();
  assert.equal(subs.length,1);
  assert.deepEqual(subs[0].msg,{type:"fritzbox_network_insight/subscribe_network_health",entry_id:"one"});
  const health={schema_version:1,host_scan_ok:true,router:{result:"success"},components:{items:[{name:"<router>",online:true}],total:1,online:1,offline:0,unknown:0},fdb:{items:[],total:0,successful:0},wlan:{items:[],online:1,measured:0,poor:0},sources:[]};
  subs[0].receive({network_health:health});
  assert.match(card.shadowRoot.innerHTML,/Netzwerkkomponenten/);
  assert.match(card.shadowRoot.innerHTML,/&lt;router&gt;/);
  card.hass={connection,language:"en"};
  assert.equal(subs.length,1);assert.match(card.shadowRoot.innerHTML,/Network components/);
  const off=Object.fromEntries(DISPLAY_OPTIONS.map(key=>[key,false]));
  const stamp="2026-12-05T12:39:28.123456+00:00";
  const prefs=(language,zone,time_format="language",date_format="language")=>({
    connection,language,locale:{language,time_zone:"server",time_format,date_format},config:{time_zone:zone}
  });
  const cases=[
    [prefs("de-DE","Europe/Berlin","24"),"05.12.2026, 13:39:28"],
    [prefs("en-US","America/New_York","12"),"12/05/2026, 07:39:28 AM"],
    [prefs("en-GB","Europe/London","24"),"05/12/2026, 12:39:28"],
    [prefs("en-US","UTC","24","YMD"),"2026/12/05, 12:39:28"]
  ];
  for(const [profile,expected] of cases){
    assert.equal(formatTimestamp(stamp,profile),expected);
    assert.equal(formatTimestamp(stamp,profile),switchTimestamp(stamp,profile));
  }
  assert.equal(formatTimestamp("2026-07-05T12:39:28Z",cases[0][0]),"05.07.2026, 14:39:28");
  for(const bad of [null,undefined,"","invalid",NaN])assert.equal(formatTimestamp(bad,cases[0][0]),"—");
  const local={...cases[0][0],locale:{...cases[0][0].locale,time_zone:"local"}};
  assert.equal(formatTimestamp(stamp,local),switchTimestamp(stamp,local));
  const fdb=health.fdb;
  health.fdb={items:[{name:"Switch FDB",result:"success",last_success:stamp}],total:1,successful:1};
  subs[0].receive({network_health:health});
  card.setConfig({entry_id:"one",...off,show_fdb_details:true});
  for(const [profile,expected] of cases){
    card.hass=profile;
    assert.ok(card.shadowRoot.innerHTML.includes(expected));
    assert.equal(subs.length,1);
  }
  assert.doesNotMatch(card.shadowRoot.innerHTML,/2026-12-05T12:39:28/);
  health.fdb=fdb;
  subs[0].receive({network_health:health});
  card.hass={connection,language:"en"};
  card.setConfig({entry_id:"one",...off});
  assert.equal(subs.length,1);
  assert.match(card.shadowRoot.innerHTML,/No display sections selected/);
  assert.doesNotMatch(card.shadowRoot.innerHTML,/<section>|class="tiles">/);
  card.setConfig({entry_id:"one",...off,show_components_tile:true});
  assert.match(card.shadowRoot.innerHTML,/class="tiles">/);
  assert.doesNotMatch(card.shadowRoot.innerHTML,/<section>|&lt;router&gt;/);
  card.setConfig({entry_id:"one",...off,show_components_details:true});
  assert.match(card.shadowRoot.innerHTML,/&lt;router&gt;/);
  assert.doesNotMatch(card.shadowRoot.innerHTML,/class="tiles">/);
  for(const key of DISPLAY_OPTIONS){
    card.setConfig({entry_id:"one",...off,[key]:true});
    assert.doesNotMatch(card.shadowRoot.innerHTML,/No display sections selected/);
    assert.equal(subs.length,1);
  }
  health.port_health={total:1,warning:1,unknown:0,partial:0,unknown_switches:0,items:[{name:"Switch A",interface:"Port 1",status:"warning",complete:true,counters:{if_in_errors:{delta:3,sample_seconds:60}}}]};
  subs[0].receive({network_health:health});
  card.setConfig({entry_id:"one",...off,show_port_errors_details:true});
  assert.match(card.shadowRoot.innerHTML,/Switch A/);
  assert.match(card.shadowRoot.innerHTML,/RX errors: \+3 \/ 60 s/);
  assert.doesNotMatch(card.shadowRoot.innerHTML,/class="tiles">/);
  card.setConfig({entry_id:"one",...off,show_port_errors_tile:true});
  assert.match(card.shadowRoot.innerHTML,/Port errors and discards/);
  assert.doesNotMatch(card.shadowRoot.innerHTML,/Switch A/);
  assert.equal(subs.length,1);
  health.freshness={total:1,stale:1,fresh:0,pending:0,unknown:0,items:[{source:"snmp",target:"A",name:"Switch A",status:"stale",result:"failed",limit_seconds:660}]};
  subs[0].receive({network_health:health});
  card.setConfig({entry_id:"one",...off,show_freshness_details:true});
  assert.match(card.shadowRoot.innerHTML,/Switch A/);
  assert.match(card.shadowRoot.innerHTML,/Stale/);
  assert.match(card.shadowRoot.innerHTML,/Warning threshold: 11 min/);
  assert.match(card.shadowRoot.innerHTML,/Latest query: Failed/);
  assert.doesNotMatch(card.shadowRoot.innerHTML,/class="tiles">/);
  card.setConfig({entry_id:"one",...off,show_freshness_tile:true});
  assert.match(card.shadowRoot.innerHTML,/Data freshness/);
  assert.doesNotMatch(card.shadowRoot.innerHTML,/Switch A/);
  assert.equal(subs.length,1);
  health.link_stability={total:1,warning:1,ok:0,observing:0,unknown:0,unknown_switches:0,window_seconds:600,warning_changes:3,items:[{name:"Switch A",interface:"Port 1",status:"warning",link:"down",changes:3,observed_seconds:180}]};
  subs[0].receive({network_health:health});
  card.setConfig({entry_id:"one",...off,show_link_stability_details:true});
  assert.match(card.shadowRoot.innerHTML,/Switch A/);
  assert.match(card.shadowRoot.innerHTML,/Observed link changes: 3/);
  assert.match(card.shadowRoot.innerHTML,/Time window: 10 min/);
  assert.match(card.shadowRoot.innerHTML,/Disconnected/);
  assert.doesNotMatch(card.shadowRoot.innerHTML,/<div class="tiles">/);
  card.setConfig({entry_id:"one",...off,show_link_stability_tile:true});
  assert.match(card.shadowRoot.innerHTML,/Link stability/);
  assert.doesNotMatch(card.shadowRoot.innerHTML,/Switch A/);
  assert.equal(subs.length,1);
  health.topology_conflicts={status:"warning",warning:1,info:0,unresolved:0,items:[{name:"Client",reason:"multiple_wlan_parents",severity:"warning",parents:[{name:"Repeater B"},{name:"Repeater C"}]}]};
  subs[0].receive({network_health:health});
  card.setConfig({entry_id:"one",...off,show_topology_conflicts_details:true});
  assert.match(card.shadowRoot.innerHTML,/Multiple Wi-Fi access points reported/);
  assert.match(card.shadowRoot.innerHTML,/Repeater B, Repeater C/);
  assert.doesNotMatch(card.shadowRoot.innerHTML,/<div class="tiles">/);
  card.setConfig({entry_id:"one",...off,show_topology_conflicts_tile:true});
  assert.match(card.shadowRoot.innerHTML,/Topology conflicts/);
  assert.doesNotMatch(card.shadowRoot.innerHTML,/Repeater B/);
  assert.equal(subs.length,1);
  health.rmon_utilization={status:"warning",total:1,warning:1,unknown:0,unknown_switches:0,without_controls:0,threshold_percent:80,window_seconds:300,items:[{name:"Switch A",interface:"Port 7",status:"warning",latest_percent:84,peak_percent:92,mean_percent:84,coverage_seconds:300}]};
  subs[0].receive({network_health:health});
  card.setConfig({entry_id:"one",...off,show_rmon_utilization_details:true});
  assert.match(card.shadowRoot.innerHTML,/Switch A/);
  assert.match(card.shadowRoot.innerHTML,/Latest interval: 84 %/);
  assert.match(card.shadowRoot.innerHTML,/Minimum window: 5 min/);
  assert.doesNotMatch(card.shadowRoot.innerHTML,/<div class="tiles">/);
  card.setConfig({entry_id:"one",...off,show_rmon_utilization_tile:true});
  assert.match(card.shadowRoot.innerHTML,/RMON port utilization/);
  assert.doesNotMatch(card.shadowRoot.innerHTML,/Switch A/);
  assert.equal(subs.length,1);
  health.dns={configuration:"success",total:1,successful:0,failed:1,unknown:0,items:[{name:"<DNS server>",address:"192.0.2.2",status:"failed",result:"no_response",response_ms:null}]};
  subs[0].receive({network_health:health});
  card.setConfig({entry_id:"one",...off,show_dns_details:true});
  assert.match(card.shadowRoot.innerHTML,/&lt;DNS server&gt;/);
  assert.match(card.shadowRoot.innerHTML,/No response/);
  assert.doesNotMatch(card.shadowRoot.innerHTML,/<div class="tiles">/);
  card.setConfig({entry_id:"one",...off,show_dns_tile:true});
  assert.match(card.shadowRoot.innerHTML,/DNS servers \(HA\)/);
  assert.doesNotMatch(card.shadowRoot.innerHTML,/&lt;DNS server&gt;/);
  Object.assign(health.dns.items[0],{name:"127.0.0.11",address:"127.0.0.11",local_resolver:true});
  subs[0].receive({network_health:health});
  card.setConfig({entry_id:"one",...off,show_dns_details:true});
  assert.match(card.shadowRoot.innerHTML,/Local DNS resolver\/proxy/);
  assert.match(card.shadowRoot.innerHTML,/Upstream servers not discoverable/);
  health.history={persistent:true,total:1,active:0,unconfirmed:0,resolved:1,items:[{category:"port_health",target:"A",name:"Switch A",interface:"Port 7",state:"resolved",started_at:"2026-12-05T10:00:00+00:00",changed_at:"2026-12-05T10:01:00+00:00",duration_seconds:60,gap:false,details:{if_in_errors:3}}]};
  subs[0].receive({network_health:health});
  card.setConfig({entry_id:"one",...off,show_history_details:true});
  assert.match(card.shadowRoot.innerHTML,/Switch A/);
  assert.match(card.shadowRoot.innerHTML,/Time between detections: 60 s/);
  assert.match(card.shadowRoot.innerHTML,/What happened\?/);
  assert.match(card.shadowRoot.innerHTML,/RX errors: 3/);
  const originalEpisode=health.history.items[0];
  health.history.items=[{...originalEpisode,category:"weak_wifi",name:"Client",details:{value:13,unit:"%"},end_reason:"device_offline"}];
  subs[0].receive({network_health:health});
  assert.match(card.shadowRoot.innerHTML,/Reason ended: Device offline/);
  assert.match(card.shadowRoot.innerHTML,/class="result neutral">Ended/);
  assert.match(card.shadowRoot.innerHTML,/Signal: 13 %/);
  card.hass={connection,language:"de"};
  assert.match(card.shadowRoot.innerHTML,/Grund der Beendigung: Gerät offline/);
  assert.match(card.shadowRoot.innerHTML,/class="result neutral">Beendet/);
  health.history.items[0].end_reason="signal_recovered";
  subs[0].receive({network_health:health});
  assert.match(card.shadowRoot.innerHTML,/Signalqualität wieder ausreichend/);
  card.hass={connection,language:"en"};
  assert.match(card.shadowRoot.innerHTML,/Signal quality recovered/);
  health.history.items=[originalEpisode];
  subs[0].receive({network_health:health});
  // A read-only viewer cannot clear history; admin must confirm an explicit command.
  health.entry_id="one";
  subs[0].receive({network_health:health});
  assert.doesNotMatch(card.shadowRoot.innerHTML,/<button[^>]*history-clear/);
  const calls=[];
  const admin={connection,language:"en",user:{is_admin:true},callWS:async msg=>{calls.push(msg);}};
  card.hass=admin;
  assert.match(card.shadowRoot.innerHTML,/<button[^>]*history-clear/);
  assert.match(card.shadowRoot.innerHTML,/Clear history/);
  window.confirm=()=>false;
  await card._clearHistory();
  assert.equal(calls.length,0);
  window.confirm=()=>true;
  await card._clearHistory();
  assert.deepEqual(calls,[{type:"fritzbox_network_insight/clear_health_history",entry_id:"one"}]);
  card.hass={...admin,language:"de",callWS:async()=>{throw Error("disk");}};
  await card._clearHistory();
  assert.match(card.shadowRoot.innerHTML,/Verlauf konnte nicht dauerhaft gelöscht werden/);
  health.history={...health.history,resolved:0};
  subs[0].receive({network_health:health});
  assert.match(card.shadowRoot.innerHTML,/<button[^>]*history-clear[^>]*disabled/);
  await card._clearHistory();
  assert.equal(calls.length,1);
  health.history={...health.history,resolved:1};
  subs[0].receive({network_health:health});
  card.hass=cases[0][0];
  assert.ok(card.shadowRoot.innerHTML.includes("05.12.2026, 11:00:00"));
  assert.ok(card.shadowRoot.innerHTML.includes("05.12.2026, 11:01:00"));
  // A resolved episode spanning a year boundary must retain both years.
  health.history.items[0].started_at="2025-12-31T22:59:00Z";
  health.history.items[0].changed_at="2026-01-01T00:01:00Z";
  subs[0].receive({network_health:health});
  assert.ok(card.shadowRoot.innerHTML.includes("31.12.2025, 23:59:00"));
  assert.ok(card.shadowRoot.innerHTML.includes("01.01.2026, 01:01:00"));
  card.hass=cases[1][0];
  assert.ok(card.shadowRoot.innerHTML.includes("12/31/2025, 05:59:00 PM"));
  assert.equal(subs.length,1);
  card.hass={connection,language:"en"};
  assert.doesNotMatch(card.shadowRoot.innerHTML,/<div class="tiles">/);
  card.setConfig({entry_id:"one",...off,show_history_tile:true});
  assert.match(card.shadowRoot.innerHTML,/Health history/);
  assert.doesNotMatch(card.shadowRoot.innerHTML,/Switch A/);
  assert.equal(subs.length,1);
  card.setConfig({entry_id:"one",...off,show_status_hints:true});
  assert.match(card.shadowRoot.innerHTML,/Last reported values/);
  global.CustomEvent=class{constructor(type,options){this.type=type;Object.assign(this,options);}};
  const editor=new HealthCardEditor();
  editor._render=()=>{};
  editor._config={type:"custom:fritz-network-insight-health-card",entry_id:"one",other:"keep"};
  editor.dispatchEvent=event=>{editor.event=event;};
  editor._applyValues({show_router_tile:false},["show_router_tile"]);
  assert.deepEqual(editor.event.detail.config,{type:"custom:fritz-network-insight-health-card",entry_id:"one",other:"keep",show_router_tile:false});
  assert.equal(editor.event.type,"config-changed");
  editor._applyValues({title:"My health"},["title","entry_id"]);
  assert.equal(editor._config.entry_id,"one");
  assert.equal(editor._config.show_router_tile,false);
  editor._applyValues({entry_id:"__automatic__"},["entry_id"]);
  assert.equal("entry_id" in editor._config,false);
  global.document={createElement:tag=>({tag})};
  assert.equal(HealthCard.getConfigElement().tag,"fritz-network-insight-health-card-editor");
  card.setConfig({entry_id:"two"});assert.equal(subs.length,2);
  subs[0].receive({network_health:health});assert.equal(card._data,null);
  subs[0].resolve();subs[1].resolve();await flush();assert.equal(subs[0].stop,1);
  subs[1].receive({error:"entry_multiple"});assert.match(card.shadowRoot.innerHTML,/Select an integration entry/);
  card.disconnectedCallback();await flush();assert.equal(subs[1].stop,1);
  subs[1].receive({network_health:health});assert.equal(card._data,null);
})().catch(err=>{console.error(err);process.exitCode=1;});
"""
        path = COMP / "www/fritz-network-insight-health-card.js"
        subprocess.run(["node", "-e", script, str(path)], check=True)
        source = path.read_text()
        card_source, editor_source = source.split("class HealthCardEditor extends HTMLElement", 1)
        for forbidden in ("callService", "callApi", "setTimeout", "setInterval"):
            self.assertNotIn(forbidden, card_source)
        self.assertEqual(card_source.count("callWS("), 1)
        self.assertIn('type:"fritzbox_network_insight/clear_health_history"', card_source)
        self.assertEqual(editor_source.count("callWS("), 1)
        self.assertIn('service:"network_center_entries"', editor_source)
        for forbidden in ("callService", "callApi", "setTimeout", "setInterval"):
            self.assertNotIn(forbidden, editor_source)
        self.assertIn(path.name, (COMP / "__init__.py").read_text())
        self.assertIn("www/" + path.name, (ROOT / "scripts/build_development_release.py").read_text())


class HealthClearCommandTests(unittest.IsolatedAsyncioTestCase):
    async def test_admin_only_and_entry_scoped_clear(self):
        import ast
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, Mock
        tree = ast.parse((COMP / "network_health_publication.py").read_text())
        node = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef)
                    and n.name == "ws_clear_health_history")
        node.decorator_list = []
        ns = {"HEALTH_HUB": "hub", "_LOGGER": Mock()}
        exec(compile(ast.Module(body=[node], type_ignores=[]), "<clear>", "exec"), ns)
        command = ns[node.name]
        hub = SimpleNamespace(async_clear_resolved=AsyncMock(return_value=4))
        hass = SimpleNamespace(data={"hub": hub})
        conn = SimpleNamespace(user=SimpleNamespace(is_admin=False),
                               send_result=Mock(), send_error=Mock())
        msg = {"id": 7, "entry_id": "one"}
        await command(hass, conn, msg)
        hub.async_clear_resolved.assert_not_awaited()
        conn.send_error.assert_called_once_with(7, "unauthorized", "Administrator required")
        conn.user.is_admin = True
        await command(hass, conn, msg)
        hub.async_clear_resolved.assert_awaited_once_with("one")
        conn.send_result.assert_called_once_with(7, {"removed": 4})
        hub.async_clear_resolved.side_effect = KeyError("two")
        await command(hass, conn, {"id": 8, "entry_id": "two"})
        conn.send_error.assert_called_with(8, "not_found", "Integration entry unavailable")
        hub.async_clear_resolved.side_effect = OSError("disk")
        await command(hass, conn, msg)
        conn.send_error.assert_called_with(7, "history_storage_error", "History could not be saved")

    async def test_hub_updates_only_selected_entry_and_keeps_current_health(self):
        import ast
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, Mock
        tree = ast.parse((COMP / "network_health_publication.py").read_text())
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef)
                   and n.name == "NetworkHealthHub")
        node = next(n for n in cls.body if isinstance(n, ast.AsyncFunctionDef)
                    and n.name == "async_clear_resolved")
        ns = {}
        exec(compile(ast.Module(body=[node], type_ignores=[]), "<hub>", "exec"), ns)
        one = SimpleNamespace(async_clear_resolved=AsyncMock(return_value=1),
                              snapshot=Mock(return_value={"resolved": 0, "active": 1}))
        two = SimpleNamespace(async_clear_resolved=AsyncMock())
        hub = SimpleNamespace(history_stores={"one": one, "two": two},
                              snapshots={"one": {"network_health": {
                                  "history": {"resolved": 1, "active": 1}, "components": {"offline": 1}}},
                                  "two": {"network_health": {"history": {"resolved": 2}}}},
                              _notify=Mock())
        self.assertEqual(await ns[node.name](hub, "one"), 1)
        self.assertEqual(hub.snapshots["one"]["network_health"]["history"], {"resolved": 0, "active": 1})
        self.assertEqual(hub.snapshots["one"]["network_health"]["components"], {"offline": 1})
        self.assertEqual(hub.snapshots["two"]["network_health"]["history"], {"resolved": 2})
        two.async_clear_resolved.assert_not_awaited()
        hub._notify.assert_called_once()
