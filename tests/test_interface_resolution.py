"""Regression: AVM host-list Ethernet can describe a WLAN client's backhaul."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import importlib
import json
import sys
import types
import unittest

BASE = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
PKG = "_interface_resolution_test"
package = types.ModuleType(PKG)
package.__path__ = [str(BASE)]
sys.modules[PKG] = package
resolve = importlib.import_module(PKG + ".interface_resolution").resolve_host_interfaces
details_model = importlib.import_module(PKG + ".device_details")
lan = importlib.import_module(PKG + ".lan_device_details")
model = importlib.import_module(PKG + ".network_center_view")
connection = importlib.import_module(PKG + ".connection_details")

CLIENT = "00:00:00:00:00:01"
AP = "00:00:00:00:00:02"
SWITCH = "00:00:00:00:00:03"
OTHER = "00:00:00:00:00:04"
NOW = datetime(2026, 12, 27, 20, 10, tzinfo=timezone.utc)
STAMP = NOW.isoformat()


class InterfaceResolutionTests(unittest.TestCase):
    def setUp(self):
        self.hosts = {
            CLIENT: {"mac": CLIENT, "name": "WLAN client", "active": True,
                     "interface_type": "Ethernet", "raw": {"InterfaceType": "Ethernet"}},
            AP: {"mac": AP, "name": "Mesh repeater", "active": True, "interface_type": "Ethernet",
                 "device_type": "repeater", "mesh_role": "slave"},
            SWITCH: {"mac": SWITCH, "name": "Switch", "active": True,
                     "interface_type": "Ethernet", "device_type": "switch"},
            OTHER: {"mac": OTHER, "name": "LAN client", "active": True, "interface_type": "Ethernet"},
        }
        self.link = {"source_mac": CLIENT, "target_mac": AP, "source_interface": None,
                     "target_interface": "AP:2G:0", "link_type": "WLAN", "link_state": "CONNECTED"}
        self.mesh = {"nodes": [{"mac": AP, "mesh_role": "slave"}],
                     "links": [self.link], "aliases": {}}

    def apply(self, stamp=STAMP):
        resolve(self.hosts, self.mesh, stamp, now=NOW)
        return self.hosts[CLIENT]

    def test_corrected_client_and_source(self):
        self.hosts[CLIENT]["_port_loss"] = {"switch_mac": SWITCH}
        self.hosts[CLIENT]["switch_port_observations"] = [{"switch_mac": SWITCH}]
        host = self.apply()
        self.assertNotIn("_port_loss", host)
        self.assertNotIn("switch_port_observations", host)
        self.assertEqual(host["interface_type"], "802.11")
        self.assertEqual(host["interface_type_source"], "avm_mesh")
        self.assertEqual(host["tr064_interface_type"], "Ethernet")
        self.assertEqual(host["raw"]["InterfaceType"], "Ethernet")
        self.assertEqual(host["interface_type_observed_at"], STAMP)
        for mac in (AP, SWITCH, OTHER):
            self.assertEqual(self.hosts[mac]["interface_type"], "Ethernet")

    def test_reversed_link(self):
        self.mesh["links"] = [{"target_mac": CLIENT, "source_mac": AP,
                               "target_interface": None, "source_interface": "AP:2G:0",
                               "link_type": "WLAN", "link_state": "CONNECTED"}]
        self.assertEqual(self.apply()["interface_type"], "802.11")

    def test_same_ap_multiple_links(self):
        self.mesh["links"].append(dict(self.link, target_interface="AP:5G:0"))
        self.assertEqual(self.apply()["interface_type"], "802.11")

    def test_multiple_aps_are_ambiguous(self):
        self.mesh["links"].append(dict(self.link, target_mac=OTHER))
        self.assertEqual(self.apply()["interface_type"], "Ethernet")

    def test_explicit_connected_lan_conflicts(self):
        self.mesh["links"].append(dict(self.link, target_mac=SWITCH, link_type="LAN"))
        self.assertEqual(self.apply()["interface_type"], "Ethernet")

    def test_disconnected_stale_and_missing_mesh_fall_back(self):
        self.assertEqual(self.apply()["interface_type"], "802.11")
        for stamp in (None, "invalid", "2026-12-27T20:10:00",
                      (NOW - timedelta(minutes=17)).isoformat()):
            self.assertEqual(self.apply(stamp)["interface_type"], "Ethernet")
        self.assertEqual(self.apply()["interface_type"], "802.11")
        self.link["link_state"] = "DISCONNECTED"
        self.assertEqual(self.apply()["interface_type"], "Ethernet")
        self.assertNotIn("interface_type_observed_at", self.hosts[CLIENT])

    def test_infrastructure_inactive_and_unproven_interface(self):
        for fields in ({"active": False}, {"device_type": "repeater"}, {"mesh_role": "slave"}):
            with self.subTest(fields=fields):
                original = self.hosts[CLIENT].copy()
                self.hosts[CLIENT].update(fields)
                self.assertEqual(self.apply()["interface_type"], "Ethernet")
                self.hosts[CLIENT] = original
        self.link["target_interface"] = None
        self.assertEqual(self.apply()["interface_type"], "Ethernet")

    def test_complete_projection_to_network_center(self):
        self.apply()
        details = {mac: details_model.details_from_host(host) for mac, host in self.hosts.items()}
        for device in details.values():
            details_model.add_mesh_link_details(device, [self.link])
        client = details[CLIENT]
        self.assertEqual([o.value for o in client.values("interface_type")], ["802.11"])
        self.assertEqual([o.value for o in client.values("tr064_interface_type")], ["Ethernet"])
        path = {"source_mac": SWITCH, "target_mac": CLIENT, "if_index": 8,
                "interface_name": "gigabitEthernet 1/0/8", "connection": "reachable_via_port"}
        discovery = {SWITCH: {"port_telemetry_status": "ok", "port_telemetry": json.dumps([
            {"if_index": 8, "interface_name": path["interface_name"], "reported_speed_mbps": 1000}
        ])}}
        lan.add_lan_port_details(details, discovery, {SWITCH: [path]})
        self.assertEqual(client.values("lan_switch_port")[0].value["endpoint_access"], "wlan")
        snapshot = {"nodes": [dict(host, mac=mac) for mac, host in self.hosts.items()],
                    "mesh_links": [self.link], "reachable_via_port": [path]}
        self.assertEqual(connection.connection_details(CLIENT, self.hosts[CLIENT], snapshot)["connection_type"], "wlan")
        view = model.build_network_center(self.hosts, snapshot, details, self.mesh)
        nodes = {n["id"]: n for n in view["nodes"]}
        groups = {g["component_id"]: g["device_ids"] for g in view["groups"]}
        self.assertIn(CLIENT, groups[AP])
        self.assertEqual(nodes[CLIENT]["peer"]["mac"], AP)
        self.assertEqual(nodes[CLIENT]["peer"]["evidence"], "avm_mesh")
        self.assertNotIn("port_speed", nodes[CLIENT]["connection_metrics"])
        self.assertNotIn("switch_port", nodes[CLIENT]["connection_metrics"])
        self.assertNotIn(CLIENT, view["unassigned_ids"])


if __name__ == "__main__":
    unittest.main()
