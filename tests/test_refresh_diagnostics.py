"""Refresh diagnostics must not turn failed or skipped polls into fresh evidence."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

path = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight/refresh_diagnostics.py"
spec = importlib.util.spec_from_file_location("refresh_diagnostics_test", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class RefreshDiagnosticsTests(unittest.TestCase):
    def test_no_fabricated_initial_timestamp(self):
        tracker = module.RefreshDiagnostics()
        self.assertEqual(tracker.snapshot("fdb"), {})
        tracker.attempt("fdb", "switch")
        self.assertNotIn("last_success", tracker.snapshot("fdb"))
        tracker.finish("fdb", "switch", result="incomplete")
        self.assertNotIn("last_success", tracker.snapshot("fdb"))
        self.assertEqual(tracker.snapshot("fdb")["result"], "incomplete")

    def test_failed_attempt_retains_success_time(self):
        tracker = module.RefreshDiagnostics()
        tracker.attempt("fdb", "switch")
        stamp = "2026-11-30T06:25:00+00:00"
        tracker.finish("fdb", "switch", observed_at=stamp)
        tracker.attempt("fdb", "switch")
        tracker.finish("fdb", "switch", result="no_response")
        snapshot = tracker.snapshot("fdb")
        self.assertEqual(snapshot["last_success"], stamp)
        self.assertEqual(snapshot["result"], "no_response")
        self.assertEqual(snapshot["targets"]["switch"]["last_success"], stamp)

    def test_separate_targets_and_sources(self):
        tracker = module.RefreshDiagnostics()
        tracker.attempt("snmp", "scanner")
        tracker.finish("snmp", "scanner")
        tracker.attempt("snmp", "switch")
        tracker.finish("snmp", "switch", result="failed")
        snapshot = tracker.snapshot("snmp")
        self.assertIn("last_success", snapshot)
        self.assertNotIn("last_success", snapshot["targets"]["switch"])
        self.assertEqual(snapshot["targets"]["scanner"]["result"], "success")
        self.assertEqual(tracker.snapshot("icmp"), {})
        snapshot["targets"]["scanner"]["result"] = "changed"
        self.assertEqual(tracker.snapshot("snmp")["targets"]["scanner"]["result"], "success")

    def test_failure_phase_is_visible_and_cleared_on_next_attempt(self):
        tracker = module.RefreshDiagnostics()
        tracker.attempt("fdb", "switch")
        tracker.finish("fdb", "switch", result="failed",
                       phase="snmp_request", error_type="TimeoutError",
                       worker_phase="discovery_walks")
        snapshot = tracker.snapshot("fdb")
        self.assertEqual(snapshot["phase"], "snmp_request")
        self.assertEqual(snapshot["error_type"], "TimeoutError")
        self.assertEqual(snapshot["worker_phase"], "discovery_walks")
        self.assertGreaterEqual(snapshot["duration_seconds"], 0)
        tracker.attempt("fdb", "switch")
        snapshot = tracker.snapshot("fdb")
        self.assertNotIn("error_type", snapshot)
        self.assertNotIn("last_completed", snapshot)
        tracker.finish("fdb", "switch")
        self.assertEqual(tracker.snapshot("fdb")["result"], "success")


    def test_regular_cycle_timing_and_phase_copy(self):
        tracker = module.RefreshDiagnostics()
        tracker.attempt("tr064")
        tracker.finish("tr064")
        with patch.object(module, "monotonic", return_value=100):
            tracker.begin_cycle()
            tracker.mark_cycle("tr064")
        with patch.object(module, "monotonic", return_value=104):
            tracker.mark_cycle("snmp_topology")
        with patch.object(module, "monotonic", return_value=116):
            tracker.finish_cycle("success")
        cycle = tracker.snapshot("tr064")["refresh_cycle"]
        self.assertEqual(cycle["duration_seconds"], 16)
        self.assertEqual(cycle["phases_seconds"], {"tr064": 4, "snmp_topology": 12})
        cycle["phases_seconds"]["tr064"] = 999
        self.assertEqual(tracker.snapshot("tr064")["refresh_cycle"]["phases_seconds"]["tr064"], 4)
        with patch.object(module, "monotonic", return_value=176):
            tracker.begin_cycle()
            tracker.finish_cycle("failed")
        cycle = tracker.snapshot("tr064")["refresh_cycle"]
        self.assertEqual(cycle["start_interval_seconds"], 76)
        self.assertEqual(cycle["result"], "failed")


    def test_optional_timing_does_not_change_main_cycle(self):
        tracker = module.RefreshDiagnostics()
        tracker.attempt("tr064")
        tracker.finish("tr064")
        with patch.object(module, "monotonic", return_value=100):
            tracker.begin_cycle()
            tracker.mark_cycle("tr064")
            tracker.optional_begin("wlan")
        with patch.object(module, "monotonic", return_value=110):
            tracker.finish_cycle("success")
        with patch.object(module, "monotonic", return_value=130):
            tracker.optional_finish("wlan", "completed")
        snapshot = tracker.snapshot("tr064")
        self.assertEqual(snapshot["refresh_cycle"]["duration_seconds"], 10)
        self.assertEqual(snapshot["optional_refreshes"]["wlan"]["duration_seconds"], 30)
        snapshot["optional_refreshes"]["wlan"]["result"] = "changed"
        self.assertEqual(tracker.snapshot("tr064")["optional_refreshes"]["wlan"]["result"], "completed")


    def test_snmp_activity_keeps_joint_and_independent_records_separate(self):
        tracker = module.RefreshDiagnostics()
        tracker.attempt("tr064")
        tracker.finish("tr064")
        tracker.record_snmp_activity("joint", "switch", shared_if_mib_columns=5,
                                     shared_column_results={"oid": "ok"})
        tracker.record_snmp_activity("monitoring", "switch", mode="independent")
        rows = tracker.snapshot("tr064")["snmp_activity"]
        self.assertEqual(rows["joint"]["switch"]["shared_if_mib_columns"], 5)
        rows["joint"]["switch"]["shared_column_results"]["oid"] = "changed"
        self.assertEqual(tracker.snapshot("tr064")["snmp_activity"]["joint"]["switch"]
                         ["shared_column_results"]["oid"], "ok")
        tracker.forget({"switch"})
        self.assertEqual(tracker.snapshot("tr064")["snmp_activity"]["joint"], {})
