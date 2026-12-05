"""RMON discovery uses only observed history controls and sample indices."""
import asyncio
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
PKG = "rmon_test"
for name, path in ((PKG, ROOT), (PKG + ".discovery", ROOT / "discovery")):
    module = types.ModuleType(name)
    module.__path__ = [str(path)]
    sys.modules[name] = module
m = importlib.import_module(PKG + ".discovery.rmon")
scheduler = importlib.import_module(PKG + ".snmp_scheduler")
dispatch = importlib.import_module(PKG + ".snmp_dispatch")
guard = importlib.import_module(PKG + ".discovery.snmp_guard")


class RmonTests(unittest.IsolatedAsyncioTestCase):
    async def test_manual_rmon_queues_and_respects_admission_deadline(self):
        mac = "00:11:22:33:44:55"
        ip = "192.168.1.2"
        coordinator = types.SimpleNamespace(
            last_update_success=True,
            data={mac: {"mac": mac, "ip_address": ip, "device_type": "switch"}},
            entry=types.SimpleNamespace(options={"snmp_devices": {mac: {
                "enabled": True, "username": "u", "auth_password": "a",
                "priv_password": "p"}}}),
            _snmp_scan_lock=asyncio.Lock(),
            snmp_topology_pending=Mock(return_value=True))
        coordinator.snmp_dispatch = dispatch.SnmpDispatch(scheduler.EndpointOwners(),
            guard=coordinator._snmp_scan_lock)
        self.addAsyncCleanup(coordinator.snmp_dispatch.close)
        with patch.object(m, "_read_monitoring", AsyncMock(return_value={"result": "history_observed"})) as reader:
            response = await m.async_rmon_diagnostics({"entry": coordinator}, None, mac, 1)
            self.assertEqual(response["result"], "history_observed")
            reader.assert_awaited_once()
            reader.reset_mock()
            async with coordinator._snmp_scan_lock:
                with patch.object(guard, "LOCK_WAIT", .02):
                    response = await m.async_rmon_diagnostics({"entry": coordinator}, None, mac, 1)
                self.assertEqual(response["result"], "snmp_busy")
                reader.assert_not_awaited()
            coordinator.snmp_topology_pending.assert_not_called()
            self.assertFalse(coordinator._snmp_scan_lock.locked())

    async def test_controls_only_never_reads_history(self):
        calls = []
        async def read(base, limit):
            calls.append(base)
            values = {
                m.CONTROL + ".2": [(1, m.IF_INDEX + "49153")],
                m.CONTROL + ".7": [(1, "1")],
            }.get(base, [])
            return [(f"{base}.{i}", value) for i, value in values], "ok" if values else "empty"
        result = await m.collect_rmon(read, controls_only=True)
        self.assertEqual(result["result"], "controls_observed")
        self.assertEqual(result["history_controls"][0]["if_index"], 49153)
        self.assertTrue(all(base.startswith(m.CONTROL + ".") for base in calls))

    async def test_empty_control_table_does_not_probe_samples_or_claim_unsupported(self):
        calls = []
        async def read(base, limit):
            calls.append(base)
            return [], "empty"
        result = await m.collect_rmon(read)
        self.assertEqual(result["result"], "no_readable_history_controls")
        self.assertTrue(all(base.startswith(m.CONTROL + ".") for base in calls))

    async def test_active_history_exact_mapping_and_raw_samples(self):
        columns = {
            m.CONTROL + ".2": [("1", m.IF_INDEX + "49153"), ("2", m.IF_INDEX + "49154")],
            m.CONTROL + ".3": [("1", "130")],
            m.CONTROL + ".4": [("1", "100")],
            m.CONTROL + ".5": [("1", "60")],
            m.CONTROL + ".7": [("1", "1"), ("2", "4")],
            m.HISTORY + ".3": [("1.10", "12000"), ("1.11", "18000"), ("2.10", "12000")],
            m.HISTORY + ".5": [("1.10", "4294967295"), ("1.11", "0")],
        }
        async def read(base, limit):
            rows = [(base + "." + k, v) for k, v in columns.get(base, [])]
            return rows, "ok" if rows else "empty"
        result = await m.collect_rmon(read)
        self.assertEqual(result["result"], "history_observed")
        first, second = result["history_controls"]
        self.assertEqual(first["if_index"], 49153)
        self.assertEqual(first["buckets_granted"], 100)
        self.assertEqual(first["observed_sample_count"], 2)
        self.assertEqual(first["sample_preview"][0]["octets_counter32"], "4294967295")
        self.assertEqual(first["sample_preview"][1]["octets_counter32"], "0")
        self.assertNotIn("rx_rate_mbps", first["sample_preview"][0])
        self.assertNotIn("sample_preview", second)

    async def test_failed_columns_do_not_create_values(self):
        async def read(base, limit):
            if base == m.CONTROL + ".7":
                return [(base + ".1", "1")], "ok"
            return [], "timeout"
        result = await m.collect_rmon(read)
        self.assertEqual(result["result"], "no_readable_history_samples")
        self.assertNotIn("if_index", result["history_controls"][0])

    def test_duplicates_and_nonexact_index_rejected(self):
        base = m.HISTORY + ".3"
        self.assertEqual(m.parse_rows(base, [(base + ".1.2", "1"), (base + ".1.2", "2")],
                                      "uint32", 2), ({}, "ambiguous"))
        self.assertEqual(m.parse_rows(base, [(base + ".1.2.3", "1")], "uint32", 2),
                         ({}, "no_valid_values"))


    def test_graph_points_are_prepared_in_backend_and_counter_wrap_is_not_guessed(self):
        points = m.history_points([
            {"sample_index": 1, "interval_start_ticks": 4294961296,
             "octets_counter32": "54573987", "utilization_raw": 73},
            {"sample_index": 2, "interval_start_ticks": 0,
             "octets_counter32": "0", "utilization_raw": 0},
            {"sample_index": 5, "interval_start_ticks": 18000,
             "octets_counter32": "100", "utilization_raw": 10001},
        ], 60)
        self.assertEqual(points[0]["minimum_rate_mbps"], 7.276532)
        self.assertEqual(points[0]["utilization_percent"], .73)
        self.assertEqual(points[1]["minimum_rate_mbps"], 0)
        self.assertIsNone(points[2]["minimum_rate_mbps"])
        self.assertIsNone(points[2]["utilization_percent"])

    async def test_unconfigured_port_does_not_read_history_table(self):
        calls = []
        async def read(base, limit):
            calls.append(base)
            if base == m.CONTROL + ".2":
                return [(base + ".1", m.IF_INDEX + "49153")], "ok"
            if base == m.CONTROL + ".7":
                return [(base + ".1", "1")], "ok"
            return [], "empty"
        result = await m.collect_rmon(read, if_index=49154)
        self.assertEqual(result["result"], "no_history_for_port")
        self.assertFalse(any(base.startswith(m.HISTORY + ".") for base in calls))

    async def test_selected_port_returns_full_series_and_not_other_port(self):
        async def read(base, limit):
            values = {
                m.CONTROL + ".2": [("1", m.IF_INDEX+"49153"), ("2", m.IF_INDEX+"49154")],
                m.CONTROL + ".5": [("1", "60")],
                m.CONTROL + ".7": [("1", "1"), ("2", "1")],
                m.HISTORY + ".3.1": [(str(n), str(n*6000)) for n in range(1, 131)],
                m.HISTORY + ".5.1": [(str(n), "60000000") for n in range(1, 131)],
            }.get(base, [])
            return [(base+"."+k, v) for k,v in values], "ok" if values else "empty"
        result = await m.collect_rmon(read, if_index=49153)
        self.assertEqual(len(result["history_controls"]), 1)
        row = result["history_controls"][0]
        self.assertEqual(len(row["points"]), 130)
        self.assertEqual(row["points"][0]["minimum_rate_mbps"], 8)
        self.assertEqual(len(row["sample_preview"]), 5)


    async def test_large_table_walk_is_scoped_to_each_selected_recording(self):
        calls = []
        # Twelve full recordings would exceed the global 512-row safety limit.
        # Two recordings belong to the requested port; the rest must not be read.
        async def read(base, limit):
            calls.append((base, limit))
            if base.startswith(m.CONTROL + "."):
                field = base.rsplit(".", 1)[-1]
                values = {
                    "2": [(i, m.IF_INDEX + str(49153 if i in (1, 12) else 49154))
                          for i in range(1, 13)],
                    "3": [(i, "130") for i in range(1, 13)],
                    "4": [(i, "130") for i in range(1, 13)],
                    "5": [(i, "60") for i in range(1, 13)],
                    "7": [(i, "1") for i in range(1, 13)],
                }[field]
                return [(f"{base}.{i}", value) for i, value in values], "ok"
            suffix = base[len(m.HISTORY)+1:].split(".")
            if len(suffix) == 1:
                return [], "row_limit"
            field, index = map(int, suffix)
            self.assertIn(index, (1, 12))
            self.assertEqual(limit, m.MAX_HISTORY_ROWS)
            # One recording's failed counter column must not poison the other.
            if index == 12 and field == 5:
                return [], "row_limit"
            values = {3: lambda n: str(n*6000), 5: lambda n: "60000000",
                      6: lambda n: "100", 15: lambda n: "80"}
            return [(f"{base}.{n}", values[field](n)) for n in range(1, 131)], "ok"
        result = await m.collect_rmon(read, if_index=49153)
        self.assertEqual(result["result"], "history_observed")
        self.assertEqual([r["history_index"] for r in result["history_controls"]], [1, 12])
        self.assertEqual(len([b for b, _ in calls if b.startswith(m.HISTORY+".")]), 8)
        first, second = result["history_controls"]
        self.assertEqual(first["observed_sample_count"], 130)
        self.assertEqual(second["observed_sample_count"], 130)
        self.assertEqual(first["points"][0]["minimum_rate_mbps"], 8)
        self.assertIsNone(second["points"][0]["minimum_rate_mbps"])
        self.assertEqual(second["points"][0]["utilization_percent"], .8)
        self.assertEqual(result["columns"]["octets_counter32"], "mixed")
        self.assertEqual(first["history_columns"]["octets_counter32"], "ok")
        self.assertEqual(second["history_columns"]["octets_counter32"], "row_limit")

    async def test_selected_recording_row_limit_remains_enforced(self):
        async def read(base, limit):
            if base == m.CONTROL + ".2":
                return [(base+".1", m.IF_INDEX+"49153")], "ok"
            if base == m.CONTROL + ".7":
                return [(base+".1", "1")], "ok"
            if base.startswith(m.HISTORY+"."):
                self.assertTrue(base.endswith(".1"))
                self.assertEqual(limit, m.MAX_HISTORY_ROWS)
                return [], "row_limit"
            return [], "empty"
        result = await m.collect_rmon(read, if_index=49153)
        self.assertEqual(result["result"], "no_readable_history_samples")
        self.assertEqual(result["columns"]["interval_start_ticks"], "row_limit")
        self.assertEqual(result["history_controls"][0]["points"], [])

    def test_time_axis_only_for_consistent_recent_epoch(self):
        def data():
            points = m.history_points([
                {"sample_index": 1, "interval_start_ticks": 88000,
                 "octets_counter32": "60000000", "utilization_raw": 100},
                {"sample_index": 2, "interval_start_ticks": 94000,
                 "octets_counter32": "0", "utilization_raw": 0},
            ], 60)
            return {"history_controls": [{"interval_seconds": 60, "points": points,
                                         "time_axis": "sample_index"}]}
        before = (99900, 1700000000, 100, .1)
        after = (100100, 1700000002, 102, .1)
        result = data()
        m.apply_time_axis(result, before, after)
        row = result["history_controls"][0]
        self.assertEqual(row["time_axis"], "estimated_sys_uptime")
        self.assertEqual(row["period_end_ms"]-row["period_start_ms"], 120000)
        self.assertEqual(row["points"][1]["timestamp_ms"]-row["points"][0]["timestamp_ms"], 60000)
        for bad in (None, (10, 1700000002, 102, .1), (100100, 1700000040, 102, .1),
                    (150000, 1700000002, 102, .1)):
            result = data()
            m.apply_time_axis(result, before, bad)
            self.assertEqual(result["history_controls"][0]["time_axis"], "sample_index")
            self.assertNotIn("timestamp_ms", result["history_controls"][0]["points"][0])
        result = data()
        result["history_controls"][0]["points"][0]["interval_start_ticks"] -= 1
        m.apply_time_axis(result, before, after)
        self.assertEqual(result["history_controls"][0]["time_axis"], "sample_index")

    def test_statistics_exclude_missing_but_keep_zero(self):
        stats = m.summarize_points([
            {"minimum_rate_mbps": 0, "utilization_percent": None},
            {"minimum_rate_mbps": 8, "utilization_percent": 1},
            {"minimum_rate_mbps": None, "utilization_percent": 0},
        ])
        self.assertEqual(stats["minimum_rate_mbps"], {"min": 0, "mean": 4, "max": 8, "count": 2})
        self.assertEqual(stats["utilization_percent"]["mean"], .5)


    def test_time_diagnostics_identify_rejection_without_relaxing_checks(self):
        def data(first=88000, last=94000):
            return {"history_controls": [{
                "interval_seconds": 60, "time_axis": "sample_index",
                "points": m.history_points([
                    {"sample_index": 1, "interval_start_ticks": first},
                    {"sample_index": 2, "interval_start_ticks": last},
                ], 60),
            }]}
        before = (99900, 1700000000, 100, .1)
        after = (100100, 1700000002, 102, .1)
        result = data()
        m.apply_time_axis(result, before, after)
        self.assertEqual(result["time_diagnostics"]["anchor_result"], "ok")
        self.assertEqual(result["time_diagnostics"]["after"]["uptime_ticks"], 100100)
        row = result["history_controls"][0]
        self.assertEqual(row["time_diagnostics"]["last_sample_age_seconds"], 61)
        self.assertEqual(row["time_diagnostics"]["result"], "ok")
        for first, last, expected in (
                (97000, 103000, "sample_ahead_of_uptime"),
                (70000, 76000, "last_sample_too_old"),
                (87999, 94000, "sample_spacing_mismatch")):
            result = data(first, last)
            m.apply_time_axis(result, before, after)
            row = result["history_controls"][0]
            self.assertEqual(row["time_diagnostics"]["result"], expected)
            self.assertEqual(row["time_axis"], "sample_index")
            self.assertNotIn("timestamp_ms", row["points"][0])
            if expected == "sample_spacing_mismatch":
                self.assertEqual(row["time_diagnostics"]["first_spacing_mismatch"]["actual_ticks"], 6001)
        result = data()
        m.apply_time_axis(result, None, after, before_status="timeout")
        self.assertEqual(result["time_diagnostics"]["before_status"], "timeout")
        self.assertEqual(result["history_controls"][0]["time_diagnostics"]["result"], "uptime_anchor_missing")
        result = data()
        m.apply_time_axis(result, before, (100900, 1700000002, 102, .1))
        self.assertEqual(result["time_diagnostics"]["anchor_result"], "uptime_elapsed_mismatch")


    def test_real_irregular_history_keeps_time_axis_and_excludes_uncertain_intervals(self):
        # SG3210 observed sample ticks: 87 s and 100 s gaps;
        # latest sample start just 41.47 s before the second uptime anchor.
        ticks = [6673700 + 6000*n for n in range(6)]
        ticks += [6712400 + 6000*n for n in range(6)]
        ticks += [6752400 + 6000*n for n in range(79)]
        points = m.history_points([
            {"sample_index": i+1, "interval_start_ticks": tick,
             "octets_counter32": "60000000", "utilization_raw": 100}
            for i, tick in enumerate(ticks)
        ], 60)
        result = {"history_controls": [{"interval_seconds": 60, "points": points,
                                        "time_axis": "sample_index"}]}
        m.apply_time_axis(result, (7224433, 1700000000, 100, .087758),
                          (7224547, 1700000001.189684, 101.189684, .031179))
        row = result["history_controls"][0]
        self.assertEqual(row["time_axis"], "estimated_sys_uptime")
        self.assertEqual(row["time_diagnostics"]["result"], "partial")
        self.assertEqual(row["time_diagnostics"]["uncertain_interval_count"], 2)
        self.assertEqual(row["time_diagnostics"]["unconfirmed_completion_count"], 1)
        self.assertEqual(row["statistics"]["minimum_rate_mbps"]["count"], 88)
        self.assertEqual(row["statistics"]["utilization_percent"]["count"], 88)
        self.assertEqual(points[6]["timestamp_ms"]-points[5]["timestamp_ms"], 87000)
        self.assertEqual(points[12]["timestamp_ms"]-points[11]["timestamp_ms"], 100000)
        for i in (5, 11, 90):
            self.assertIsNone(points[i]["minimum_rate_mbps"])
            self.assertIsNone(points[i]["utilization_percent"])
        self.assertEqual(points[-1]["time_quality"], "completion_unconfirmed")
        self.assertEqual(row["period_end_ms"], points[-1]["timestamp_ms"])

    def test_single_unconfirmed_sample_keeps_index_axis(self):
        points = m.history_points([{"sample_index": 1, "interval_start_ticks": 95000}], 60)
        result = {"history_controls": [{"interval_seconds": 60, "points": points,
                                        "time_axis": "sample_index"}]}
        m.apply_time_axis(result, (99900, 1700000000, 100, .1),
                          (100100, 1700000002, 102, .1))
        row = result["history_controls"][0]
        self.assertEqual(row["time_axis"], "sample_index")
        self.assertEqual(row["time_diagnostics"]["result"], "last_sample_too_recent")
