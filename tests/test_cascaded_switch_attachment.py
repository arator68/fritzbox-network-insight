"""Logical FDB routing through known switches, based on Issue #161.

All addresses, interface indices and observations are synthetic. The reported
port names, topology and absence of downstream LLDP are retained.
"""
import importlib
from pathlib import Path
import sys
import types
import unittest

BASE = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
PKG = "_cascaded_switch_test"
package = types.ModuleType(PKG)
package.__path__ = [str(BASE)]
sys.modules[PKG] = package
connections = importlib.import_module(PKG + ".connection_details")
center = importlib.import_module(PKG + ".network_center_view")
combined = importlib.import_module(PKG + ".topology.combined")


def mac(number):
    return f"02:AA:00:00:00:{number:02X}"


R, S, T, C, OTHER, W, X = (mac(i) for i in range(1, 8))
A_UP = "Tw1/0/24"
A_DOWN = "Tw1/0/15"
B_UP = "gigabitEthernet 1/0/8 : copper"
B_END = "gigabitEthernet 1/0/1 : copper"


def fdb(target, label, vlan="1", bridge_port="1"):
    return {"target_mac": target, "bridge_port": bridge_port, "vlan_id": vlan,
            "interface_name": label, "connection": "reachable_via_port"}


def mesh_link(parent, child, port="LAN:1", local=None):
    return {"source_mac": parent, "target_mac": child, "source_interface": port,
            "target_interface": local, "link_type": "LAN", "link_state": "CONNECTED"}


def lldp(target, label, number, remote=None):
    return {"target_mac": target, "source_port_number": str(number),
            "source_port_id": label, "target_port_id": remote, "match_status": "matched"}


