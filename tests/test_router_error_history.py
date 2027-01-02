"""Regression coverage for observed, reset-safe DSL error activity."""
import importlib.util
from pathlib import Path
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight/router_error_history.py"
SPEC = importlib.util.spec_from_file_location("router_error_history", SOURCE)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class RouterErrorHistoryTests(unittest.TestCase):
    def setUp(self):
        self.history = MODULE.RouterErrorHistory(max_gap_seconds=150)
        self.defaults = {"wan_access_type":"DSL", "dsl_status":"Up",
                         "dsl_crc_errors":10, "dsl_remote_crc_errors":20,
                         "dsl_fec_errors":100, "dsl_remote_fec_errors":200,
                         "device_uptime":1000, "dsl_retrains":2}

    def observe(self, at, **values):
        return self.history.observe({**self.defaults, **values}, at)

    def test_first_sample_is_unknown_second_sample_is_observed(self):
        self.assertEqual(self.observe(0), {})
        result = self.observe(75, dsl_fec_errors=110, dsl_remote_fec_errors=204)
        self.assertEqual(result["crc_local"]["per_minute"], 0)
        self.assertEqual(result["fec_local"]["per_minute"], 8)
        self.assertEqual(result["fec_remote"]["window_count"], 4)
        self.assertEqual(result["fec_local"]["window_seconds"], 75)
        self.assertEqual(result["fec_local"]["window_minutes"], 1.25)
        self.assertEqual(result["fec_local"]["interval_seconds"], 75)

    def test_window_keeps_only_observed_samples_inside_15_minutes(self):
        for i in range(24):
            result = self.observe(i*61, dsl_crc_errors=10+i)
        # 14 actual complete 61-second intervals, not 15 invented counts.
        self.assertEqual(result["crc_local"]["window_count"], 14)
        self.assertEqual(result["crc_local"]["window_seconds"], 854)
        self.assertAlmostEqual(result["crc_local"]["per_minute"], 60/61)
        self.assertLessEqual(len(self.history._series["crc_local"]), 15)

    def test_exact_15_minute_boundary_is_included(self):
        for i in range(16):
            result = self.observe(i*60, dsl_crc_errors=10+i)
        self.assertEqual(result["crc_local"]["window_count"], 15)
        self.assertEqual(result["crc_local"]["window_seconds"], 900)

    def test_missing_and_invalid_counters_are_individually_reset(self):
        self.observe(0)
        for i, invalid in enumerate((None, -1, True, 4294967295, 1.5, "12"), 1):
            result = self.observe(i*60, dsl_fec_errors=invalid)
            self.assertNotIn("fec_local", result)
            self.assertEqual(result["crc_local"]["per_minute"], 0)
        result = self.observe(420, dsl_fec_errors=900)
        self.assertNotIn("fec_local", result)
        self.assertEqual(self.observe(480, dsl_fec_errors=906)["fec_local"]["window_count"], 6)

    def test_counter_drop_clears_all_histories(self):
        self.observe(0)
        self.observe(60, dsl_crc_errors=11, dsl_fec_errors=130)
        self.assertEqual(self.observe(120, dsl_crc_errors=12, dsl_fec_errors=2), {})
        result = self.observe(180, dsl_crc_errors=12, dsl_fec_errors=12)
        self.assertEqual(result["crc_local"]["window_count"], 0)
        self.assertEqual(result["fec_local"]["window_count"], 10)

    def test_resync_and_router_reboot_break_counter_epoch(self):
        self.observe(0)
        self.assertEqual(self.observe(60, dsl_retrains=3), {})
        self.assertEqual(self.observe(120, dsl_retrains=3, device_uptime=40), {})

    def test_missing_router_metadata_does_not_prevent_valid_observations(self):
        self.observe(0, dsl_retrains=None, device_uptime=None)
        result = self.observe(60, dsl_retrains=None, device_uptime=None, dsl_crc_errors=12)
        self.assertEqual(result["crc_local"]["per_minute"], 2)

    def test_non_dsl_down_failed_and_gap_never_bridge_observations(self):
        for invalid in ({"wan_access_type":"Cable"}, {"dsl_status":"Down"},
                        {"dsl_status":None}):
            self.history.clear()
            self.observe(0)
            self.assertEqual(self.observe(60, **invalid), {})
            self.assertEqual(self.observe(120), {})
        self.history.clear()
        self.observe(0)
        self.assertEqual(self.history.observe({}, 60), {})
        self.assertEqual(self.observe(120), {})
        self.assertEqual(self.observe(271), {})
        self.assertEqual(self.observe(271), {})
        self.assertEqual(self.observe(270), {})

    def test_independent_router_instances(self):
        self.observe(0)
        other = MODULE.RouterErrorHistory(max_gap_seconds=150)
        self.assertEqual(other.observe(self.defaults, 60), {})
        self.assertEqual(self.observe(60, dsl_fec_errors=150)["fec_local"]["window_count"], 50)
        self.assertEqual(other.observe(self.defaults, 120)["fec_local"]["window_count"], 0)
