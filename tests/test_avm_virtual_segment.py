"""Model the explicit AVM segment links reported in Issue #153."""
from copy import deepcopy
import importlib
from pathlib import Path
import sys
import types
import unittest

BASE = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
PKG = "_avm_virtual_segment_test"
package = types.ModuleType(PKG)
package.__path__ = [str(BASE)]
sys.modules[PKG] = package
connections = importlib.import_module(PKG + ".connection_details")
combined = importlib.import_module(PKG + ".topology.combined")
center = importlib.import_module(PKG + ".network_center_view")
DeviceDetails = importlib.import_module(PKG + ".device_details").DeviceDetails

R = "02:00:00:00:00:01"
V = "FA:CE:4A:00:00:01"
S = "02:00:00:00:00:02"
A = "02:00:00:00:00:03"
B = "02:00:00:00:00:04"
W = "02:00:00:00:00:05"
E = "02:00:00:00:00:06"
OTHER = "02:00:00:00:00:07"


def link(source, target, local=None, peer=None, kind="LAN", learned=False):
    return {"source_mac": source, "target_mac": target,
            "source_interface": local, "target_interface": peer,
            "link_type": kind, "link_state": "CONNECTED",
            "learned_via_lldp": learned, "evidence": "avm_mesh",
            "connection": "reported_by_avm"}


