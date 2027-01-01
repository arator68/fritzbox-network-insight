"""Regression: a wired repeater advertises a different LLDP chassis MAC.

All addresses are synthetic. Preserve the reported dual-LAN-peer ambiguity
and the distinction between direct LLDP and FDB reachability.
"""
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
PKG = "_lldp_repeater_port_test"
package = types.ModuleType(PKG)
package.__path__ = [str(BASE)]
sys.modules[PKG] = package
matcher = importlib.import_module(PKG + ".topology.lldp_matcher")
model = importlib.import_module(PKG + ".topology.model")
combined = importlib.import_module(PKG + ".topology.combined")
connections = importlib.import_module(PKG + ".connection_details")


def mac(number):
    return f"02:AA:01:00:00:{number:02X}"


R, S, T, U, AP, CHASSIS, CLIENT = (mac(i) for i in range(1, 8))
PORT = "gigabitEthernet 1/0/24"


def fdb(target, label):
    return {"target_mac": target, "bridge_port": "1", "vlan_id": "1",
            "interface_name": label, "connection": "reachable_via_port"}


def mesh_link(parent, child, port, local):
    return {"source_mac": parent, "target_mac": child, "source_interface": port,
            "target_interface": local, "link_type": "LAN", "link_state": "CONNECTED"}


