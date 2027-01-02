"""Verify the Router Monitor uses only current, observed backend measurements."""
import importlib.util
from datetime import datetime, timedelta, timezone
from pathlib import Path
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight/router_monitor_view.py"
SPEC = importlib.util.spec_from_file_location("router_monitor_view", SOURCE)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
build = MODULE.build_router_monitor


class RouterMonitorViewTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2027, 1, 2, 15, 0, tzinfo=timezone.utc)
        self.metrics = {
            "wan_access_type": "DSL", "wan_connection_status": "connected",
            "physical_link_status": "Up", "dsl_status": "Up",
            "fritz_os": "259.08.55", "external_ipv4": "203.0.113.5",
            "uptime": 50894, "device_uptime": 345255,
            "download_rate": 381707, "upload_rate": 19531,
            "max_download_rate": 113225000, "max_upload_rate": 47010000,
            "dsl_download_sync": 110001000, "dsl_upload_sync": 46720000,
            "dsl_download_attainable": 113225000, "dsl_upload_attainable": 47010000,
            "wan_sync_download_rate": 110001000, "wan_sync_upload_rate": 46720000,
            "wan_l2_download_rate": 107455000, "wan_l2_upload_rate": 45512000,
            "wan_gross_download_rate": 109985000, "wan_tariff_download_rate": 110000000,
            "dsl_download_snr_margin": 7, "dsl_upload_snr_margin": 7,
            "dsl_download_attenuation": 16, "dsl_upload_attenuation": 18,
            "dsl_crc_errors": 0, "dsl_remote_crc_errors": 14,
            "dsl_fec_errors": 441549, "dsl_remote_fec_errors": 93177,
            "dsl_retrains": 0, "dsl_errored_seconds": 0, "dsl_severely_errored_seconds": 0,
            "bytes_received": 362720000000, "bytes_sent": 8590000000,
        }

    def view(self, metrics, **kwargs):
        options = dict(entry_id="entry1", model="FRITZ!Box 7590 AX", observed_at=self.now,
                       now=self.now, available=True, max_age_seconds=150)
        options.update(kwargs)
        return build(metrics, **options)

    def test_real_dsl_sample(self):
        v = self.view(self.metrics)
        self.assertEqual(v["state"], "success")
        self.assertEqual(v["entry_id"], "entry1")
        self.assertEqual(v["connection"]["session"], "connected")
        self.assertEqual(v["connection"]["physical_link"], "up")
        self.assertAlmostEqual(v["download"]["current_mbps"], 3.053656)
        self.assertAlmostEqual(v["upload"]["current_mbps"], .156248)
        self.assertEqual(v["download"]["l2_mbps"], 107.455)
        self.assertEqual(v["upload"]["l2_mbps"], 45.512)
        self.assertAlmostEqual(v["download"]["utilization_percent"], 3.053656/107.455*100)
        self.assertEqual(v["download"]["capacity_mbps"], 113.225)
        self.assertEqual(v["download"]["capacity_source"], "dsl_capacity")
        self.assertEqual(v["download"]["sync_mbps"], 110.001)
        self.assertEqual(v["download"]["sync_source"], "dsl_sync")
        self.assertEqual(v["dsl"]["crc_local"], 0)
        self.assertEqual(v["dsl"]["crc_remote"], 14)
        self.assertEqual(v["dsl"]["severely_errored_seconds"], 0)
        self.assertEqual(v["connection"]["uptime"], {"days":0,"hours":14,"minutes":8,"seconds":14})
        self.assertEqual(v["connection"]["router_uptime"]["days"], 3)
        self.assertAlmostEqual(v["traffic"]["received_gb"], 362.72)
        self.assertAlmostEqual(v["traffic"]["sent_gb"], 8.59)
        self.assertEqual(v["connection"]["firmware"], "259.08.55")
        self.assertEqual(v["connection"]["firmware_display"], "8.55")

    def test_physical_link_only_redundant_with_known_matching_dsl_state(self):
        for access, physical, dsl, expected in (
            ("DSL","Up","Up",True), ("DSL","Down","Down",True),
            ("DSL","Initializing","Initializing",True),
            ("DSL","Up","Down",False), ("DSL","Down","Up",False),
            ("DSL",None,None,False), ("DSL","Unavailable","Unavailable",False),
            ("Ethernet","Up","Up",False), (None,"Up","Up",False),
        ):
            with self.subTest(access=access, physical=physical, dsl=dsl):
                v = self.view({**self.metrics,"wan_access_type":access,
                               "physical_link_status":physical,"dsl_status":dsl})
                self.assertEqual(v["connection"]["physical_link_redundant"], expected)

    def test_history_is_published_only_with_current_snapshot(self):
        history = {"window_minutes":60,"segments":{"download":[],"upload":[]}}
        v = self.view(self.metrics, throughput_history=history)
        self.assertEqual(v["throughput_history"], history)
        v = self.view(self.metrics, throughput_history=history, available=False)
        self.assertNotIn("throughput_history", v)

    def test_capacity_label_tracks_actual_measurement(self):
        v = self.view({**self.metrics, "dsl_download_attainable": 114000000})
        self.assertEqual(v["download"]["capacity_mbps"], 114)
        self.assertEqual(v["download"]["capacity_source"], "dsl_capacity")
        v = self.view({**self.metrics, "dsl_download_attainable": None})
        self.assertEqual(v["download"]["capacity_source"], "max_rate")

    def test_firmware_preserves_unknown_versions(self):
        for raw, formatted in (("259.08.55", "8.55"), ("154.07.81-12345", "7.81-12345"),
                               ("8.55", "8.55"), ("1.2.3", "1.2.3"), (None, None)):
            with self.subTest(raw=raw):
                v = self.view({**self.metrics, "fritz_os": raw})
                self.assertEqual(v["connection"]["firmware"], raw)
                self.assertEqual(v["connection"]["firmware_display"], formatted)

    def test_activity_is_backend_only_and_not_published_on_down_or_stale_link(self):
        activity = {"crc_local": {"per_minute": 0, "window_count": 0}}
        v = self.view(self.metrics, error_activity=activity)
        self.assertEqual(v["dsl"]["error_activity"], activity)
        v = self.view({**self.metrics, "dsl_status":"Down"}, error_activity=activity)
        self.assertIsNone(v["dsl"]["error_activity"])

    def test_missing_l2_does_not_use_capacity_as_utilization_denominator(self):
        metrics = {k:v for k,v in self.metrics.items() if not k.startswith("wan_l2")}
        v = self.view(metrics)
        self.assertIsNone(v["download"]["l2_mbps"])
        self.assertIsNone(v["download"]["utilization_percent"])
        self.assertIsNone(v["upload"]["bar_percent"])
        self.assertEqual(v["download"]["capacity_mbps"], 113.225)
        self.assertIsNotNone(v["download"]["current_mbps"])

    def test_zero_throughput_and_over_capacity_not_faked(self):
        v = self.view({"download_rate":0,"upload_rate":100000000,
                       "wan_l2_download_rate":100000000,"wan_l2_upload_rate":100000000})
        self.assertEqual(v["download"]["utilization_percent"], 0)
        self.assertEqual(v["download"]["bar_percent"], 0)
        self.assertEqual(v["upload"]["utilization_percent"], 800)
        self.assertEqual(v["upload"]["bar_percent"], 100)

    def test_partial_read_and_invalid_values(self):
        v = self.view({"download_rate":0,"upload_rate":True,"wan_l2_download_rate":0,
                       "wan_l2_upload_rate":float("inf"),"bytes_sent":-1})
        self.assertEqual(v["download"]["current_mbps"], 0)
        self.assertIsNone(v["upload"]["current_mbps"])
        self.assertIsNone(v["download"]["l2_mbps"])
        self.assertIsNone(v["upload"]["l2_mbps"])
        self.assertIsNone(v["traffic"]["sent_gb"])
        self.assertEqual(v["connection"]["session"], "unknown")
        self.assertIsNone(v["dsl"])

    def test_non_dsl_only_uses_wan_sync_and_no_dsl_panel(self):
        for access in ("Ethernet", "Cable", "X_AVM-DE_Fiber", None):
            with self.subTest(access=access):
                v = self.view({**self.metrics,"wan_access_type":access,
                               "wan_sync_download_rate":250000000})
                self.assertIsNone(v["dsl"])
                self.assertEqual(v["download"]["sync_mbps"],250)
                self.assertEqual(v["download"]["sync_source"],"wan_sync")

    def test_dsl_fallbacks_and_status(self):
        m = {k:v for k,v in self.metrics.items() if k not in ("dsl_download_sync","max_download_rate")}
        v = self.view(m)
        self.assertEqual(v["download"]["sync_source"],"wan_sync")
        self.assertEqual(v["download"]["capacity_source"],"dsl_capacity")
        v = self.view({**m,"dsl_status":"Down","wan_connection_status":"disconnected"})
        self.assertEqual(v["dsl"]["status"],"down")
        self.assertIsNone(v["dsl"]["crc_remote"])
        self.assertIsNone(v["download"]["capacity_mbps"])
        self.assertEqual(v["connection"]["session"],"disconnected")

    def test_absent_failed_stale_or_future_observations(self):
        for data, overrides, expected in (
            (None, {}, "waiting"),
            ({}, {}, "unavailable"),
            (self.metrics, {"available":False}, "unavailable"),
            (self.metrics, {"observed_at":None}, "unavailable"),
            (self.metrics, {"observed_at":self.now-timedelta(seconds=151)}, "stale"),
            (self.metrics, {"observed_at":self.now+timedelta(seconds=1)}, "unavailable"),
        ):
            with self.subTest(expected=expected, overrides=overrides):
                v = self.view(data, **overrides)
                self.assertEqual(v["state"],expected)
                for key in ("connection","download","upload","dsl"):
                    self.assertNotIn(key,v)


if __name__ == "__main__":
    unittest.main()