class AvmVirtualSegmentTests(unittest.TestCase):
    def setUp(self):
        self.hosts = {
            R: {"name": "Router", "device_type": "router", "active": True},
            S: {"name": "Switch", "device_type": "switch",
                "device_type_source": "tplink_easy_smart_discovery",
                "active": True, "interface_type": "Ethernet"},
        }
        self.mesh = {"nodes": [
            {"mac": R, "mesh_role": "master"},
            {"mac": V, "mesh_role": "unknown", "name": "Switch"},
            {"mac": S, "mesh_role": "unknown"},
        ], "links": [
            link(R, V, "LAN:3", "", learned=True),
            link(S, V, "", ""),
        ]}
        self.lldp, self.fdb = {}, {}

    def add_repeaters(self):
        self.hosts[A] = {"name": "LAN repeater A", "active": True,
                         "device_type": "repeater", "interface_type": "Ethernet"}
        self.hosts[B] = {"name": "LAN repeater B", "active": True,
                         "device_type": "repeater", "interface_type": "Ethernet"}
        self.hosts[W] = {"name": "WLAN client", "active": True, "interface_type": "802.11"}
        self.hosts[E] = {"name": "LAN client", "active": True, "interface_type": "Ethernet"}
        self.mesh["nodes"].extend([{"mac": A, "mesh_role": "slave"},
                                   {"mac": B, "mesh_role": "slave"}])
        self.mesh["links"].extend([
            link(V, A), link(B, V), link(V, E), link(A, W, "AP:5G:0", kind="WLAN"),
        ])

    def snapshot(self):
        return combined.build_combined_topology(self.lldp, self.fdb, self.hosts, self.mesh)

    def resolve(self, mac):
        return connections.connection_details(mac, self.hosts[mac], self.snapshot())

    def test_exact_reported_two_links_recover_switch_router_path(self):
        before = deepcopy(self.mesh)
        result = self.resolve(S)
        self.assertEqual(result["connected_to_mac"], R)
        self.assertEqual(result["connection_evidence"], "avm_mesh_segment")
        self.assertEqual(result["selected_connection"]["peer_port"], "LAN:3")
        self.assertEqual(result["selected_connection"]["via_segment_mac"], V)
        self.assertEqual(result["connections"], [])
        self.assertEqual(result["mesh_reported_connections"][0]["connected_to_mac"], V)
        self.assertEqual(self.mesh, before)

    def test_explicit_lan_members_and_wlan_association(self):
        # The report does not include these additional repeater links.
        # This is a separate hypothetical extension, not claimed field evidence.
        self.add_repeaters()
        for mac in (A, B, E):
            result = self.resolve(mac)
            self.assertEqual(result["connected_to_mac"], S)
            self.assertEqual(result["connection_evidence"], "avm_mesh_segment")
            self.assertIsNone(result["selected_connection"]["peer_port"])
            self.assertEqual(result["selected_connection"]["via_segment_mac"], V)
        details = DeviceDetails(W)
        details.add("mesh_reported_link", {"peer_mac": A, "link_type": "WLAN",
                    "link_state": "CONNECTED"}, source="avm_mesh")
        view = center.build_network_center(self.hosts, self.snapshot(), {W: details}, self.mesh)
        edges = {frozenset((edge["source"], edge["target"])): edge
                 for edge in view["component_edges"]}
        self.assertEqual(set(edges), {frozenset((R, S)), frozenset((S, A)), frozenset((S, B))})
        self.assertTrue(all(not edge["physical_link_confirmed"] for edge in edges.values()))
        groups = {g["component_id"]: set(g["device_ids"]) for g in view["groups"]}
        self.assertEqual(groups[S], {E})
        self.assertEqual(groups[A], {W})
        self.assertIsNone(self.resolve(W)["connected_to_mac"])
        nodes = {node["id"]: node for node in view["nodes"]}
        self.assertEqual(nodes[A]["peer"]["via_segment_mac"], V)
        self.assertEqual(nodes[A]["peer"]["connection_scope"], "logical_segment_inferred")
        self.assertNotIn("switch_port", nodes[A]["connection_metrics"])
        self.assertNotIn("port_speed", nodes[A]["connection_metrics"])

    def test_missing_repeater_link_is_not_reconstructed(self):
        self.add_repeaters()
        self.mesh["links"] = [row for row in self.mesh["links"]
                              if B not in (row["source_mac"], row["target_mac"])]
        self.assertIsNone(self.resolve(B)["connected_to_mac"])

    def test_no_mapping_to_unclassified_switch_or_global_single_switch(self):
        self.hosts[S].pop("device_type")
        self.assertEqual(self.resolve(S)["connected_to_mac"], V)
        self.hosts[S]["device_type"] = "switch"
        self.mesh["links"].pop()
        self.assertIsNone(self.resolve(S)["connected_to_mac"])

    def test_multiple_known_switches_on_segment_not_resolved(self):
        self.add_repeaters()
        self.hosts[OTHER] = {"name": "Other switch", "device_type": "switch"}
        self.mesh["links"].append(link(V, OTHER))
        self.assertEqual(self.resolve(S)["connected_to_mac"], V)
        self.assertEqual(self.resolve(A)["connected_to_mac"], V)

    def test_real_address_or_other_locally_administered_mac_not_segment(self):
        self.add_repeaters()
        self.hosts[V] = {"ip_address": "192.0.2.5", "active": True}
        self.assertEqual(self.resolve(A)["connected_to_mac"], V)
        self.hosts.pop(V)
        alias = "02:CE:4A:00:00:01"
        for record in self.mesh["nodes"]:
            if record["mac"] == V:
                record["mac"] = alias
        for row in self.mesh["links"]:
            for key in ("source_mac", "target_mac"):
                if row[key] == V:
                    row[key] = alias
        self.assertEqual(self.resolve(A)["connected_to_mac"], alias)

    def test_second_router_or_unverified_uplink_not_resolved(self):
        self.add_repeaters()
        self.mesh["links"][0]["learned_via_lldp"] = False
        self.assertEqual(self.resolve(S)["connected_to_mac"], V)
        self.mesh["links"][0]["learned_via_lldp"] = True
        self.mesh["links"].append(link(R, V, "LAN:4", learned=True))
        # Combined deduplication retains only one LAN link per pair; use
        # a distinct router node to test unambiguous anchoring.
        self.hosts[OTHER] = {"name": "Other router", "device_type": "router"}
        self.mesh["nodes"].append({"mac": OTHER, "mesh_role": "master"})
        self.mesh["links"].append(link(OTHER, V, "LAN:2", learned=True))
        self.assertEqual(self.resolve(S)["connected_to_mac"], V)

    def test_conflicting_medium_or_additional_lan_peer_not_resolved(self):
        self.add_repeaters()
        self.mesh["links"].append(link(A, R, "UPLINK:5G:0", "AP:5G:0", "WLAN"))
        self.assertEqual(self.resolve(A)["connected_to_mac"], V)
        self.mesh["links"].pop()
        self.mesh["links"].append(link(R, A, "LAN:4"))
        self.assertEqual(self.resolve(A)["connected_to_mac"], R)

    def test_no_invented_port_speed_or_alias(self):
        self.add_repeaters()
        self.hosts[A].pop("interface_type")
        result = self.resolve(A)
        self.assertEqual(result["connection_type"], "lan")
        self.assertIsNone(result["connected_to_port"])
        self.assertIsNone(result["selected_connection"]["peer_port"])
        self.assertNotIn("aliases", self.mesh)

    def test_fdb_or_lldp_conflict_does_not_infer(self):
        self.add_repeaters()
        self.lldp[OTHER] = [{"target_mac": A, "source_port_number": "1",
                             "match_status": "matched"}]
        self.assertEqual(self.resolve(A)["connected_to_mac"], V)
        self.lldp.clear()
        self.fdb[OTHER] = [{"target_mac": S, "connection": "reachable_via_port",
                            "bridge_port": "1", "interface_name": "1"}]
        self.assertEqual(self.resolve(A)["connected_to_mac"], V)

    def test_conflicting_ports_of_same_router_not_collapsed(self):
        self.mesh["links"].append(link(R, V, "LAN:4", learned=True))
        self.assertEqual(self.resolve(S)["connected_to_mac"], V)

    def test_wlan_switch_or_endpoint_never_reclassified(self):
        self.add_repeaters()
        self.hosts[S]["interface_type"] = "802.11"
        self.assertEqual(self.resolve(A)["connected_to_mac"], V)
        self.hosts[S]["interface_type"] = "Ethernet"
        self.hosts[A]["interface_type"] = "802.11"
        result = self.resolve(A)
        self.assertEqual(result["connection_type"], "wlan")
        self.assertIsNone(result["connected_to_mac"])

    def test_reverse_router_and_segment_links(self):
        for row in self.mesh["links"]:
            for a, b in (("source_mac", "target_mac"), ("source_interface", "target_interface")):
                row[a], row[b] = row[b], row[a]
        self.assertEqual(self.resolve(S)["connected_to_mac"], R)

    def test_other_active_lan_or_infrastructure_links_on_anchor_block_projection(self):
        self.add_repeaters()
        self.mesh["links"].append(link(S, OTHER))
        self.assertEqual(self.resolve(A)["connected_to_mac"], V)

    def test_disconnected_segment_member_not_inferred(self):
        self.mesh["links"][1]["link_state"] = "DISCONNECTED"
        self.assertIsNone(self.resolve(S)["connected_to_mac"])

    def test_known_nonvirtual_host_not_reinterpreted(self):
        self.hosts[V] = {"device_type": "switch", "device_type_source": "snmp_sys_object_id"}
        self.assertEqual(self.resolve(S)["connected_to_mac"], V)

    def test_independent_lldp_evidence_of_placeholder_blocks_inference(self):
        self.lldp[OTHER] = [{"target_mac": V, "source_port_number": "1",
                             "match_status": "matched"}]
        self.assertEqual(self.resolve(S)["connected_to_mac"], V)

    def test_duplicate_identical_segment_links_do_not_create_ambiguity(self):
        self.mesh["links"].extend(deepcopy(self.mesh["links"]))
        self.assertEqual(self.resolve(S)["connected_to_mac"], R)
