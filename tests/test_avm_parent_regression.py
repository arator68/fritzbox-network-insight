"""Regression tests for logical AVM parent selection."""
import importlib.util
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
PKG = "_avm_parent_regression"
package = types.ModuleType(PKG)
package.__path__ = [str(ROOT)]
sys.modules[PKG] = package
device = types.ModuleType(PKG + ".device")
device.normalize_mac = lambda value: str(value).upper() if value else None
sys.modules[device.__name__] = device
spec = importlib.util.spec_from_file_location(PKG + ".connection_details", ROOT / "connection_details.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

ROUTER = "AA:00:00:00:00:01"
SWITCH = "AA:00:00:00:00:02"
CLIENT = "AA:00:00:00:00:03"
SECOND = "AA:00:00:00:00:04"

def mesh(source, target, port):
    return dict(source_mac=source, target_mac=target, source_interface=port,
                link_type="LAN", link_state="CONNECTED")

def lldp(source, target, port):
    return dict(source_mac=source, target_mac=target, source_port_id=port,
                connection="direct_confirmed")

class AvmParentTests(unittest.TestCase):
    def test_router_client_not_switch_uplink(self):
        snapshot = dict(nodes=[dict(mac=ROUTER, name="Router", mesh_role="master")],
                        mesh_links=[mesh(ROUTER, CLIENT, "LAN:4")],
                        reachable_via_port=[dict(source_mac=SWITCH, target_mac=CLIENT,
                            interface_name="port1", connection="reachable_via_port")])
        result = mod.connection_details(CLIENT, {"interface_type": "Ethernet"}, snapshot)
        self.assertEqual(result["connected_to_mac"], ROUTER)
        self.assertEqual(result["connection_evidence"], "avm_mesh")
        self.assertEqual(result["selected_connection"]["peer_port"], "LAN:4")

    def test_switch_master_not_secondary_router(self):
        snapshot = dict(nodes=[dict(mac=ROUTER, mesh_role="master", device_type="router"),
                               dict(mac=SECOND, mesh_role="slave", device_type="router")],
                        mesh_links=[mesh(ROUTER, SWITCH, "LAN:1"), mesh(SWITCH, SECOND, "port8")],
                        direct_links=[lldp(SWITCH, ROUTER, "port1"), lldp(SWITCH, SECOND, "port8")])
        result = mod.connection_details(SWITCH, {"interface_type": "Ethernet"}, snapshot)
        self.assertEqual(result["connected_to_mac"], ROUTER)
        self.assertEqual(result["connection_count"], 2)
        self.assertEqual(result["connected_to_port"], "port1")

    def test_wlan_ignores_lldp(self):
        snapshot = dict(direct_links=[lldp(SWITCH, CLIENT, "port8")])
        result = mod.connection_details(CLIENT, {"interface_type": "802.11"}, snapshot)
        self.assertIsNone(result["connected_to_mac"])
        self.assertIsNone(result["connected_to_port"])

    def test_master_has_no_parent(self):
        snapshot = dict(nodes=[dict(mac=ROUTER, mesh_role="master")],
                        mesh_links=[mesh(ROUTER, SWITCH, "LAN:1")],
                        direct_links=[lldp(SWITCH, ROUTER, "port1")])
        result = mod.connection_details(ROUTER, {"interface_type": "Ethernet"}, snapshot)
        self.assertIsNone(result["connected_to_mac"])

    def test_legacy_manual_link_is_not_evidence(self):
        snapshot = dict(nodes=[dict(mac=ROUTER, mesh_role="master")],
                        mesh_links=[mesh(ROUTER, CLIENT, "LAN:4")],
                        manual_links=[dict(source_mac=SWITCH, target_mac=CLIENT,
                                           bridge_port="8", confirmation="user_confirmed")])
        result = mod.connection_details(CLIENT, {"interface_type": "Ethernet"}, snapshot)
        self.assertEqual(result["connected_to_mac"], ROUTER)
        self.assertEqual(result["connection_evidence"], "avm_mesh")
        self.assertEqual(result["connected_to_port"], None)
        self.assertEqual(result["selected_connection"]["peer_port"], "LAN:4")

    def test_conflicting_single_lldp_does_not_replace_avm_master(self):
        snapshot = dict(nodes=[dict(mac=ROUTER, mesh_role="master")],
                        mesh_links=[mesh(ROUTER, CLIENT, "LAN:4")],
                        direct_links=[lldp(SWITCH, CLIENT, "port8")])
        result = mod.connection_details(CLIENT, {"interface_type": "Ethernet"}, snapshot)
        self.assertEqual(result["connected_to_mac"], ROUTER)
        self.assertEqual(result["selected_connection"]["peer_port"], "LAN:4")
        self.assertEqual(result["connection_evidence"], "avm_mesh")

    def test_fdb_refines_matching_avm_router_port(self):
        uplink = mesh(ROUTER, SWITCH, "LAN:1")
        uplink["target_interface"] = "port1"
        snapshot = dict(nodes=[dict(mac=ROUTER, mesh_role="master"), dict(mac=SWITCH, device_type="switch")],
                        mesh_links=[uplink, mesh(ROUTER, CLIENT, "LAN:1")],
                        reachable_via_port=[dict(source_mac=SWITCH, target_mac=CLIENT,
                            interface_name="port4", connection="reachable_via_port")])
        host = {"interface_type": "Ethernet"}
        result = mod.connection_details(CLIENT, host, snapshot)
        self.assertEqual(result["connected_to_mac"], SWITCH)
        self.assertEqual(result["selected_connection"]["peer_port"], "port4")
        snapshot["reachable_via_port"][0]["interface_name"] = "port1"
        self.assertEqual(mod.connection_details(CLIENT, host, snapshot)["connected_to_mac"], ROUTER)
        snapshot["reachable_via_port"][0]["interface_name"] = "port4"
        snapshot["mesh_links"][1]["source_interface"] = "LAN:4"
        self.assertEqual(mod.connection_details(CLIENT, host, snapshot)["connected_to_mac"], ROUTER)

    def _refined_lan_snapshot(self, lldp_port="port16"):
        uplink = mesh(ROUTER, SWITCH, "LAN:1")
        uplink["target_interface"] = "port1"
        direct = lldp(SWITCH, CLIENT, lldp_port)
        direct["target_port_id"] = CLIENT
        direct["observed_at"] = "2026-12-01T17:15:16+00:00"
        return dict(
            nodes=[dict(mac=ROUTER, mesh_role="master"),
                   dict(mac=SWITCH, device_type="switch")],
            mesh_links=[uplink, mesh(ROUTER, CLIENT, "LAN:1")],
            direct_links=[direct],
            reachable_via_port=[dict(source_mac=SWITCH, target_mac=CLIENT,
                interface_name="port16", connection="reachable_via_port")])

    def test_refined_fdb_parent_preserves_matching_lldp_evidence(self):
        snapshot = self._refined_lan_snapshot()
        result = mod.connection_details(CLIENT, {"interface_type": "Ethernet"}, snapshot)
        self.assertEqual(result["connected_to_mac"], SWITCH)
        self.assertEqual(result["connection_evidence"], "lldp_last_observed")
        self.assertEqual(result["selected_connection"]["peer_port"], "port16")
        self.assertEqual(result["selected_connection"]["observed_at"],
                         "2026-12-01T17:15:16+00:00")
        self.assertEqual(result["connected_to_port"], CLIENT)
        self.assertEqual(result["connection_count"], 1)
        self.assertEqual(result["reachable_via_switch_ports"][0]["evidence"],
                         "fdb_reachable_via_port")

    def test_refined_parent_does_not_promote_conflicting_or_missing_lldp_port(self):
        for port in ("port17", None):
            with self.subTest(port=port):
                snapshot = self._refined_lan_snapshot(port)
                result = mod.connection_details(CLIENT, {"interface_type": "Ethernet"}, snapshot)
                self.assertEqual(result["connected_to_mac"], SWITCH)
                self.assertEqual(result["selected_connection"]["peer_port"], "port16")
                self.assertEqual(result["connection_evidence"], "fdb_reachable_via_port")

    def test_refined_parent_does_not_promote_other_or_ambiguous_neighbor(self):
        snapshot = self._refined_lan_snapshot()
        snapshot["direct_links"][0]["source_mac"] = SECOND
        result = mod.connection_details(CLIENT, {"interface_type": "Ethernet"}, snapshot)
        self.assertEqual(result["connected_to_mac"], SWITCH)
        self.assertEqual(result["connection_evidence"], "fdb_reachable_via_port")
        snapshot = self._refined_lan_snapshot()
        snapshot["direct_links"].append(lldp(SECOND, CLIENT, "port16"))
        result = mod.connection_details(CLIENT, {"interface_type": "Ethernet"}, snapshot)
        self.assertEqual(result["connected_to_mac"], SWITCH)
        self.assertEqual(result["connection_evidence"], "fdb_reachable_via_port")

    def test_matching_lldp_does_not_bypass_avm_path_validation(self):
        snapshot = self._refined_lan_snapshot()
        snapshot["mesh_links"][1]["source_interface"] = "LAN:4"
        result = mod.connection_details(CLIENT, {"interface_type": "Ethernet"}, snapshot)
        self.assertEqual(result["connected_to_mac"], ROUTER)
        self.assertEqual(result["connection_evidence"], "avm_mesh")
        snapshot = self._refined_lan_snapshot()
        result = mod.connection_details(CLIENT, {"interface_type": "802.11"}, snapshot)
        self.assertEqual(result["connection_type"], "wlan")
        self.assertIsNone(result["connected_to_mac"])
        self.assertIsNone(result["connection_evidence"])

if __name__ == "__main__":
    unittest.main()
