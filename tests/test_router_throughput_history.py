"""Observed throughput history without network, recorder or invented samples."""
from datetime import datetime, timedelta, timezone
import importlib.util
import json
from pathlib import Path
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight/router_throughput_history.py"
SPEC = importlib.util.spec_from_file_location("router_throughput_history", SOURCE)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class RouterThroughputHistoryTests(unittest.TestCase):
    def setUp(self):
        self.history = MODULE.RouterThroughputHistory(max_gap_seconds=150)
        self.start = datetime(2027, 1, 2, 15, 0, tzinfo=timezone.utc)

    def observe(self, seconds, download=10, upload=2, *, uptime=None, clock=None):
        return self.history.observe({"download":download, "upload":upload},
                                    observed_at=self.start+timedelta(seconds=seconds),
                                    monotonic_at=seconds if clock is None else clock,
                                    device_uptime=uptime)

    def test_first_measured_sample_and_zero_are_retained(self):
        v = self.observe(0, 10, 0)
        self.assertEqual(v["window_minutes"], 60)
        self.assertEqual(v["time_ticks"][0], (self.start-timedelta(hours=1)).isoformat())
        self.assertEqual(v["time_ticks"][-1], self.start.isoformat())
        self.assertEqual(v["value_ticks"], [10, 7.5, 5, 2.5, 0])
        self.assertEqual(v["segments"]["download"][0][0]["x"], 1000)
        self.assertEqual(v["segments"]["download"][0][0]["y"], 0)
        self.assertEqual(v["segments"]["upload"][0][0]["y"], 1000)
        self.assertEqual(v["segments"]["upload"][0][0]["mbps"], 0)
        self.assertEqual(v["sample_counts"], {"download":1, "upload":1})
        json.dumps(v, allow_nan=False)

    def test_two_samples_use_actual_elapsed_time_and_common_scale(self):
        self.observe(0, 4, 2)
        v = self.observe(90, 8, 1)
        points = v["segments"]["download"][0]
        self.assertEqual(len(points), 2)
        self.assertEqual(points[0]["x"], 975)
        self.assertEqual(points[1]["x"], 1000)
        self.assertEqual(v["value_ticks"][0], 8)
        self.assertEqual(points[0]["y"], 500)

    def test_missing_direction_breaks_only_that_trace(self):
        self.observe(0)
        self.observe(60, download=None)
        v = self.observe(120)
        self.assertEqual([len(x) for x in v["segments"]["download"]], [1,1])
        self.assertEqual([len(x) for x in v["segments"]["upload"]], [3])
        self.assertEqual(v["sample_counts"]["download"], 2)

    def test_failed_read_interrupts_both_directions(self):
        self.observe(0)
        self.history.interrupt()
        v=self.observe(60)
        self.assertEqual([len(x) for x in v["segments"]["download"]], [1,1])
        self.assertEqual([len(x) for x in v["segments"]["upload"]], [1,1])

    def test_gap_and_reboot_create_segments(self):
        self.observe(0, uptime=100)
        self.observe(60, uptime=160)
        self.observe(300, uptime=400)
        v=self.observe(360, uptime=3)
        self.assertEqual([len(x) for x in v["segments"]["download"]], [2,1,1])

    def test_rolling_window_expires_old_points_and_shrinks_scale(self):
        self.observe(0, 100, 50)
        for i in range(1,62):
            v=self.observe(i*60, 2, 1)
        self.assertEqual(v["sample_counts"]["download"], 61)
        self.assertEqual(v["value_ticks"][0], 2)
        self.assertEqual(v["segments"]["download"][0][0]["x"], 0)
        self.assertEqual(v["segments"]["download"][0][-1]["x"], 1000)

    def test_clock_reversal_starts_new_window(self):
        self.observe(60)
        v=self.observe(30, clock=90)
        self.assertEqual(v["sample_counts"]["download"], 1)
        v=self.observe(90, clock=80)
        self.assertEqual(v["sample_counts"]["download"], 1)

    def test_invalid_values_not_replaced_by_zero(self):
        for i, bad in enumerate((None, -1, True, "4", float("nan"), float("inf"))):
            v=self.observe(i*60, download=bad, upload=0)
            self.assertEqual(v["segments"]["download"], [])
            self.assertEqual(v["sample_counts"]["upload"], i+1)
            json.dumps(v, allow_nan=False)

    def test_all_zero_scale_and_extreme_finite_scale(self):
        v=self.observe(0, 0, 0)
        self.assertEqual(v["value_ticks"], [1,0.75,0.5,0.25,0])
        v=self.observe(60, 1.79e308, 0)
        json.dumps(v, allow_nan=False)
        self.assertEqual(v["segments"]["download"][0][-1]["y"], 0)

    def test_per_entry_independence_and_memory_bound(self):
        other=MODULE.RouterThroughputHistory(max_gap_seconds=150)
        for i in range(300):
            v=self.observe(i)
        self.assertEqual(len(self.history._points), 256)
        self.assertEqual(v["sample_counts"]["download"], 256)
        other_view=other.observe({"download":1},observed_at=self.start,monotonic_at=0)
        self.assertEqual(other_view["sample_counts"], {"download":1,"upload":0})
