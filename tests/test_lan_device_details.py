"""Tests for conservative FDB-to-IF-MIB device detail correlation."""
import importlib.util
import json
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


def load(name):
    spec = importlib.util.spec_from_file_location(f"{PACKAGE}.{name}", ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


load("device")
model = load("device_details")
join = load("lan_device_details")
SWITCH = "D4:D6:DF:0E:1B:54"
DEVICE = "20:6E:F1:02:62:D8"


class TestLanPortDetails(unittest.TestCase):
    def test_existing_fdb_mapping_joins_measured_port(self):
        devices = {DEVICE: model.build_device_details(DEVICE, {})}
        discovery = {SWITCH: {
            "port_telemetry_status": "ok",
            "port_telemetry": json.dumps([
                {"if_index": 49159, "interface_name": "gigabitEthernet 1/0/7",
                 "reported_speed_mbps": 100, "speed_source": "ifHighSpeed",
                 "oper_status": "up"}]),
            "last_run": "2026-11-09T07:59:12+00:00",
        }}
        fdb = {SWITCH: [{
            "target_mac": DEVICE, "if_index": "49159",
            "interface_name": "gigabitEthernet 1/0/7",
            "bridge_port": "7", "connection": "reachable_via_port",
        }]}
        join.add_lan_port_details(devices, discovery, fdb)
        original = devices[DEVICE].values("lan_switch_port")
        for _ in range(3):
            join.add_lan_port_details(devices, discovery, fdb)
            self.assertEqual(devices[DEVICE].values("lan_switch_port"), original)
        item = devices[DEVICE].values("lan_switch_port")[0]
        self.assertEqual(item.value["switch_port_reported_speed_mbps"], 100)
        self.assertEqual(item.value["connection"], "reachable_via_port")
        self.assertEqual(item.source, "snmp_v3_if_mib+fdb")
        self.assertEqual(item.value["direct_connection"], "unknown")
        self.assertEqual(item.value["endpoint_access"], "unknown")
        self.assertNotIn("reported_speed_mbps", item.value)
        join.add_lan_port_details(devices, discovery, {})
        self.assertFalse(devices[DEVICE].available("lan_switch_port"))

    def test_wlan_peer_is_observed_not_inferred_from_switch(self):
        devices = {DEVICE: model.build_device_details(DEVICE, {
            "tr064": {"interface_type": "802.11"},
        })}
        devices[DEVICE].add("mesh_reported_link", {
            "peer_mac": "E0:28:6D:C0:51:38",
            "link_type": "WLAN", "link_state": "CONNECTED",
        }, source="avm_mesh")
        discovery = {SWITCH: {
            "port_telemetry_status": "ok",
            "port_telemetry": json.dumps([{
                "if_index": 49160, "interface_name": "port8",
                "reported_speed_mbps": 1000, "oper_status": "up",
            }]),
        }}
        fdb = {SWITCH: [{
            "target_mac": DEVICE, "if_index": "49160",
            "interface_name": "port8", "connection": "reachable_via_port",
        }]}
        join.add_lan_port_details(devices, discovery, fdb)
        result = devices[DEVICE].values("lan_switch_port")[0].value
        self.assertEqual(result["endpoint_access"], "wlan")
        self.assertEqual(result["wlan_peer_mac"], "E0:28:6D:C0:51:38")
        self.assertEqual(result["switch_port_reported_speed_mbps"], 1000)
        self.assertEqual(result["direct_connection"], "unknown")
        self.assertNotIn("reported_speed_mbps", result)

    def test_no_match_or_failed_telemetry_does_not_guess(self):
        devices = {DEVICE: model.build_device_details(DEVICE, {})}
        fdb = {SWITCH: [{"target_mac": DEVICE, "if_index": "49159",
                         "connection": "reachable_via_port"}]}
        join.add_lan_port_details(devices, {SWITCH: {
            "port_telemetry_status": "unavailable", "port_telemetry": "[]",
        }}, fdb)
        self.assertFalse(devices[DEVICE].available("lan_switch_port"))
        join.add_lan_port_details(devices, {SWITCH: {
            "port_telemetry_status": "ok",
            "port_telemetry": '[{"if_index":49160,"interface_name":"port8","reported_speed_mbps":1000}]',
        }}, fdb)
        self.assertFalse(devices[DEVICE].available("lan_switch_port"))


    def test_new_live_down_replaces_old_up_and_hides_speed(self):
        stamp = "2026-11-30T06:00:00+00:00"
        newer = "2026-11-30T06:01:00+00:00"
        port = {"if_index": 7, "interface_name": "port7", "oper_status": "up",
                "reported_speed_mbps": 1000, "speed_source": "ifHighSpeed"}
        devices = {DEVICE: model.build_device_details(DEVICE, {"tr064": {"interface_type":"Ethernet"}}),
                   SWITCH: model.build_device_details(SWITCH, {})}
        devices[SWITCH].add("snmp_port_telemetry", port, source="snmp_v3_if_mib", observed_at=stamp)
        discovery = {SWITCH: {"port_telemetry_status":"ok", "port_telemetry":json.dumps([port]),"last_run":stamp}}
        fdb = {SWITCH:[{"target_mac":DEVICE,"if_index":"7","interface_name":"port7","connection":"reachable_via_port"}]}
        live = {DEVICE: {"switch_port_observations":[{"switch_mac":SWITCH,"if_index":7,
                "interface_name":"port7","oper_status":"down","observed_at":newer}]}}
        join.add_lan_port_details(devices, discovery, fdb, live)
        value = devices[DEVICE].values("lan_switch_port")[0].value
        self.assertEqual(value["switch_port_oper_status"], "down")
        self.assertEqual(value["switch_port_oper_status_source"], "ifOperStatus_live")
        self.assertNotIn("switch_port_reported_speed_mbps",value)
        self.assertNotIn("reported_speed_mbps",devices[SWITCH].values("snmp_port_telemetry")[0].value)
        self.assertEqual(port["oper_status"],"up")
        self.assertEqual(port["reported_speed_mbps"],1000)

    def test_newer_full_port_measurement_wins_over_old_or_wrong_live_data(self):
        port = {"if_index":7,"interface_name":"port7","oper_status":"up","reported_speed_mbps":100}
        stamp = "2026-11-30T06:01:00+00:00"
        old = {"oper_status":"down","observed_at":"2026-11-30T06:00:00+00:00"}
        value, _ = join._current_port(port, SWITCH, stamp, {(SWITCH,7,"port7"):old})
        self.assertEqual(value,port)
        value, _ = join._current_port(port, SWITCH, stamp, {(SWITCH,7,"wrong"):old})
        self.assertEqual(value,port)
        value, _ = join._current_port({**port,"oper_status":"down"}, SWITCH, stamp,{})
        self.assertNotIn("reported_speed_mbps",value)


if __name__ == "__main__":
    unittest.main()
