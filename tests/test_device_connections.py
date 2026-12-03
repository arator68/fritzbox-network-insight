"""Tests for evidence-preserving per-device topology resolution."""
import unittest

from test_internal_graph import _load_module, PACKAGE

resolve_device_connections = _load_module(
    f"{PACKAGE}.device_connections", "device_connections.py"
).resolve_device_connections


SWITCH = "D4:D6:DF:0E:1B:54"
ROUTER = "04:B4:FE:18:79:65"
CLIENT = "AA:BB:CC:DD:EE:01"
NAS = "AA:BB:CC:DD:EE:02"


class DeviceConnectionsTests(unittest.TestCase):
    def test_fdb_only_never_creates_physical_link(self):
        graph = {
            "nodes": {NAS: {"name": "NAS"}},
            "lan_port_memberships": [{
                "switch_mac": SWITCH, "bridge_port": "49155",
                "vlan_id": "1", "interface_names": ["gigabitEthernet 1/0/3"],
                "members": [{"mac": NAS}],
            }],
        }
        result = resolve_device_connections(graph)
        self.assertEqual(result[0]["connection_type"], "reachable_via_port")
        self.assertFalse(result[0]["physical_link_confirmed"])
        self.assertEqual(result[0]["bridge_port"], "49155")

    def test_wlan_parent_takes_precedence_over_fdb(self):
        graph = {
            "lan_port_memberships": [{
                "switch_mac": SWITCH, "bridge_port": "49153",
                "vlan_id": "1", "members": [{"mac": CLIENT}],
            }],
            "wlan_attachments": {CLIENT: {"parent_mac": ROUTER}},
        }
        result = resolve_device_connections(graph)[0]
        self.assertEqual(result["connection_type"], "wlan")
        self.assertEqual(result["parent_mac"], ROUTER)
        self.assertFalse(result["physical_link_confirmed"])

    def test_history_only_is_historical_not_online(self):
        graph = {"port_history": [{
            "target_mac": NAS, "source_mac": SWITCH,
            "bridge_port": "49155", "last_seen": "2026-11-08T09:00:00+00:00",
        }]}
        result = resolve_device_connections(graph)[0]
        self.assertEqual(result["status"], "historical")
        self.assertEqual(result["connection_type"], "last_known_port")
        self.assertFalse(result["physical_link_confirmed"])

    def test_confirmed_lldp_is_physical(self):
        graph = {"links": [{
            "source_mac": SWITCH, "target_mac": ROUTER,
            "medium": "lan", "evidence": "lldp",
        }]}
        result = resolve_device_connections(graph)[0]
        self.assertTrue(result["physical_link_confirmed"])
        self.assertEqual(result["parent_mac"], SWITCH)
        self.assertEqual(result["evidence"], "lldp")

    def test_confirmed_downstream_switch_is_transit_not_direct_cable(self):
        downstream = "EC:75:0C:C2:68:F7"
        graph = {"lan_port_memberships": [{
            "switch_mac": SWITCH, "bridge_port": "49154", "vlan_id": "1",
            "members": [
                {"mac": downstream, "physical_link_confirmed": True,
                 "relationship": "confirmed_neighbor", "evidence": "lldp"},
                {"mac": CLIENT, "physical_link_confirmed": False,
                 "relationship": "reachable_via_port"},
            ],
        }], "links": [{
            "source_mac": SWITCH, "target_mac": downstream,
            "medium": "lan", "evidence": "lldp",
        }]}
        entries = {e["mac"]: e for e in resolve_device_connections(graph)}
        self.assertEqual(entries[CLIENT]["transit_neighbor_mac"], downstream)
        self.assertFalse(entries[CLIENT]["physical_link_confirmed"])
        self.assertEqual(entries[CLIENT]["connection_type"], "reachable_via_port")
        self.assertTrue(entries[downstream]["physical_link_confirmed"])

    def test_legacy_manual_graph_does_not_confirm_neighbor_or_transit(self):
        graph = {"lan_port_memberships": [{
            "switch_mac": SWITCH, "bridge_port": "49154", "vlan_id": "1",
            "members": [
                {"mac": NAS, "physical_link_confirmed": True,
                 "relationship": "confirmed_neighbor", "evidence": "user_confirmed"},
                {"mac": CLIENT, "relationship": "reachable_via_port"},
            ],
        }], "links": [{
            "source_mac": SWITCH, "target_mac": NAS,
            "medium": "lan", "evidence": "user_confirmed",
        }]}
        entries = {item["mac"]: item for item in resolve_device_connections(graph)}
        self.assertFalse(entries[NAS]["physical_link_confirmed"])
        self.assertEqual(entries[NAS]["port_relationship"], "reachable_via_port")
        self.assertEqual(entries[NAS]["evidence"], "fdb_reachability")
        self.assertIsNone(entries[CLIENT]["transit_neighbor_mac"])

    def test_repeater_fdb_does_not_prove_backhaul(self):
        repeater = "BA:FC:7D:AE:37:B9"
        graph = {
            "lan_port_memberships": [{
                "switch_mac": SWITCH, "bridge_port": "49153", "vlan_id": "1",
                "members": [{"mac": repeater}, {"mac": CLIENT}],
            }],
            "wlan_attachments": {CLIENT: {"parent_mac": repeater}},
        }
        entries = {e["mac"]: e for e in resolve_device_connections(graph)}
        self.assertEqual(entries[CLIENT]["wlan_parent_connection"], "fdb_reachable_only")
        self.assertEqual(entries[CLIENT]["parent_mac"], repeater)
        self.assertFalse(entries[repeater]["physical_link_confirmed"])

    def test_ambiguous_confirmed_neighbors_no_transit_choice(self):
        graph = {"lan_port_memberships": [{
            "switch_mac": SWITCH, "bridge_port": "49153", "vlan_id": "1",
            "members": [
                {"mac": ROUTER, "physical_link_confirmed": True, "evidence": "lldp"},
                {"mac": NAS, "physical_link_confirmed": True, "evidence": "lldp"},
                {"mac": CLIENT},
            ],
        }]}
        entries = {e["mac"]: e for e in resolve_device_connections(graph)}
        self.assertIsNone(entries[CLIENT]["transit_neighbor_mac"])

    def test_avm_logical_lan_does_not_confirm_cable(self):
        graph = {"links": [{
            "source_mac": SWITCH, "target_mac": ROUTER,
            "medium": "lan", "evidence": "avm_mesh",
        }]}
        self.assertEqual(resolve_device_connections(graph), [])


if __name__ == "__main__":
    unittest.main()
