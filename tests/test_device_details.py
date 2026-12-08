"""Regression tests for the pure device detail model."""
import importlib.util
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
PACKAGE = "fritzbox_network_insight"
if PACKAGE not in sys.modules:
    package = types.ModuleType(PACKAGE)
    package.__path__ = [str(ROOT)]
    sys.modules[PACKAGE] = package


def _load(name):
    spec = importlib.util.spec_from_file_location(f"{PACKAGE}.{name}", ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_load("device")
model = _load("device_details")
diagnostics = _load("device_diagnostics")


class TestDeviceDetails(unittest.TestCase):
    def test_diagnostics_selects_mac_and_retains_provenance(self):
        one = model.build_device_details(
            "D4:D6:DF:0E:1B:54",
            {"snmp": {"snmp_system_name": "SG3428"}},
            observed_at="2026-11-09T08:00:00+00:00",
        )
        two = model.build_device_details("04:B4:FE:18:79:65", {"tr064": {"online": True}})
        result = diagnostics.device_details_snapshot(
            {one.mac: one, two.mac: two}, "d4:d6:df:0e:1b:54"
        )
        self.assertEqual(result["device_count"], 1)
        self.assertEqual(
            result["devices"][one.mac]["snmp_system_name"][0]["source"], "snmp"
        )
        self.assertEqual(
            result["devices"][one.mac]["snmp_system_name"][0]["observed_at"],
            "2026-11-09T08:00:00+00:00",
        )
        self.assertEqual(
            diagnostics.device_details_snapshot({one.mac: one}, "bad")["error"],
            "Invalid MAC address",
        )

    def test_optional_wlan_band_and_rx_rates(self):
        details = model.build_device_details("20:6E:F1:02:62:D8", {})
        model.add_wlan_details(details, {
            "wlan_configuration_1": {
                "wifi_frequency_band_mhz": 2400,
                "wifi_speed_rx_mbps": 86,
                "wifi_speed_max_mbps": 143,
                "wifi_speed_rx_max_mbps": 143,
            }
        })
        self.assertEqual(details.values("wifi_frequency_band_mhz")[0].value, 2400)
        self.assertEqual(details.values("wifi_speed_rx_mbps")[0].value, 86)
        self.assertFalse(details.available("wifi_signal_dbm"))

    def test_wlan_observation_timestamp_and_deduplication(self):
        details = model.build_device_details("20:6E:F1:02:62:D8", {})
        captured = "2026-11-09T07:50:00+00:00"
        model.add_wlan_details(details, {
            "wlan_configuration_1": {"wifi_channel": 11, "wifi_guest": False},
            "wlan_configuration_2": {"wifi_channel": 11},
        }, observed_at=captured)
        self.assertEqual(len(details.values("wifi_channel")), 1)
        self.assertEqual(details.values("wifi_channel")[0].observed_at, captured)
        self.assertEqual(details.values("wifi_guest")[0].observed_at, captured)

    def test_repeated_wlan_instances_are_deduplicated(self):
        details = model.build_device_details("20:6E:F1:02:62:D8", {})
        repeated = {"wifi_channel": 11, "wifi_channel_width": 20,
                    "wifi_signal_strength": 70, "wifi_speed_mbps": 86,
                    "wifi_guest": False}
        model.add_wlan_details(details, {
            "wlan_configuration_1": repeated,
            "wlan_configuration_2": repeated,
            "wlan_configuration_3": repeated,
        })
        for key, expected in repeated.items():
            self.assertEqual(len(details.values(key)), 1)
            self.assertEqual(details.values(key)[0].value, expected)
        self.assertFalse(details.available("wifi_signal_dbm"))
        self.assertFalse(details.available("wifi_band"))

    def test_host_wlan_speed_is_not_lan_speed(self):
        details = model.details_from_host({
            "mac": "20:6E:F1:02:62:D8",
            "interface_type": "802.11",
            "raw": {"X_AVM-DE_Speed": 81},
        })
        self.assertEqual(details.values("tr064_host_speed_mbps")[0].value, 81)
        self.assertFalse(details.available("lan_speed_mbps"))

    def test_identity_and_source_provenance(self):
        details = model.build_device_details(
            "d4:d6:df:0e:1b:54",
            {"snmp": {"device_type": "switch", "port": 1},
             "avm_mesh": {"device_type": "unknown", "name": "SG3428"}},
        )
        self.assertEqual(details.mac, "D4:D6:DF:0E:1B:54")
        self.assertEqual([x.source for x in details.values("device_type")], ["snmp", "avm_mesh"])
        self.assertEqual(details.values("port")[0].value, 1)

    def test_missing_values_omitted_but_false_and_zero_retained(self):
        details = model.build_device_details(
            "04:B4:FE:18:79:65",
            {"tr064": {"wifi_signal": None, "name": " ", "online": False, "speed": 0}},
        )
        self.assertFalse(details.available("wifi_signal"))
        self.assertFalse(details.available("name"))
        self.assertIs(details.values("online")[0].value, False)
        self.assertEqual(details.values("speed")[0].value, 0)

    def test_host_adapter_keeps_sources_and_omits_missing_fields(self):
        details = model.details_from_host({
            "mac": "04:B4:FE:18:79:65",
            "name": "fritz.box",
            "active": False,
            "dns_name": None,
            "mesh_role": "master",
            "raw": {"X_AVM-DE_Speed": "1000", "InterfaceType": "Ethernet"},
        })
        self.assertEqual(details.values("online")[0].value, False)
        self.assertEqual(details.values("online")[0].source, "tr064")
        self.assertEqual(details.values("mesh_role")[0].source, "avm_mesh")
        self.assertEqual(details.values("tr064_host_speed_mbps")[0].value, "1000")
        self.assertFalse(details.available("dns_name"))
        self.assertFalse(details.available("wifi_signal"))

    def test_snmp_port_telemetry_in_diagnostics(self):
        details = model.build_device_details("D4:D6:DF:0E:1B:54", {})
        model.add_snmp_details(details, {
            "protocols": ["snmp"],
            "port_telemetry_status": "ok",
            "port_telemetry": '[{"if_index":1,"interface_name":"gigabitEthernet 1/0/1","reported_speed_mbps":1000,"speed_source":"ifHighSpeed","oper_status":"up"}]',
            "last_run": "2026-11-09T08:00:00+00:00",
        })
        result = diagnostics.device_details_snapshot({details.mac: details}, details.mac)
        ports = result["devices"][details.mac]["snmp_port_telemetry"]
        self.assertEqual(ports[0]["value"]["reported_speed_mbps"], 1000)
        self.assertEqual(ports[0]["source"], "snmp_v3_if_mib")
        self.assertEqual(ports[0]["observed_at"], "2026-11-09T08:00:00+00:00")
        self.assertNotIn("duplex", ports[0]["value"])
        self.assertNotIn("connected_device", ports[0]["value"])

    def test_unavailable_snmp_ports_are_not_invented(self):
        details = model.build_device_details("D4:D6:DF:0E:1B:54", {})
        model.add_snmp_details(details, {
            "protocols": ["snmp"], "port_telemetry_status": "unavailable",
        })
        self.assertFalse(details.available("snmp_port_telemetry"))
        self.assertEqual(details.values("snmp_port_telemetry_status")[0].value, "unavailable")

    def test_snmp_only_actual_nonsecret_observations(self):
        details = model.build_device_details("D4:D6:DF:0E:1B:54", {})
        model.add_snmp_details(details, {
            "protocols": ["snmp"], "sys_name": "SG3428",
            "fdb_entry_count": "22", "auth_password": "SECRET",
            "last_run": "2026-11-09T08:00:00+00:00",
        })
        self.assertEqual(details.values("snmp_system_name")[0].source, "snmp_v3")
        self.assertEqual(details.values("fdb_entry_count")[0].value, "22")
        self.assertFalse(details.available("auth_password"))
        self.assertFalse(details.available("snmp_system_description"))

    def test_lldp_and_mesh_do_not_claim_physical_cable(self):
        details = model.build_device_details("D4:D6:DF:0E:1B:54", {})
        model.add_mesh_link_details(details, [{
            "source_mac": "D4:D6:DF:0E:1B:54",
            "target_mac": "04:B4:FE:18:79:65", "link_type": "lan",
        }])
        model.add_lldp_link_details(details, {
            "D4:D6:DF:0E:1B:54": [{
                "target_mac": "04:B4:FE:18:79:65",
                "source_port_id": "gigabitEthernet 1/0/1",
                "target_port_id": "LAN 1", "match_status": "matched",
                "observed_at": "2026-11-09T08:00:00+00:00",
            }]
        })
        self.assertEqual(details.values("mesh_reported_link")[0].source, "avm_mesh")
        self.assertEqual(details.values("lldp_observed_link")[0].source, "lldp")
        self.assertFalse(details.available("physical_cable"))

    def test_wlan_values_preserve_instance_and_do_not_infer_band(self):
        details = model.build_device_details("68:F6:3B:6B:48:0A", {})
        model.add_wlan_details(details, {
            "wlan_configuration_2": {
                "wifi_speed_mbps": 433, "wifi_signal_strength": 68,
                "wifi_channel": 44, "wifi_guest": False,
            }
        })
        self.assertEqual(details.values("wifi_channel")[0].source, "tr064_wlan_configuration_2")
        self.assertEqual(details.values("wifi_speed_mbps")[0].value, 433)
        self.assertIs(details.values("wifi_guest")[0].value, False)
        self.assertFalse(details.available("wifi_band"))
        self.assertFalse(details.available("wifi_signal_rx_dbm"))

    def test_indexed_link_details_equal_full_scan_including_duplicates(self):
        a, b, c = "00:11:22:33:44:55", "00:11:22:33:44:66", "00:11:22:33:44:77"
        edge = {"source_mac": a, "target_mac": b, "link_type": "WLAN",
                "link_state": "CONNECTED"}
        mesh = [edge, dict(edge), {"source_mac": b, "target_mac": b},
                {"source_mac": a.lower().replace(":", "-"), "target_mac": c},
                {"source_mac": c, "target_mac": None}, None,
                {"source_mac": [], "target_mac": a}]
        lldp_row = {"target_mac": b.lower().replace(":", "-"),
                    "source_port_id": "1", "target_port_id": "2",
                    "match_status": "matched", "observed_at": "one"}
        lldp = {
            a.lower().replace(":", "-"): [lldp_row, dict(lldp_row),
                                          {"target_mac": a}, None],
            b: [{"target_mac": a, "observed_at": "two"},
                {"target_mac": None}],
            "invalid": [{"target_mac": c, "observed_at": "three"}],
        }
        mesh_index, lldp_index = model.index_device_detail_links(mesh, lldp)
        for mac in (a, b, c, "00:11:22:33:44:88"):
            expected = model.DeviceDetails(mac)
            model.add_mesh_link_details(expected, mesh)
            model.add_lldp_link_details(expected, lldp)
            actual = model.DeviceDetails(mac)
            model.add_mesh_link_details(actual, mesh_index.get(mac, []))
            model.add_lldp_link_details(actual, lldp_index.get(mac, {}))
            self.assertEqual(actual.observations, expected.observations)
        self.assertNotIn("00:11:22:33:44:88", mesh_index)

    def test_link_index_traverses_raw_sources_once(self):
        class CountedList(list):
            def __init__(self, rows):
                super().__init__(rows)
                self.iterations = 0

            def __iter__(self):
                self.iterations += 1
                return super().__iter__()

        a, b = "00:11:22:33:44:55", "00:11:22:33:44:66"
        mesh = CountedList([{"source_mac": a, "target_mac": b}])
        rows = CountedList([{"target_mac": b}])
        mesh_index, lldp_index = model.index_device_detail_links(mesh, {a: rows})
        for i in range(100):
            mac = f"00:11:22:33:44:{i:02X}"
            details = model.DeviceDetails(mac)
            model.add_mesh_link_details(details, mesh_index.get(mac, []))
            model.add_lldp_link_details(details, lldp_index.get(mac, {}))
        self.assertEqual(mesh.iterations, 1)
        self.assertEqual(rows.iterations, 1)

    def test_invalid_identity_and_missing_source_rejected(self):
        with self.assertRaises(ValueError):
            model.build_device_details("invalid", {"tr064": {"name": "x"}})
        with self.assertRaises(ValueError):
            model.build_device_details("04:B4:FE:18:79:65", {"": {"name": "x"}})


if __name__ == "__main__":
    unittest.main()
