"""Tests for optional router metrics without a Home Assistant runtime."""
import ast
import logging
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "custom_components" / "fritzbox_network_insight" / "router_monitoring.py"
TREE = ast.parse(SOURCE.read_text(encoding="utf-8"))
NODES = [node for node in TREE.body if isinstance(node, (ast.FunctionDef, ast.Assign))]
FritzAuthorizationError = type("FritzAuthorizationError", (Exception,), {})
FritzSecurityError = type("FritzSecurityError", (Exception,), {})
SCOPE = {"Any": Any, "ip_address": __import__("ipaddress").ip_address,
          "logging": logging, "__name__": __name__,
         "FritzAuthorizationError": FritzAuthorizationError,
         "FritzSecurityError": FritzSecurityError}
exec(compile(ast.Module(body=NODES, type_ignores=[]), str(SOURCE), "exec"), SCOPE)
read_router_metrics = SCOPE["read_router_metrics"]


class FakeConnection:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def call_action(self, service, action):
        self.calls.append((service, action))
        response = self.responses.get((service, action))
        if isinstance(response, Exception):
            raise response
        if response is None:
            raise RuntimeError("unsupported")
        return response


class RouterMonitoringTests(unittest.TestCase):
    def test_authentication_stops_all_metric_paths(self):
        for error in (FritzAuthorizationError, FritzSecurityError):
            for pair in (
                ("WANCommonInterfaceConfig", "GetCommonLinkProperties"),
                ("WANCommonInterfaceConfig", "GetAddonInfos"),
                ("WANPPPConnection", "GetExternalIPAddress"),
            ):
                with self.subTest(error=error, pair=pair):
                    connection = FakeConnection({pair: error("rejected")})
                    with self.assertRaises(error):
                        read_router_metrics(connection)
                    self.assertEqual(connection.calls[-1], pair)
                    self.assertEqual(connection.calls.count(pair), 1)
                    if pair[1] == "GetCommonLinkProperties":
                        self.assertEqual(connection.calls, [pair])

    def test_unsupported_actions_create_no_values(self):
        self.assertEqual(read_router_metrics(FakeConnection({})), {})

    def test_ppp_fallback_error_is_debug_only_and_preserves_other_metrics(self):
        connection = FakeConnection({
            ("WANPPPConnection", "GetExternalIPAddress"): RuntimeError("fixture-only-do-not-log"),
            ("WANPPPConnection", "GetStatusInfo"): {"NewUptime": 123},
        })
        with self.assertLogs(__name__, level="DEBUG") as log:
            self.assertEqual(read_router_metrics(connection), {"uptime": 123})
        self.assertTrue(any("WANPPPConnection/GetExternalIPAddress unavailable (RuntimeError)"
                            in message for message in log.output))
        self.assertFalse(any("fixture-only-do-not-log" in message for message in log.output))

    def test_valid_zero_and_positive_values(self):
        connection = FakeConnection({
            ("WANCommonInterfaceConfig", "GetAddonInfos"): {
                "NewByteReceiveRate": "0", "NewByteSendRate": "1234",
            },
            ("WANCommonInterfaceConfig", "GetTotalBytesReceived"): {
                "NewTotalBytesReceived": "98765",
            },
            ("WANIPConnection", "GetExternalIPAddress"): {
                "NewExternalIPAddress": "203.0.113.5",
            },
        })
        values = read_router_metrics(connection)
        self.assertEqual(values["download_rate"], 0)
        self.assertEqual(values["upload_rate"], 1234)
        self.assertEqual(values["bytes_received"], 98765)
        self.assertEqual(values["external_ipv4"], "203.0.113.5")
        self.assertNotIn("bytes_sent", values)
        self.assertEqual(connection.calls.count(("WANCommonInterfaceConfig", "GetAddonInfos")), 1)

    def test_utilization_series_reuses_common_properties(self):
        pair = ("WANCommonInterfaceConfig", "GetCommonLinkProperties")
        connection = FakeConnection({pair: {
            "NewX_AVM-DE_DownstreamCurrentUtilization": "33882,239068,103744,5355,89022,93555,1272140,3258582,133432,115195,12636,80611,107660,170273,73649,79160,77475,109705,10434,290371",
            "NewX_AVM-DE_UpstreamCurrentUtilization": "23258,15461,7348,6358,22298,16684,36859,96952,16234,24080,39545,7063,7030,10978,7386,40471,4609,4273,6430,24523",
            "NewLayer1DownstreamMaxBitRate": 113724000,
            "NewLayer1UpstreamMaxBitRate": 46615000,
        }})
        values = read_router_metrics(connection)
        self.assertEqual(values["download_rate"], 317797)
        self.assertEqual(values["upload_rate"], 20892)
        self.assertEqual(values["max_download_rate"], 113724000)
        self.assertEqual(values["max_upload_rate"], 46615000)
        self.assertEqual(connection.calls.count(pair), 1)
        self.assertNotIn(("WANCommonInterfaceConfig", "GetAddonInfos"), connection.calls)

    def test_utilization_series_valid_zero_and_reject_malformed(self):
        pair = ("WANCommonInterfaceConfig", "GetCommonLinkProperties")
        for invalid in ("", "1,,2", "1,-2", "1,unknown", "1,2.5", None, True, 123):
            connection = FakeConnection({pair: {
                "NewX_AVM-DE_DownstreamCurrentUtilization": "0,0,0",
                "NewX_AVM-DE_UpstreamCurrentUtilization": invalid,
            }})
            values = read_router_metrics(connection)
            self.assertEqual(values["download_rate"], 0)
            self.assertNotIn("upload_rate", values)

    def test_legacy_fallback_only_fills_missing_direction(self):
        connection = FakeConnection({
            ("WANCommonInterfaceConfig", "GetCommonLinkProperties"): {
                "NewX_AVM-DE_DownstreamCurrentUtilization": "100,200",
            },
            ("WANCommonInterfaceConfig", "GetAddonInfos"): {
                "NewByteReceiveRate": 999, "NewByteSendRate": 123,
            },
        })
        values = read_router_metrics(connection)
        self.assertEqual(values["download_rate"], 150)
        self.assertEqual(values["upload_rate"], 123)

    def test_invalid_values_not_published(self):
        connection = FakeConnection({
            ("WANCommonInterfaceConfig", "GetAddonInfos"): {
                "NewByteReceiveRate": "-1", "NewByteSendRate": "unknown",
            },
            ("WANIPConnection", "GetExternalIPAddress"): {
                "NewExternalIPAddress": "0.0.0.0",
            },
            ("DeviceInfo", "GetInfo"): {"NewSoftwareVersion": ""},
        })
        self.assertEqual(read_router_metrics(connection), {})

    def test_wan_status_reuses_existing_actions_and_rejects_conflict(self):
        ip = ("WANIPConnection", "GetStatusInfo")
        ppp = ("WANPPPConnection", "GetStatusInfo")
        connection = FakeConnection({ip: {"NewUptime": 3, "NewConnectionStatus": "Connected"}})
        self.assertEqual(read_router_metrics(connection)["wan_connection_status"], "connected")
        self.assertEqual(connection.calls.count(ip), 1)
        self.assertNotIn(ppp, connection.calls)
        self.assertNotIn("wan_connection_status", SCOPE["FIELDS"])
        connection = FakeConnection({ppp: {"NewUptime": 0, "NewConnectionStatus": "Disconnected"}})
        self.assertEqual(read_router_metrics(connection)["wan_connection_status"], "disconnected")
        self.assertEqual(connection.calls.count(ppp), 1)
        connection = FakeConnection({ip: {"NewConnectionStatus": "Disconnected"},
                                     ppp: {"NewUptime": 2, "NewConnectionStatus": "Connected"}})
        self.assertNotIn("wan_connection_status", read_router_metrics(connection))
        connection = FakeConnection({ip: {"NewUptime": 2, "NewConnectionStatus": "Unexpected"}})
        self.assertNotIn("wan_connection_status", read_router_metrics(connection))

    def test_ppp_fallback(self):
        connection = FakeConnection({
            ("WANPPPConnection", "GetExternalIPAddress"): {
                "NewExternalIPAddress": "198.51.100.8",
            },
            ("WANPPPConnection", "GetStatusInfo"): {"NewUptime": 0},
        })
        values = read_router_metrics(connection)
        self.assertEqual(values["external_ipv4"], "198.51.100.8")
        self.assertEqual(values["uptime"], 0)


if __name__ == "__main__":
    unittest.main()
