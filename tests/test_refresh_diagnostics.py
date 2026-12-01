"""Refresh diagnostics must not turn failed or skipped polls into fresh evidence."""
import importlib.util
from pathlib import Path
import unittest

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