class LldpRepeaterPortMacTests(unittest.TestCase):
    def setUp(self):
        self.hosts = {
            R: {"name": "Router", "device_type": "router", "interface_type": "Ethernet"},
            S: {"name": "Core switch", "device_type": "switch", "interface_type": "Ethernet"},
            T: {"name": "Other switch", "device_type": "switch", "interface_type": "Ethernet"},
            U: {"name": "Upstream switch", "device_type": "switch", "interface_type": "Ethernet"},
            AP: {"name": "Repeater", "device_type": "repeater", "interface_type": "Ethernet"},
            CLIENT: {"name": "Wi-Fi client", "interface_type": "802.11"},
        }
        self.neighbor = {
            "chassis_id_subtype": "4", "chassis_id": CHASSIS,
            "port_id_subtype": "3", "port_id": AP,
            "port_description": "LAN:2", "system_name": "Repeater",
            "local_port_number": "24", "local_port_id": PORT,
        }
        self.mesh = {"nodes": [{"mac": R, "mesh_role": "master"}],
                     "links": [
                         mesh_link(R, S, "LAN:1", "gigabitEthernet 1/0/1"),
                         mesh_link(S, AP, PORT, "LAN:2"),
                         mesh_link(T, AP, None, "LAN:2"),
                         mesh_link(S, T, "gigabitEthernet 1/0/2", None),
                         {"source_mac": AP, "target_mac": CLIENT,
                          "source_interface": "AP:5G:1", "target_interface": None,
                          "link_type": "WLAN", "link_state": "CONNECTED"},
                     ]}
        self.fdb = {
            S: [fdb(R, "gigabitEthernet 1/0/1"),
                fdb(T, "gigabitEthernet 1/0/2"), fdb(AP, PORT), fdb(CLIENT, PORT)],
            U: [fdb(AP, "gigabitEthernet 1/0/3")],
        }

    def matched(self, **changes):
        return matcher.match_lldp_neighbors(
            [dict(self.neighbor, **changes)], self.hosts
        )[0]

    def snapshot(self, links=None):
        if links is None:
            links = model.build_lldp_links(S, [self.matched()])
        return combined.build_combined_topology({S: links}, self.fdb, self.hosts, self.mesh)

    def result(self, links=None):
        return connections.connection_details(AP, self.hosts[AP], self.snapshot(links))

    def test_exact_typed_repeater_port_mac_resolves_conflicting_mesh(self):
        matched = self.matched()
        self.assertEqual(matched["match_status"], "matched")
        self.assertEqual(matched["match_method"], "exact_port_mac")
        self.assertEqual(matched["chassis_mac"], CHASSIS)
        self.assertEqual(matched["matched_mac"], AP)
        links = model.build_lldp_links(S, [matched])
        self.assertEqual(links[0]["target_chassis_mac"], CHASSIS)
        self.assertEqual(links[0]["target_port_id"], AP)
        self.assertEqual(links[0]["target_mac"], AP)
        snapshot = self.snapshot(links)
        self.assertEqual(len(snapshot["direct_links"]), 1)
        self.assertNotIn(CHASSIS, {node["mac"] for node in snapshot["nodes"]})
        result = self.result(links)
        self.assertEqual(result["connection_count"], 1)
        self.assertEqual(result["connected_to_mac"], S)
        self.assertEqual(result["connected_to_port"], "LAN:2")
        self.assertEqual(result["selected_connection"]["peer_port"], PORT)
        self.assertEqual(result["connection_evidence"], "lldp_last_observed")
        self.assertEqual(len(result["mesh_reported_connections"]), 3)
        self.assertEqual(len(result["reachable_via_switch_ports"]), 2)
        self.assertEqual(connections.connection_details(
            CLIENT, self.hosts[CLIENT], snapshot)["connection_type"], "wlan")
        # Do not change the competing switch's result merely because the
        # repeater's distinct identity was resolved.
        self.assertEqual(connections.connection_details(
            T, self.hosts[T], snapshot), connections.connection_details(
            T, self.hosts[T], self.snapshot([])))

    def test_persistence_round_trip_keeps_port_match(self):
        core = types.ModuleType("homeassistant.core")
        core.HomeAssistant = object
        storage = types.ModuleType("homeassistant.helpers.storage")
        storage.Store = object
        with patch.dict(sys.modules, {"homeassistant.core": core,
                                      "homeassistant.helpers.storage": storage}):
            store = importlib.import_module(PKG + ".topology.store")
        links = model.build_lldp_links(S, [self.matched()])
        restored = store.TopologyStore.sanitize({S: links})
        self.assertEqual(restored[S], links)
        self.assertEqual(self.result(restored[S])["connected_to_mac"], S)

    def test_chassis_match_remains_preferred(self):
        self.hosts[CHASSIS] = {"name": "Existing device"}
        match = self.matched()
        self.assertEqual(match["matched_mac"], CHASSIS)
        self.assertEqual(match["match_method"], "exact_chassis_mac")

    def test_no_guessing_from_hostname_untyped_port_or_non_lan(self):
        for changes in ({"port_id_subtype": "7"}, {"port_id": mac(99)},
                        {"chassis_id_subtype": "7"}, {"port_description": "WLAN:2"},
                        {"port_description": None}, {"chassis_id": "bad"}):
            with self.subTest(changes=changes):
                self.assertEqual(self.matched(**changes)["match_status"], "unmatched")
        self.hosts[AP]["interface_type"] = "802.11"
        self.assertEqual(self.matched()["match_status"], "unmatched")
        self.hosts[AP]["interface_type"] = "Ethernet"
        self.hosts[AP]["device_type"] = "switch"
        self.assertEqual(self.matched()["match_status"], "unmatched")

    def test_duplicate_identity_or_conflicting_advertisements_are_not_matched(self):
        self.hosts["duplicate"] = {"mac": AP, "device_type": "repeater",
                                   "interface_type": "Ethernet"}
        self.assertEqual(self.matched()["match_status"], "ambiguous")
        del self.hosts["duplicate"]
        for conflicting in (dict(self.neighbor, local_port_number="23"),
                            dict(self.neighbor, chassis_id=mac(90)),
                            dict(self.neighbor, chassis_id=AP, port_id=mac(90))):
            with self.subTest(conflicting=conflicting):
                matched = matcher.match_lldp_neighbors([self.neighbor, conflicting], self.hosts)
                self.assertNotEqual(matched[0]["match_status"], "matched")

    def test_no_lldp_or_contradictory_evidence_preserves_unresolved_mesh(self):
        self.assertIsNone(self.result([])["connected_to_mac"])
        self.mesh["links"][2]["source_interface"] = "gigabitEthernet 1/0/3"
        self.assertIsNone(self.result()["connected_to_mac"])
        self.mesh["links"][2]["source_interface"] = None
        self.fdb[S][2]["interface_name"] = "gigabitEthernet 1/0/23"
        self.assertIsNone(self.result()["connected_to_mac"])

    def test_untyped_or_changed_port_match_cannot_be_promoted(self):
        match = self.matched()
        match["port_id_subtype"] = "7"
        self.assertIsNone(model.build_lldp_links(S, [match])[0]["target_mac"])
        links = model.build_lldp_links(S, [self.matched()])
        self.hosts[CHASSIS] = {"name": "Now independently identified chassis"}
        self.assertEqual(self.snapshot(links)["direct_links"], [])
        del self.hosts[CHASSIS]
        self.hosts[AP]["interface_type"] = "802.11"
        self.assertEqual(self.snapshot(links)["direct_links"], [])
        self.hosts[AP]["interface_type"] = "Ethernet"
        links[0]["target_port_id_subtype"] = "7"
        self.assertEqual(self.snapshot(links)["direct_links"], [])


if __name__ == "__main__":
    unittest.main()
