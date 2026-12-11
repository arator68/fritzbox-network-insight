"""Map status from existing diagnostics only."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import importlib
import sys
import types
import unittest

BASE = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight"
PKG = "_map_status_test"
package = types.ModuleType(PKG)
package.__path__ = [str(BASE)]
sys.modules[PKG] = package
model = importlib.import_module(PKG + ".network_center_status")


class MapStatusTests(unittest.TestCase):
    def test_statuses(self):
        now = datetime(2026, 12, 10, tzinfo=timezone.utc)
        fresh = now.isoformat()
        old = (now - timedelta(hours=2)).isoformat()
        hosts = {"a": {}, "b": {}}
        def project(a, b, mesh, enabled=("a", "b")):
            return model.build_map_status(hosts, {"snmp": {"a": a, "b": b},
                "mesh": {"router": mesh}}, enabled, now)
        ok = {"result": "success", "last_success": fresh}
        fail = {"result": "no_response", "last_success": fresh}
        stale = {"result": "success", "last_success": old}
        pending = {"result": "pending", "last_success": fresh}
        for a,b,expected in [(ok,ok,"success"),(ok,fail,"partial"),
                             (fail,fail,"failed"),(stale,stale,"stale"),
                             (ok,pending,"pending"),({},{},"unknown"),
                             (ok,{},"partial")]:
            with self.subTest(expected=expected):
                self.assertEqual(project(a,b,ok)["snmp"]["state"], expected)
        self.assertEqual(project(ok,ok,fail)["avm"]["state"], "failed")
        self.assertEqual(project(ok,ok,stale)["avm"]["state"], "stale")
        self.assertEqual(project(ok,ok,pending)["avm"]["state"], "pending")
        self.assertEqual(project(ok,ok,ok,())["snmp"]["state"], "not_configured")
        self.assertEqual(project(ok,ok,ok,("a","missing"))["snmp"]["state"], "partial")
        self.assertIsNone(project(ok,{},ok)["snmp"]["last_success"])
        self.assertEqual(project(ok,stale,ok)["snmp"]["last_success"], old)

    def test_target_counts_and_details(self):
        now = datetime(2026, 12, 11, tzinfo=timezone.utc)
        hosts = {"a": {"name": "Switch"}, "b": {"display_name": "Scanner"}, "c": {}}
        records = {"snmp": {"a": {"result": "success", "last_success": now.isoformat()},
                            "b": {"result": "no_response"},
                            "c": {"result": "success", "last_success": now.isoformat()}}}
        result = model.build_map_status(hosts, records, {"a", "b", "missing"}, now)["snmp"]
        self.assertEqual((result["state"], result["successful"], result["total"]), ("partial", 1, 3))
        self.assertEqual(result["targets"], [
            {"name": "Switch", "state": "success", "result": "success"},
            {"name": "Scanner", "state": "failed", "result": "no_response"},
            {"name": "missing", "state": "unknown", "result": "unknown"},
        ])

    def test_wan_status_requires_fresh_explicit_observation(self):
        now = datetime(2026, 12, 11, tzinfo=timezone.utc)
        for raw, expected in [("connected", "connected"), ("disconnected", "disconnected"),
                              ("authenticating", "pending"), ("unconfigured", "not_configured"),
                              ("invalid", "unknown")]:
            self.assertEqual(model.build_wan_status({"wan_connection_status": raw}, now, now, True)["state"], expected)
        metrics = {"wan_connection_status": "connected"}
        self.assertEqual(model.build_wan_status(metrics, now - timedelta(minutes=5), now, True)["state"], "stale")
        self.assertEqual(model.build_wan_status(metrics, now, now, False)["state"], "unknown")
        self.assertEqual(model.build_wan_status(metrics, None, now, True)["state"], "unknown")
        self.assertEqual(model.build_wan_status({"uptime": 999}, now, now, True)["state"], "unknown")

    def test_wan_traffic_fresh_rates_missing_and_zero(self):
        now = datetime(2026, 12, 11, tzinfo=timezone.utc)
        rates = {"download_rate": 1250000, "upload_rate": 0}
        view = model.build_wan_traffic(rates, now, now, True)
        self.assertEqual((view["rx_mbps"], view["tx_mbps"], view["state"]), (10.0, 0.0, "success"))
        partial = model.build_wan_traffic({"download_rate": 0}, now, now, True)
        self.assertEqual((partial["rx_mbps"], partial["tx_mbps"], partial["state"]), (0.0, None, "partial"))
        for bad in (None, -1, True, "100", 1.5):
            self.assertIsNone(model.build_wan_traffic({"download_rate": bad}, now, now, True)["rx_mbps"])
        stale = model.build_wan_traffic(rates, now - timedelta(minutes=5), now, True)
        self.assertEqual((stale["rx_mbps"], stale["tx_mbps"], stale["state"]), (None, None, "stale"))
        self.assertEqual(model.build_wan_traffic(rates, now, now, False)["state"], "unknown")
        self.assertEqual(model.build_wan_traffic(rates, None, now, True)["state"], "unknown")
