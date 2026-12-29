"""Reproduce the LLDP/FDB-only switch attachment from Discussion #152."""
import importlib
from pathlib import Path
import sys
import types
import unittest

BASE = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
PKG = "_snmp_mesh_attachment_test"
package = types.ModuleType(PKG)
package.__path__ = [str(BASE)]
sys.modules[PKG] = package
connections = importlib.import_module(PKG + ".connection_details")
center = importlib.import_module(PKG + ".network_center_view")
combined = importlib.import_module(PKG + ".topology.combined")


def mac(number):
    return f"02:AA:00:00:00:{number:02X}"


R, S, A = (mac(i) for i in (1, 2, 3))
WIRED = [mac(i) for i in range(12, 16)]
UPSTREAM = [R] + [mac(i) for i in range(20, 30)]
WLAN = [mac(i) for i in range(40, 74)]


def interface(port):
    return f"GigabitEthernet1/0/{port}"


def fdb_entry(target, port, vlan="1"):
    return {
        "target_mac": target, "bridge_port": str(49000 + port),
        "interface_name": interface(port), "vlan_id": vlan,
        "connection": "reachable_via_port",
    }


def mesh_link(parent, child, kind="LAN", local="LAN:3"):
    return {
        "source_mac": parent, "target_mac": child,
        "source_interface": local, "target_interface": None,
        "link_type": kind, "link_state": "CONNECTED",
    }


