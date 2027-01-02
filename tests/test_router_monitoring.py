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

    def test_device_uptime_and_wan_type_reuse_existing_actions(self):
        common = ("WANCommonInterfaceConfig", "GetCommonLinkProperties")
        info = ("DeviceInfo", "GetInfo")
        wan = ("WANIPConnection", "GetStatusInfo")
        connection = FakeConnection({
            common: {"NewWANAccessType": "Ethernet", "NewPhysicalLinkStatus": "Up"},
            info: {"NewUpTime": 5000, "NewSoftwareVersion": "fixture"},
            wan: {"NewUptime": 40, "NewConnectionStatus": "Connected"},
        })
        values = read_router_metrics(connection)
        self.assertEqual(values["device_uptime"], 5000)
        self.assertEqual(values["uptime"], 40)
        self.assertEqual(values["wan_access_type"], "Ethernet")
        self.assertEqual(values["physical_link_status"], "Up")
        self.assertEqual(connection.calls.count(common), 1)
        self.assertEqual(connection.calls.count(info), 1)
        self.assertFalse(any(service == "WANDSLInterfaceConfig"
                             for service, _ in connection.calls))

    def test_dsl_fields_and_documented_units(self):
        common = ("WANCommonInterfaceConfig", "GetCommonLinkProperties")
        info = ("WANDSLInterfaceConfig", "GetInfo")
        stats = ("WANDSLInterfaceConfig", "GetStatisticsTotal")
        connection = FakeConnection({
            common: {"NewWANAccessType": "DSL"},
            info: {
                "NewEnable": True, "NewStatus": "Up",
                "NewDownstreamCurrRate": 109328, "NewUpstreamCurrRate": "42500",
                "NewDownstreamMaxRate": 123456, "NewUpstreamMaxRate": 50000,
                "NewDownstreamNoiseMargin": 91, "NewUpstreamNoiseMargin": 87,
                "NewDownstreamAttenuation": 143, "NewUpstreamAttenuation": 102,
                "NewUpstreamPower": 0, "NewDownstreamPower": 0,
            },
            stats: {
                "NewCRCErrors": 0, "NewATUCCRCErrors": 7,
                "NewFECErrors": 123, "NewATUCFECErrors": 12,
                "NewLinkRetrain": 2, "NewErroredSecs": 4,
                "NewSeverelyErroredSecs": 1,
            },
        })
        values = read_router_metrics(connection)
        self.assertEqual(values, {
            "wan_access_type": "DSL", "dsl_status": "Up",
            "dsl_download_sync": 109328000, "dsl_upload_sync": 42500000,
            "dsl_download_attainable": 123456000, "dsl_upload_attainable": 50000000,
            "dsl_download_snr_margin": 9.1, "dsl_upload_snr_margin": 8.7,
            "dsl_download_attenuation": 14.3, "dsl_upload_attenuation": 10.2,
            "dsl_crc_errors": 0, "dsl_remote_crc_errors": 7,
            "dsl_fec_errors": 123, "dsl_remote_fec_errors": 12,
            "dsl_retrains": 2, "dsl_errored_seconds": 4,
            "dsl_severely_errored_seconds": 1,
        })
        self.assertEqual(connection.calls.count(info), 1)
        self.assertEqual(connection.calls.count(stats), 1)

    def test_non_dsl_access_is_never_probed(self):
        common = ("WANCommonInterfaceConfig", "GetCommonLinkProperties")
        for access in ("Cable", "Ethernet", "Fiber", None, False, "Unknown"):
            with self.subTest(access=access):
                connection = FakeConnection({common: {"NewWANAccessType": access}})
                self.assertFalse(any(key.startswith("dsl_")
                                     for key in read_router_metrics(connection)))
                self.assertFalse(any(service == "WANDSLInterfaceConfig"
                                     for service, _ in connection.calls))

    def test_down_or_unconfirmed_dsl_never_publishes_placeholder_line_values(self):
        common = ("WANCommonInterfaceConfig", "GetCommonLinkProperties")
        info = ("WANDSLInterfaceConfig", "GetInfo")
        for status in ("Down", "Initializing", None, "unknown"):
            connection = FakeConnection({
                common: {"NewWANAccessType": "DSL"},
                info: {"NewStatus": status, "NewDownstreamCurrRate": 100000,
                       "NewDownstreamNoiseMargin": 0},
            })
            values = read_router_metrics(connection)
            self.assertNotIn("dsl_download_sync", values)
            self.assertNotIn("dsl_download_snr_margin", values)
            self.assertNotIn(("WANDSLInterfaceConfig", "GetStatisticsTotal"), connection.calls)
        connection = FakeConnection({
            common: {"NewWANAccessType": "DSL"},
            info: {"NewStatus": "Up", "NewEnable": False, "NewDownstreamCurrRate": 100000},
        })
        self.assertNotIn("dsl_download_sync", read_router_metrics(connection))

    def test_partial_invalid_dsl_values_are_not_replaced_by_zero(self):
        common = ("WANCommonInterfaceConfig", "GetCommonLinkProperties")
        info = ("WANDSLInterfaceConfig", "GetInfo")
        stats = ("WANDSLInterfaceConfig", "GetStatisticsTotal")
        connection = FakeConnection({
            common: {"NewWANAccessType": "DSL"},
            info: {"NewStatus": "Up", "NewDownstreamCurrRate": 0,
                   "NewUpstreamCurrRate": 123.5, "NewDownstreamNoiseMargin": 0xFFFFFFFF,
                   "NewUpstreamNoiseMargin": True, "NewDownstreamAttenuation": "not a value",
                   "NewUpstreamAttenuation": 0},
            stats: {"NewCRCErrors": -1, "NewFECErrors": 0,
                    "NewLinkRetrain": "3.5", "NewErroredSecs": 0x100000000},
        })
        self.assertEqual(read_router_metrics(connection), {
            "wan_access_type": "DSL", "dsl_status": "Up",
            "dsl_upload_attenuation": 0.0, "dsl_fec_errors": 0,
        })

    def test_optional_dsl_failure_preserves_existing_router_metrics(self):
        common = ("WANCommonInterfaceConfig", "GetCommonLinkProperties")
        info = ("WANDSLInterfaceConfig", "GetInfo")
        stats = ("WANDSLInterfaceConfig", "GetStatisticsTotal")
        for error in (RuntimeError, FritzAuthorizationError, FritzSecurityError):
            for failing_action in (info, stats):
                with self.subTest(error=error, failing_action=failing_action):
                    connection = FakeConnection({
                        common: {"NewWANAccessType": "DSL",
                                 "NewLayer1DownstreamMaxBitRate": 100000000},
                        info: {"NewStatus": "Up", "NewUpstreamCurrRate": 10000},
                        stats: {"NewCRCErrors": 2},
                        failing_action: error("fixture-secret"),
                    })
                    with self.assertLogs(__name__, level="DEBUG") as log:
                        values = read_router_metrics(connection)
                    self.assertEqual(values["max_download_rate"], 100000000)
                    self.assertNotIn("dsl_crc_errors", values)
                    if failing_action == stats:
                        self.assertEqual(values["dsl_upload_sync"], 10000000)
                    else:
                        self.assertNotIn("dsl_upload_sync", values)
                    self.assertFalse(any("fixture-secret" in message for message in log.output))

    def test_wan_bandwidth_rates_are_distinct_reported_bit_rates(self):
        common = ("WANCommonInterfaceConfig", "GetCommonLinkProperties")
        addon = ("WANCommonInterfaceConfig", "X_AVM-DE_GetAddonInfos")
        dsl = ("WANDSLInterfaceConfig", "GetInfo")
        connection = FakeConnection({
            common: {
                "NewWANAccessType": "DSL", "NewPhysicalLinkStatus": "Up",
                "NewLayer1DownstreamMaxBitRate": 113288000,
                "NewX_AVM-DE_DownstreamCurrentUtilization": "1000,2000",
                "NewX_AVM-DE_UpstreamCurrentUtilization": "100,200",
            },
            dsl: {"NewStatus": "Up", "NewDownstreamCurrRate": 110001},
            addon: {
                "NewX_AVM-DE_SyncDownstream": "110001000",
                "NewX_AVM-DE_SyncUpstream": "46720000",
                "NewX_AVM-DE_BruttoDownstream": "107500000",
                "NewX_AVM-DE_BruttoUpstream": "45500000",
                "NewX_AVM-DE_TariffDataRateDownstream": "100000000",
                "NewX_AVM-DE_TariffDataRateUpstream": "40000000",
                "NewX_AVM-DE_L2Downstream": "105000000",
                "NewX_AVM-DE_L2Upstream": "45000000",
                "NewByteReceiveRate": 999999, "NewByteSendRate": 999999,
            },
        })
        values = read_router_metrics(connection)
        expected = {
            "wan_sync_download_rate": 110001000, "wan_sync_upload_rate": 46720000,
            "wan_gross_download_rate": 107500000, "wan_gross_upload_rate": 45500000,
            "wan_tariff_download_rate": 100000000, "wan_tariff_upload_rate": 40000000,
            "wan_l2_download_rate": 105000000, "wan_l2_upload_rate": 45000000,
        }
        self.assertEqual({key: values[key] for key in SCOPE["WAN_BANDWIDTH_FIELDS"]}, expected)
        self.assertEqual(values["download_rate"], 1500)
        self.assertEqual(values["upload_rate"], 150)
        self.assertEqual(values["dsl_download_sync"], 110001000)
        self.assertEqual(values["max_download_rate"], 113288000)
        self.assertEqual(connection.calls.count(addon), 1)
        self.assertNotIn(("WANCommonInterfaceConfig", "GetAddonInfos"), connection.calls)

    def test_wan_bandwidth_partial_and_invalid_values(self):
        common = ("WANCommonInterfaceConfig", "GetCommonLinkProperties")
        addon = ("WANCommonInterfaceConfig", "X_AVM-DE_GetAddonInfos")
        connection = FakeConnection({
            common: {"NewWANAccessType": "X_AVM-DE_Fiber", "NewPhysicalLinkStatus": "Up",
                     "NewLayer1DownstreamMaxBitRate": 10000000000},
            addon: {
                "NewX_AVM-DE_SyncDownstream": "10000000000",
                "NewX_AVM-DE_SyncUpstream": True,
                "NewX_AVM-DE_BruttoDownstream": "0",
                "NewX_AVM-DE_BruttoUpstream": -1,
                "NewX_AVM-DE_TariffDataRateDownstream": "unknown",
                "NewX_AVM-DE_TariffDataRateUpstream": 0.1,
                "NewX_AVM-DE_L2Downstream": "",
                "NewX_AVM-DE_L2Upstream": 0xFFFFFFFFFFFFFFFF,
            },
        })
        values = read_router_metrics(connection)
        self.assertEqual({key: values[key] for key in SCOPE["WAN_BANDWIDTH_FIELDS"] if key in values},
                         {"wan_sync_download_rate": 10000000000})
        self.assertFalse(any(service == "WANDSLInterfaceConfig" for service, _ in connection.calls))

    def test_wan_bandwidth_never_uses_legacy_or_fills_unknown_rates(self):
        common = ("WANCommonInterfaceConfig", "GetCommonLinkProperties")
        addon = ("WANCommonInterfaceConfig", "X_AVM-DE_GetAddonInfos")
        legacy = ("WANCommonInterfaceConfig", "GetAddonInfos")
        connection = FakeConnection({
            common: {"NewWANAccessType": "Ethernet", "NewLayer1DownstreamMaxBitRate": 1000000000},
            legacy: {"NewByteReceiveRate": 1234, "NewX_AVM-DE_BruttoDownstream": "1234000"},
            addon: {"NewX_AVM-DE_L2Upstream": "50000000"},
        })
        values = read_router_metrics(connection)
        self.assertEqual(values["download_rate"], 1234)
        self.assertEqual(values["wan_l2_upload_rate"], 50000000)
        self.assertNotIn("wan_gross_download_rate", values)
        self.assertNotIn("wan_sync_download_rate", values)
        self.assertEqual(connection.calls.count(addon), 1)
        self.assertEqual(connection.calls.count(legacy), 1)

    def test_wan_bandwidth_not_polled_on_inactive_or_unobserved_link(self):
        common = ("WANCommonInterfaceConfig", "GetCommonLinkProperties")
        addon = ("WANCommonInterfaceConfig", "X_AVM-DE_GetAddonInfos")
        for status in ("Down", "Initializing", "Unavailable"):
            connection = FakeConnection({
                common: {"NewWANAccessType": "DSL", "NewPhysicalLinkStatus": status},
                addon: {"NewX_AVM-DE_BruttoDownstream": "107500000"},
            })
            values = read_router_metrics(connection)
            self.assertNotIn("wan_gross_download_rate", values)
            self.assertNotIn(addon, connection.calls)
        connection = FakeConnection({addon: {"NewX_AVM-DE_BruttoDownstream": "107500000"}})
        self.assertEqual(read_router_metrics(connection), {})
        self.assertNotIn(addon, connection.calls)

    def test_optional_wan_bandwidth_errors_preserve_old_observations(self):
        common = ("WANCommonInterfaceConfig", "GetCommonLinkProperties")
        addon = ("WANCommonInterfaceConfig", "X_AVM-DE_GetAddonInfos")
        for error in (RuntimeError, FritzAuthorizationError, FritzSecurityError):
            connection = FakeConnection({
                common: {"NewWANAccessType": "DSL", "NewPhysicalLinkStatus": "Up",
                         "NewLayer1DownstreamMaxBitRate": 113288000},
                ("WANDSLInterfaceConfig", "GetInfo"): {"NewStatus": "Up",
                                                       "NewDownstreamCurrRate": 110001},
                addon: error("fixture-secret"),
            })
            with self.assertLogs(__name__, level="DEBUG") as log:
                values = read_router_metrics(connection)
            self.assertEqual(values["max_download_rate"], 113288000)
            self.assertEqual(values["dsl_download_sync"], 110001000)
            self.assertFalse(any(key in values for key in SCOPE["WAN_BANDWIDTH_FIELDS"]))
            self.assertFalse(any("fixture-secret" in message for message in log.output))

    def _metric_entity(self, metric, observations):
        from types import SimpleNamespace
        cls = next(node for node in TREE.body if isinstance(node, ast.ClassDef)
                   and node.name == "FritzBoxRouterMetricSensor")

        class CoordinatorEntity:
            def __init__(self, coordinator):
                self.coordinator = coordinator

            @property
            def available(self):
                return True

        class SensorEntity:
            _attr_entity_category = None
            _attr_entity_registry_enabled_default = True

        scope = dict(SCOPE, CoordinatorEntity=CoordinatorEntity, SensorEntity=SensorEntity,
                     DeviceInfo=dict, DOMAIN="fritzbox_network_insight",
                     EntityCategory=SimpleNamespace(DIAGNOSTIC="diagnostic"),
                     UnitOfDataRate=SimpleNamespace(MEGABITS_PER_SECOND="Mbit/s"),
                     SensorDeviceClass=SimpleNamespace(DATA_SIZE="size", DATA_RATE="rate",
                                                       DURATION="duration"),
                     SensorStateClass=SimpleNamespace(MEASUREMENT="measurement",
                                                      TOTAL_INCREASING="total_increasing"))
        exec(compile(ast.Module(body=[cls], type_ignores=[]), str(SOURCE), "exec"), scope)
        entity_type = scope["FritzBoxRouterMetricSensor"]
        router = SimpleNamespace(router_monitoring=SimpleNamespace(data=observations))
        return entity_type(router, None, "AA:BB:CC:DD:EE:FF", metric)

    def test_metric_entity_identity_and_units(self):
        observations = {
            "dsl_download_sync": 100000000, "dsl_crc_errors": 0, "device_uptime": 60,
            "wan_gross_download_rate": 107500000,
        }
        for key, unit, state_class, value in (
            ("dsl_download_sync", "bit/s", "measurement", 100000000),
            ("wan_gross_download_rate", "bit/s", "measurement", 107500000),
            ("wan_tariff_upload_rate", "bit/s", "measurement", None),
            ("dsl_crc_errors", None, "total_increasing", 0),
            ("device_uptime", "s", "measurement", 60),
            ("dsl_errored_seconds", "s", "total_increasing", None),
        ):
            with self.subTest(key=key):
                entity = self._metric_entity(key, observations)
                self.assertEqual(entity._attr_unique_id, f"host_aabbccddeeff_router_{key}")
                self.assertEqual(entity.entity_id, f"sensor.fritzbox_network_insight_aabbccddeeff_{key}")
                self.assertEqual(getattr(entity, "_attr_native_unit_of_measurement", None), unit)
                self.assertEqual(entity._attr_state_class, state_class)
                self.assertEqual(entity.native_value, value)
                self.assertEqual(entity.available, value is not None)

    def test_dsl_bandwidth_defaults_keep_primary_rates_and_optional_duplicates(self):
        observations = {
            "wan_access_type": "DSL",
            "dsl_download_sync": 110001000, "dsl_upload_sync": 46720000,
            "max_download_rate": 113411000, "max_upload_rate": 47010000,
            "dsl_download_attainable": 113411000, "dsl_upload_attainable": 47010000,
            "wan_sync_download_rate": 110001000, "wan_sync_upload_rate": 46720000,
            "wan_gross_download_rate": 109985000, "wan_gross_upload_rate": 46584000,
            "wan_tariff_download_rate": 110000000, "wan_tariff_upload_rate": 46016000,
            "wan_l2_download_rate": 107455000, "wan_l2_upload_rate": 45512000,
            "download_rate": 1082116, "upload_rate": 31377,
        }
        optional = {
            "wan_sync_download_rate", "wan_sync_upload_rate",
            "wan_gross_download_rate", "wan_gross_upload_rate",
            "wan_tariff_download_rate", "wan_tariff_upload_rate",
            "dsl_download_attainable", "dsl_upload_attainable",
        }
        for key in observations.keys() - {"wan_access_type"}:
            with self.subTest(key=key):
                entity = self._metric_entity(key, observations)
                self.assertEqual(entity._attr_entity_registry_enabled_default, key not in optional)
                self.assertEqual(entity._attr_entity_category, "diagnostic" if key in optional else None)
                self.assertEqual(entity._attr_unique_id, f"host_aabbccddeeff_router_{key}")
                self.assertEqual(entity.native_value, observations[key])
                self.assertEqual(entity._attr_suggested_unit_of_measurement, "Mbit/s")
                self.assertEqual(entity._attr_suggested_display_precision, 3)
                self.assertEqual(entity._attr_native_unit_of_measurement,
                                 "B/s" if key in {"download_rate", "upload_rate"} else "bit/s")

    def test_no_dsl_alternative_keeps_wan_sync_enabled(self):
        for access in ("Ethernet", "X_AVM-DE_Fiber", "Cable", "DSL", None):
            with self.subTest(access=access):
                observations = {
                    "wan_access_type": access,
                    "wan_sync_download_rate": 250000000,
                    "dsl_download_sync": 110001000 if access != "DSL" else 0,
                    "wan_l2_download_rate": 240000000,
                }
                for key in ("wan_sync_download_rate", "wan_l2_download_rate"):
                    entity = self._metric_entity(key, observations)
                    self.assertTrue(entity._attr_entity_registry_enabled_default)
                    self.assertIsNone(entity._attr_entity_category)

    def test_optional_defaults_are_direction_specific_and_do_not_change_measurements(self):
        observations = {
            "wan_access_type": "DSL", "dsl_download_sync": 110001000,
            "wan_sync_download_rate": 110000000, "wan_sync_upload_rate": 46720000,
            "dsl_download_attainable": 113411000, "dsl_upload_attainable": 47010000,
            "max_upload_rate": 0,
        }
        download_sync = self._metric_entity("wan_sync_download_rate", observations)
        self.assertFalse(download_sync._attr_entity_registry_enabled_default)
        self.assertEqual(download_sync.native_value, 110000000)
        for key in ("wan_sync_upload_rate", "dsl_download_attainable", "dsl_upload_attainable"):
            self.assertTrue(self._metric_entity(key, observations)._attr_entity_registry_enabled_default)
        # A later measurement does not automatically alter the registration defaults.
        del observations["dsl_download_sync"]
        self.assertFalse(download_sync._attr_entity_registry_enabled_default)
        self.assertEqual(download_sync.native_value, 110000000)

    def test_non_bandwidth_units_and_defaults_stay_unchanged(self):
        observations = {"dsl_crc_errors": 0, "dsl_download_snr_margin": 7, "uptime": 42}
        for key in observations:
            entity = self._metric_entity(key, observations)
            self.assertTrue(entity._attr_entity_registry_enabled_default)
            self.assertIsNone(entity._attr_entity_category)
            self.assertIsNone(getattr(entity, "_attr_suggested_unit_of_measurement", None))

    def test_new_router_translations_are_complete(self):
        import json
        root = SOURCE.parent
        paths = [root / "strings.json", *sorted((root / "translations").glob("*.json"))]
        for path in paths:
            names = json.loads(path.read_text(encoding="utf-8"))["entity"]["sensor"]
            for key in SCOPE["FIELDS"]:
                with self.subTest(path=path.name, key=key):
                    self.assertTrue(names["router_" + key]["name"])


if __name__ == "__main__":
    unittest.main()
