"""Startup timings are frozen after setup and do not invent skipped phases."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

path = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight/startup_diagnostics.py"
spec = importlib.util.spec_from_file_location("startup_diagnostics_test", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class StartupDiagnosticsTests(unittest.TestCase):
    def test_setup_and_nested_refresh_have_distinct_wall_times(self):
        with patch.object(module, "monotonic", side_effect=[0, 0, 2, 2, 5, 9, 9, 12]):
            tracker = module.StartupDiagnostics()
            tracker.mark("load")
            tracker.mark("first_refresh")
            tracker.begin_refresh()
            tracker.mark_refresh("tr064")
            tracker.mark_refresh("mesh")
            tracker.end_refresh()
            tracker.mark("platforms")
            tracker.finish()
        result = tracker.snapshot()
        self.assertEqual(result["duration_seconds"], 12)
        self.assertEqual(result["setup_phases_seconds"], {"load": 2, "first_refresh": 7, "platforms": 3})
        self.assertEqual(result["first_refresh_phases_seconds"], {"tr064": 3, "mesh": 4})

    def test_snapshot_stays_frozen_and_is_isolated(self):
        tracker = module.StartupDiagnostics()
        tracker.mark("setup")
        tracker.finish()
        original = tracker.snapshot()
        tracker.mark("later")
        tracker.mark_refresh("later")
        tracker.begin_refresh()
        tracker.finish()
        edited = tracker.snapshot()
        edited["setup_phases_seconds"]["setup"] = 999
        self.assertEqual(tracker.snapshot(), original)
        self.assertNotIn("later", original["first_refresh_phases_seconds"])
        self.assertNotIn("later", original["setup_phases_seconds"])

    def test_pending_and_listener_lifecycle(self):
        tracker = module.StartupDiagnostics()
        self.assertIsNone(tracker.snapshot())
        observed = []
        unsubscribe = tracker.subscribe(lambda: observed.append(tracker.snapshot()))
        tracker.finish()
        tracker.finish()
        self.assertEqual(len(observed), 1)
        self.assertEqual(observed[0], tracker.snapshot())
        unsubscribe()
        other = module.StartupDiagnostics()
        self.assertIsNone(other.snapshot())