class SnmpMeshAttachmentTests(unittest.TestCase):
    def setUp(self):
        # Synthetic 50-MAC fixture: the reported relative port distribution,
        # without retaining the contributor's real MACs or device names.
        self.hosts = {
            R: {"name": "Router", "device_type": "router", "active": True},
            S: {"name": "Switch", "device_type": "switch", "active": True,
                "interface_type": "Ethernet"},
            A: {"name": "Repeater", "device_type": "repeater", "active": True,
                "interface_type": "Ethernet"},
        }
        for target in WIRED + UPSTREAM[1:] + WLAN:
            self.hosts[target] = {
                "name": target, "active": True,
                "interface_type": "802.11" if target in WLAN else "Ethernet",
            }
        self.mesh = {
            "nodes": [{"mac": R, "mesh_role": "master"},
                      {"mac": A, "mesh_role": "slave"}],
            # The switch does not appear in the AVM Mesh.
            "links": [mesh_link(R, client) for client in WIRED + UPSTREAM[1:] + [A]]
                     + [mesh_link(A, client, "WLAN", "AP:2G:0") for client in WLAN],
        }
        self.lldp = {S: [
            {"target_mac": R, "source_port_number": "16",
             "source_port_id": interface(16), "target_port_id": "LAN:3",
             "match_status": "matched"},
            {"target_mac": A, "source_port_number": "1",
             "source_port_id": interface(1), "match_status": "matched"},
        ]}
        self.fdb = {S: [
            *[fdb_entry(client, 16) for client in UPSTREAM],
            *[fdb_entry(client, 1) for client in [A] + WLAN],
            *[fdb_entry(client, port) for client, port in zip(WIRED, range(12, 16))],
        ]}

    def snapshot(self):
        return combined.build_combined_topology(
            self.lldp, self.fdb, self.hosts, self.mesh
        )

    def resolve(self, client):
        return connections.connection_details(client, self.hosts[client], self.snapshot())

    def test_reported_distribution_uses_lldp_uplink_not_mac_count(self):
        self.assertEqual(len(self.fdb[S]), 50)
        snapshot = self.snapshot()
        for client, port in zip(WIRED, range(12, 16)):
            with self.subTest(port=port):
                view = connections.connection_details(client, self.hosts[client], snapshot)
                self.assertEqual(view["connected_to_mac"], S)
                self.assertEqual(view["selected_connection"]["peer_port"], interface(port))
                self.assertEqual(view["connection_evidence"], "fdb_reachable_via_port")
                self.assertEqual(view["connections"], [])
                self.assertEqual(view["mesh_reported_connections"][0]["connected_to_mac"], R)
        for client in UPSTREAM[1:]:
            self.assertEqual(self.resolve(client)["connected_to_mac"], R)
        for client in WLAN:
            self.assertEqual(self.resolve(client)["connection_type"], "wlan")
            self.assertIsNone(self.resolve(client)["connected_to_mac"])

        published = connections.PublishedConnectionViews()
        published.publish(self.hosts, snapshot)
        result = center.build_network_center(self.hosts, snapshot, {}, self.mesh)
        nodes = {node["id"]: node for node in result["nodes"]}
        groups = {group["component_id"]: group["device_ids"] for group in result["groups"]}
        self.assertEqual(set(groups[S]), set(WIRED))
        for client in WIRED:
            self.assertFalse(nodes[client]["peer"]["physical_link_confirmed"])
            self.assertEqual(published.view(client)[1]["connected_to_mac"], S)
        self.assertTrue(any(
            {edge["source"], edge["target"]} == {R, S} and edge["physical_link_confirmed"]
            for edge in result["component_edges"]
        ))

    def test_fdb_without_matched_router_lldp_is_not_enough(self):
        self.lldp[S].pop(0)
        self.assertEqual(self.resolve(WIRED[0])["connected_to_mac"], R)

    def test_missing_port_mapping_does_not_invent_uplink(self):
        self.lldp[S][0].update(source_port_number="99", source_port_id="unmapped")
        self.assertEqual(self.resolve(WIRED[0])["connected_to_mac"], R)

    def test_router_mac_on_conflicting_fdb_port_is_not_refined(self):
        self.fdb[S].append(fdb_entry(R, 12))
        self.assertEqual(self.resolve(WIRED[0])["connected_to_mac"], R)

    def test_client_mac_on_multiple_ports_is_not_refined(self):
        self.fdb[S].append(fdb_entry(WIRED[0], 16))
        self.assertEqual(self.resolve(WIRED[0])["connected_to_mac"], R)

    def test_vlan_duplicate_on_same_interface_is_safe(self):
        self.fdb[S].append(fdb_entry(WIRED[0], 12, "2"))
        self.fdb[S].append(fdb_entry(R, 16, "2"))
        self.assertEqual(self.resolve(WIRED[0])["connected_to_mac"], S)

    def test_client_on_downstream_lldp_neighbor_port_is_not_assigned_to_switch(self):
        self.fdb[S] = [row for row in self.fdb[S] if row["target_mac"] != WIRED[0]]
        self.fdb[S].append(fdb_entry(WIRED[0], 1))
        self.assertEqual(self.resolve(WIRED[0])["connected_to_mac"], R)

    def test_router_port_conflicts_with_avm(self):
        self.lldp[S][0]["target_port_id"] = "LAN:4"
        self.assertEqual(self.resolve(WIRED[0])["connected_to_mac"], R)

    def test_numeric_local_port_matches_unique_fdb_interface(self):
        self.lldp[S][0]["source_port_id"] = "opaque"
        self.assertEqual(self.resolve(WIRED[0])["connected_to_mac"], S)
        self.fdb[S].append(dict(fdb_entry(mac(100), 16),
                                interface_name="GigabitEthernet2/0/16"))
        self.assertEqual(self.resolve(WIRED[0])["connected_to_mac"], R)

    def test_conflicting_active_wlan_evidence_does_not_refine(self):
        self.mesh["links"].append(mesh_link(A, WIRED[0], "WLAN", "AP:2G:0"))
        self.assertEqual(self.resolve(WIRED[0])["connected_to_mac"], R)

    def test_missing_switch_type_does_not_refine(self):
        self.hosts[S].pop("device_type")
        self.assertEqual(self.resolve(WIRED[0])["connected_to_mac"], R)

    def test_fdb_does_not_override_existing_conflicting_avm_uplink(self):
        self.mesh["links"].append(mesh_link(R, S, local="LAN:4"))
        self.assertEqual(self.resolve(WIRED[0])["connected_to_mac"], R)

    def test_multiple_avm_lan_peers_do_not_refine(self):
        self.mesh["links"].append(mesh_link(A, WIRED[0]))
        self.assertEqual(self.resolve(WIRED[0])["connected_to_mac"], R)

    def test_unmapped_second_fdb_observation_does_not_refine(self):
        self.fdb[S].append(dict(fdb_entry(WIRED[0], 11), interface_name=""))
        self.assertEqual(self.resolve(WIRED[0])["connected_to_mac"], R)

    def test_numeric_id_without_router_fdb_evidence_is_insufficient(self):
        self.fdb[S] = [row for row in self.fdb[S] if row["target_mac"] != R]
        self.assertEqual(self.resolve(WIRED[0])["connected_to_mac"], S)
        self.lldp[S][0]["source_port_id"] = "opaque"
        self.assertEqual(self.resolve(WIRED[0])["connected_to_mac"], R)

    def test_two_switch_candidates_remain_ambiguous(self):
        other = mac(90)
        self.hosts[other] = {"name": "Other", "device_type": "switch"}
        self.lldp[other] = [dict(self.lldp[S][0])]
        self.fdb[other] = [fdb_entry(R, 16), fdb_entry(WIRED[0], 12)]
        self.assertEqual(self.resolve(WIRED[0])["connected_to_mac"], R)

    def test_confirmed_client_link_keeps_lldp_evidence(self):
        self.lldp[S].append({
            "target_mac": WIRED[0], "source_port_number": "12",
            "source_port_id": interface(12), "match_status": "matched",
        })
        result = self.resolve(WIRED[0])
        self.assertEqual(result["connected_to_mac"], S)
        self.assertEqual(result["connection_evidence"], "lldp_last_observed")

    def test_missing_tr064_interface_uses_unambiguous_mesh_lan(self):
        self.hosts[WIRED[0]].pop("interface_type")
        result = self.resolve(WIRED[0])
        self.assertEqual(result["connected_to_mac"], S)
        self.assertEqual(result["connection_type"], "lan")