class CascadedSwitchAttachmentTests(unittest.TestCase):
    def setUp(self):
        self.hosts = {
            R: {"name": "FRITZ!Box", "device_type": "router", "active": True},
            S: {"name": "SG3428X-M2", "device_type": "switch", "active": True,
                "interface_type": "Ethernet"},
            T: {"name": "T1500G-8T", "device_type": "switch", "active": True,
                "interface_type": "Ethernet"},
            C: {"name": "PS5", "active": True, "interface_type": "Ethernet"},
            OTHER: {"name": "Other device", "active": True, "interface_type": "Ethernet"},
            W: {"name": "WLAN", "active": True, "interface_type": "802.11"},
        }
        self.mesh = {"nodes": [{"mac": R, "mesh_role": "master"}],
                     "links": [mesh_link(R, client) for client in (T, C, OTHER, W)]}
        self.lldp = {S: [lldp(R, A_UP, 24, "LAN:1")]}
        self.fdb = {
            S: [fdb(R, A_UP), fdb(T, A_DOWN), fdb(C, A_DOWN),
                fdb(OTHER, "Tw1/0/7"), fdb(W, A_DOWN)],
            T: [fdb(R, B_UP), fdb(S, B_UP), fdb(C, B_END),
                fdb(OTHER, B_UP), fdb(W, B_END)],
        }

    def snapshot(self):
        return combined.build_combined_topology(self.lldp, self.fdb, self.hosts, self.mesh)

    def resolve(self, client=C):
        return connections.connection_details(client, self.hosts[client], self.snapshot())

    def assert_parent(self, client, parent, port):
        result = self.resolve(client)
        self.assertEqual(result["connected_to_mac"], parent)
        self.assertEqual(result["selected_connection"]["peer_port"], port)
        return result

    def setup_repeater_cascade(self):
        repeater = mac(9)
        port = "gigabitEthernet 1/0/3 : copper"
        self.hosts[repeater] = {"name": "Repeater", "device_type": "repeater",
                                "interface_type": "Ethernet", "active": True}
        self.mesh["links"] = [row for row in self.mesh["links"] if row["target_mac"] != T]
        self.mesh["links"].extend([mesh_link(R, repeater),
                                   mesh_link(T, repeater, port=port)])
        self.lldp[S].append(lldp(T, A_DOWN, 15, B_UP))
        self.fdb[S].append(fdb(repeater, A_DOWN))
        self.fdb[T].append(fdb(repeater, port))
        return repeater, port

    def test_issue_161_repeater_below_cascaded_switch(self):
        repeater, port = self.setup_repeater_cascade()
        # With an AVM uplink on the first switch the old resolver stops
        # there instead of descending to T; this reproduces both reported
        # erroneous parent assignments.
        self.mesh["links"].append(mesh_link(R, S, local=A_UP))
        result = self.assert_parent(repeater, T, port)
        self.assertEqual(result["connection_evidence"], "fdb_reachable_via_port")
        self.assertEqual(result["connections"], [])
        self.assertEqual({row["connected_to_mac"] for row in result["mesh_reported_connections"]}, {R, T})
        switch = self.assert_parent(T, S, A_DOWN)
        self.assertEqual(switch["connection_evidence"], "lldp_last_observed")
        self.assertEqual({row["connected_to_mac"] for row in switch["mesh_reported_connections"]}, {repeater})
        self.assert_parent(C, T, B_END)
        snapshot = self.snapshot()
        published = connections.PublishedConnectionViews()
        published.publish(self.hosts, snapshot)
        self.assertEqual(published.view(repeater)[1], result)
        view = center.build_network_center(self.hosts, snapshot, {}, self.mesh)
        nodes = {node["id"]: node for node in view["nodes"]}
        self.assertEqual(nodes[repeater]["peer"]["mac"], T)
        self.assertEqual(nodes[T]["peer"]["mac"], S)
        self.assertEqual(view["layout_rows"], [[R], [S], [T], [repeater]])
        self.assertEqual({frozenset((e["source"], e["target"])) for e in view["component_edges"]},
                         {frozenset((R, S)), frozenset((S, T)), frozenset((T, repeater))})
        edge = next(e for e in view["component_edges"] if {e["source"], e["target"]} == {T, repeater})
        self.assertFalse(edge["physical_link_confirmed"])

    def test_repeater_below_another_switch_level_with_parallel_repeater(self):
        repeater, port = self.setup_repeater_cascade()
        other_repeater = mac(10)
        self.hosts[other_repeater] = {"name": "Other repeater", "device_type": "repeater",
                                     "interface_type": "Ethernet", "active": True}
        self.mesh["links"].append(mesh_link(R, other_repeater, port="LAN:2"))
        self.assert_parent(repeater, T, port)
        view = center.build_network_center(self.hosts, self.snapshot(), {}, self.mesh)
        self.assertEqual(len(view["layout_rows"]), 4)
        self.assertEqual(set(view["layout_rows"][1]), {S, other_repeater})
        self.assertEqual(view["layout_rows"][2:], [[T], [repeater]])

    def test_repeater_extra_peer_on_conflicting_port_blocks_refinement(self):
        repeater, _ = self.setup_repeater_cascade()
        self.mesh["links"][-1]["source_interface"] = B_END
        self.assert_parent(repeater, R, "LAN:1")

    def test_repeater_duplicate_active_link_remains_ambiguous(self):
        repeater, _ = self.setup_repeater_cascade()
        snapshot = self.snapshot()
        snapshot["mesh_links"].append(dict(snapshot["mesh_links"][-1]))
        self.assertEqual(connections.connection_details(
            repeater, self.hosts[repeater], snapshot)["connected_to_mac"], R)

    def test_switch_missing_master_mac_can_use_confirmed_rooted_neighbor(self):
        repeater, port = self.setup_repeater_cascade()
        self.fdb[T] = [row for row in self.fdb[T] if row["target_mac"] != R]
        self.assert_parent(T, S, A_DOWN)
        self.assert_parent(repeater, T, port)

    def test_switch_conflicting_mapped_mesh_port_is_not_discarded(self):
        repeater, _ = self.setup_repeater_cascade()
        self.mesh["links"][-1]["source_interface"] = B_UP
        self.assert_parent(T, repeater, None)

    def test_switch_genuine_upstream_repeater_is_not_discarded(self):
        repeater, _ = self.setup_repeater_cascade()
        self.fdb[T] = [dict(row, interface_name=B_UP) if row["target_mac"] == repeater else row
                       for row in self.fdb[T]]
        self.assert_parent(T, repeater, None)

    def test_switch_also_has_confirmed_downstream_neighbor(self):
        repeater, port = self.setup_repeater_cascade()
        self.lldp[T] = [lldp(repeater, port, 3)]
        self.assert_parent(T, S, A_DOWN)
        self.assertEqual(self.assert_parent(repeater, T, port)["connection_evidence"],
                         "lldp_last_observed")

    def test_repeater_unrelated_extra_mesh_peer_blocks_refinement(self):
        repeater, _ = self.setup_repeater_cascade()
        self.mesh["links"].append(mesh_link(OTHER, repeater))
        self.assert_parent(repeater, R, "LAN:1")

    def test_repeater_ambiguous_endpoint_blocks_refinement(self):
        repeater, _ = self.setup_repeater_cascade()
        self.fdb[T].append(fdb(repeater, B_END, bridge_port="2"))
        self.assert_parent(repeater, R, "LAN:1")

    def test_repeater_with_actual_wlan_uplink_blocks_refinement(self):
        repeater, _ = self.setup_repeater_cascade()
        self.mesh["links"].append(dict(mesh_link(R, repeater, port="AP:1", local="UPLINK:1"),
                                       link_type="WLAN"))
        self.assert_parent(repeater, R, "LAN:1")

    def test_switch_does_not_discard_peer_without_unique_root_direction(self):
        repeater, _ = self.setup_repeater_cascade()
        self.fdb[T].append(fdb(R, B_END, bridge_port="2"))
        self.assert_parent(T, repeater, None)

    def test_repeater_cascade_reversed_mesh_orientation(self):
        repeater, port = self.setup_repeater_cascade()
        self.mesh["links"] = [
            dict(row, source_mac=row["target_mac"], target_mac=row["source_mac"],
                 source_interface=row["target_interface"], target_interface=row["source_interface"])
            for row in reversed(self.mesh["links"])
        ]
        self.assert_parent(repeater, T, port)
        self.assert_parent(T, S, A_DOWN)

    def test_issue_161_without_downstream_lldp(self):
        result = self.assert_parent(C, T, B_END)
        self.assertEqual(result["connection_evidence"], "fdb_reachable_via_port")
        self.assertEqual(result["connections"], [])
        self.assert_parent(T, S, A_DOWN)
        self.assert_parent(OTHER, S, "Tw1/0/7")
        self.assertIsNone(self.resolve(W)["connected_to_mac"])
        snapshot = self.snapshot()
        published = connections.PublishedConnectionViews()
        published.publish(self.hosts, snapshot)
        view = center.build_network_center(self.hosts, snapshot, {}, self.mesh)
        nodes = {node["id"]: node for node in view["nodes"]}
        groups = {g["component_id"]: g["device_ids"] for g in view["groups"]}
        self.assertEqual(published.view(C)[1], result)
        self.assertEqual(groups[T], [C])
        self.assertEqual(groups[S], [OTHER])
        self.assertEqual(nodes[C]["peer"]["port"], B_END)
        self.assertFalse(nodes[C]["peer"]["physical_link_confirmed"])
        edge = next(e for e in view["component_edges"] if {e["source"], e["target"]} == {S, T})
        self.assertFalse(edge["physical_link_confirmed"])

    def test_upstream_switch_reports_downstream_lldp(self):
        self.lldp[S].append(lldp(T, A_DOWN, 15, B_UP))
        self.assert_parent(C, T, B_END)
        self.assert_parent(T, S, A_DOWN)

    def test_lldp_can_substitute_missing_learned_downstream_chassis(self):
        self.lldp[S].append(lldp(T, A_DOWN, 15, B_UP))
        self.fdb[S] = [row for row in self.fdb[S] if row["target_mac"] != T]
        self.assert_parent(C, T, B_END)

    def test_existing_avm_uplink_path(self):
        self.lldp = {}
        self.mesh["links"].append(mesh_link(R, S, local=A_UP))
        self.assert_parent(C, T, B_END)

    def test_unrelated_switch_on_upstream_port_does_not_win(self):
        self.fdb[T] = [dict(row, interface_name=B_UP) if row["target_mac"] == C else row
                       for row in self.fdb[T]]
        self.assert_parent(C, S, A_DOWN)

    def test_missing_upstream_switch_mac_with_known_router_uplink(self):
        self.fdb[T] = [row for row in self.fdb[T] if row["target_mac"] != S]
        self.assert_parent(C, T, B_END)

    def test_without_any_upstream_mac_observation_does_not_win(self):
        self.fdb[T] = [row for row in self.fdb[T] if row["target_mac"] not in (S, R)]
        self.assert_parent(C, S, A_DOWN)

    def test_conflicting_switch_lldp_port_does_not_win(self):
        self.lldp[S].append(lldp(T, "Tw1/0/7", 7, B_UP))
        self.assert_parent(C, S, A_DOWN)

    def test_ambiguous_endpoint_or_uplink_does_not_win(self):
        for target in (C, S, R):
            with self.subTest(target=target):
                row = fdb(target, "gigabitEthernet 1/0/2 : copper", bridge_port="2")
                self.fdb[T].append(row)
                self.assert_parent(C, S, A_DOWN)
                self.fdb[T].pop()

    def test_missing_interface_in_second_observation_does_not_win(self):
        self.fdb[T].append(fdb(C, "", bridge_port="2"))
        self.assert_parent(C, S, A_DOWN)

    def test_disjoint_client_vlans_do_not_join(self):
        self.fdb[T] = [dict(row, vlan_id="2") if row["target_mac"] == C else row
                       for row in self.fdb[T]]
        self.assert_parent(C, S, A_DOWN)

    def test_same_interface_across_multiple_vlans_is_safe(self):
        self.fdb[T].append(fdb(C, B_END, vlan="2"))
        self.assert_parent(C, T, B_END)

    def test_without_avm_or_lldp_router_anchor_no_guess(self):
        self.lldp = {}
        self.assert_parent(C, R, "LAN:1")

    def test_missing_host_interface_still_refines_unambiguous_lan(self):
        self.hosts[C].pop("interface_type")
        self.assertEqual(self.assert_parent(C, T, B_END)["connection_type"], "lan")

    def test_two_independent_downstream_candidates_do_not_win(self):
        self.hosts[X] = {"name": "Other switch", "device_type": "switch"}
        self.fdb[S].append(fdb(X, A_DOWN))
        self.fdb[X] = [fdb(S, "8"), fdb(R, "8"), fdb(C, "1")]
        self.assert_parent(C, S, A_DOWN)

    def test_three_known_switches_in_a_chain(self):
        self.hosts[X] = {"name": "Third switch", "device_type": "switch"}
        self.fdb[S].append(fdb(X, A_DOWN))
        self.fdb[T].append(fdb(X, B_END))
        self.fdb[X] = [fdb(R, "8"), fdb(S, "8"), fdb(T, "8"), fdb(C, "2")]
        self.assert_parent(C, X, "2")
        # No dependence on source or observation ordering.
        self.fdb = {key: list(reversed(rows)) for key, rows in reversed(list(self.fdb.items()))}
        self.assert_parent(C, X, "2")

    def test_known_downstream_non_switch_neighbor_blocks_descent(self):
        self.lldp[S].append(lldp(OTHER, A_DOWN, 15))
        self.assert_parent(C, R, "LAN:1")

    def test_conflicting_client_lldp_blocks_fdb_selection(self):
        self.lldp[OTHER] = [lldp(C, "3", 3)]
        self.assert_parent(C, R, "LAN:1")

    def test_confirmed_downstream_client_lldp_remains_confirmed(self):
        self.lldp[T] = [lldp(C, B_END, 1)]
        self.assertEqual(self.assert_parent(C, T, B_END)["connection_evidence"],
                         "lldp_last_observed")

    def test_avm_already_assigns_client_to_first_switch(self):
        self.mesh["links"] = [mesh_link(S, C, port=A_DOWN)
                              if row["target_mac"] == C else row
                              for row in self.mesh["links"]]
        self.assert_parent(C, T, B_END)

    def test_avm_parent_port_conflict_does_not_override(self):
        self.mesh["links"] = [mesh_link(S, C, port="Tw1/0/7")
                              if row["target_mac"] == C else row
                              for row in self.mesh["links"]]
        self.assert_parent(C, S, "Tw1/0/7")

    def test_two_avm_root_candidates_converge(self):
        self.lldp = {}
        self.mesh["links"] = [mesh_link(R, T, local=B_UP)
                              if row["target_mac"] == T else row
                              for row in self.mesh["links"]]
        self.mesh["links"].append(mesh_link(R, S, local=A_UP))
        self.assert_parent(C, T, B_END)

    def test_contradictory_cycle_does_not_refine(self):
        y = mac(8)
        self.hosts[X] = {"name": "Third switch", "device_type": "switch"}
        self.hosts[y] = {"name": "Fourth switch", "device_type": "switch"}
        self.fdb[T].extend([fdb(X, B_END), fdb(y, B_UP)])
        self.fdb[X] = [fdb(R, "8"), fdb(T, "8"), fdb(C, "1"), fdb(y, "1")]
        self.fdb[y] = [fdb(R, "8"), fdb(X, "8"), fdb(C, "1"), fdb(T, "1")]
        self.assert_parent(C, S, A_DOWN)
