"""Published device connections are resolved once per publication."""
import ast
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
PKG = "_published_connection_test"
pkg = types.ModuleType(PKG)
pkg.__path__ = [str(ROOT)]
sys.modules[PKG] = pkg
spec = importlib.util.spec_from_file_location(PKG + ".connection_details", ROOT / "connection_details.py")
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
A, B = "00:11:22:33:44:55", "00:11:22:33:44:66"


class PublishedConnectionTests(unittest.TestCase):
    def test_numeric_lldp_port_candidates_with_reported_medium(self):
        ports = {"gigabitEthernet 1/0/4 : copper", "Tw1/0/5",
                 "gigabitEthernet 1/0/4 : fiber", "Vlan1/0/4 : copper"}
        candidates, named = module.ConnectionIndex._port_candidates(
            {"source_port_number": "4"}, ports)
        self.assertEqual(candidates, {"gigabitEthernet 1/0/4 : copper"})
        self.assertFalse(named)
        candidates, named = module.ConnectionIndex._port_candidates(
            {"source_port_number": "5"}, ports)
        self.assertEqual(candidates, {"Tw1/0/5"})
        ports.add("gigabitEthernet 2/0/4 : copper")
        candidates, _ = module.ConnectionIndex._port_candidates(
            {"source_port_number": "4"}, ports)
        self.assertEqual(len(candidates), 2)

    def setUp(self):
        self.hosts = {A: {"interface_type": "Ethernet"}, B: {"interface_type": "802.11"}}
        self.snapshot = {
            "nodes": [{"mac": A, "name": "A"}, {"mac": B, "name": "B"}],
            "mesh_links": [{"source_mac": A, "target_mac": B,
                            "link_type": "WLAN", "link_state": "CONNECTED"}],
            "reachable_via_port": [], "direct_links": [],
        }
        self.cache = module.PublishedConnectionViews()

    def test_one_resolution_per_mac_and_no_resolution_on_sensor_reads(self):
        resolver = module.connection_details
        with patch.object(module, "connection_details", wraps=resolver) as mocked:
            self.cache.publish(self.hosts, self.snapshot)
            self.assertEqual(mocked.call_count, 2)
            for _ in range(100):
                snapshot, view = self.cache.view(A)
                self.assertIs(snapshot, self.snapshot)
                self.assertEqual(view, resolver(A, self.hosts[A], self.snapshot))
                self.assertEqual(self.cache.view(B)[1], resolver(B, self.hosts[B], self.snapshot))
            self.assertEqual(mocked.call_count, 2)

    def test_in_place_host_change_and_new_evidence_publish_together(self):
        self.cache.publish(self.hosts, self.snapshot)
        old = self.cache.view(A)[1]
        self.hosts[A]["interface_type"] = "802.11"
        self.assertEqual(self.cache.view(A)[1]["connection_type"], "lan")
        new = {**self.snapshot, "mesh_links": []}
        self.cache.publish(self.hosts, new)
        self.assertIs(self.cache.view(A)[0], new)
        self.assertEqual(self.cache.view(A)[1]["connection_type"], "wlan")
        self.assertEqual(old["connection_type"], "lan")

    def test_retired_device_not_retained_and_failed_publication_is_atomic(self):
        self.cache.publish(self.hosts, self.snapshot)
        with patch.object(module, "connection_details", side_effect=ValueError("test")):
            with self.assertRaises(ValueError):
                self.cache.publish({B: self.hosts[B]}, {})
        self.assertEqual(self.cache.view(A)[1]["connection_type"], "lan")
        self.cache.publish({B: self.hosts[B]}, self.snapshot)
        self.assertEqual(self.cache.view(A)[1], {})

    def test_batch_index_visits_each_source_list_once(self):
        class CountedList(list):
            def __init__(self, values):
                super().__init__(values)
                self.iterations = 0

            def __iter__(self):
                self.iterations += 1
                return super().__iter__()

        snapshot = {key: CountedList(value) for key, value in self.snapshot.items()}
        hosts = {f"00:11:22:33:44:{i:02X}": {"interface_type": "Ethernet"}
                 for i in range(100)}
        self.cache.publish(hosts, snapshot)
        self.assertEqual([rows.iterations for rows in snapshot.values()], [1] * 4)
        for mac in hosts:
            self.cache.view(mac)
        self.assertEqual([rows.iterations for rows in snapshot.values()], [1] * 4)

    def test_index_preserves_order_duplicates_and_refinement(self):
        router, switch, client = A, B, "00:11:22:33:44:77"
        uplink = {"source_mac": router, "target_mac": switch,
                  "source_interface": "LAN 1", "target_interface": "1",
                  "link_type": "LAN", "link_state": "CONNECTED"}
        client_link = {"source_mac": client, "target_mac": router,
                       "source_interface": None, "target_interface": "LAN 1",
                       "link_type": "LAN", "link_state": "CONNECTED"}
        fdb = {"source_mac": switch, "target_mac": client,
               "interface_name": "2", "connection": "reachable_via_port"}
        snapshot = {
            "nodes": [{"mac": router, "mesh_role": "master", "name": "Router"},
                      {"mac": switch, "name": "Old"},
                      {"mac": switch.lower().replace(":", "-"), "name": "Switch"}],
            "mesh_links": [uplink, client_link],
            "reachable_via_port": [fdb, dict(fdb)],
            "direct_links": [],
        }
        host = {"interface_type": "Ethernet"}
        index = module.ConnectionIndex(snapshot)
        result = module.connection_details(client, host, snapshot, index=index)
        self.assertEqual(result["connected_to_mac"], switch)
        self.assertEqual(result["connected_to"], "Switch")
        self.assertEqual(result["selected_connection"]["peer_port"], "2")
        self.assertEqual(result["connection_evidence"], "fdb_reachable_via_port")
        self.assertEqual(len(result["reachable_via_switch_ports"]), 2)
        self.assertEqual(result["mesh_reported_connections"][0]["connected_to_mac"], router)
        wlan = module.connection_details(client, {"interface_type": "802.11"},
                                         snapshot, index=index)
        self.assertIsNone(wlan["connected_to_mac"])
        self.assertEqual(wlan["connections"], [])
        self.assertEqual(wlan["reachable_via_switch_ports"], result["reachable_via_switch_ports"])
        # Duplicate uplink observations remain ambiguous; they are not deduplicated.
        snapshot["mesh_links"].append(dict(uplink))
        self.assertEqual(module.connection_details(client, host, snapshot)["connected_to_mac"], router)
        # Reversed orientation of the same single uplink must produce the same result.
        snapshot["mesh_links"] = [client_link, dict(
            uplink, source_mac=switch, target_mac=router,
            source_interface="1", target_interface="LAN 1")]
        self.assertEqual(module.connection_details(client, host, snapshot), result)

    def test_missing_interface_with_unchanged_mesh_and_fdb_retains_lan_refinement(self):
        # Anonymized replay of the two HA observations, with the shared
        # router-port/uplink evidence required by the existing resolver.
        router, switch, client, other = A, B, "00:11:22:33:44:77", "00:11:22:33:44:88"
        snapshot = {
            "nodes": [{"mac": router, "mesh_role": "master"},
                      {"mac": switch}, {"mac": client}, {"mac": other}],
            "mesh_links": [
                {"source_mac": router, "target_mac": switch,
                 "source_interface": "LAN:1", "target_interface": "1",
                 "link_type": "LAN", "link_state": "CONNECTED"},
                {"source_mac": client, "target_mac": router,
                 "target_interface": "LAN:1",
                 "link_type": "LAN", "link_state": "CONNECTED"},
            ],
            "reachable_via_port": [
                {"source_mac": switch, "target_mac": client,
                 "interface_name": "2", "connection": "reachable_via_port"},
                {"source_mac": other, "target_mac": client,
                 "interface_name": "3", "connection": "reachable_via_port"},
            ],
            "direct_links": [],
        }
        online = {"device_type": "switch", "status_active": True,
                  "status_source": "icmp"}
        known = module.connection_details(client, dict(online, active=True,
                                                       interface_type="Ethernet"), snapshot)
        self.assertEqual(known["connection_type"], "lan")
        self.assertEqual(known["connected_to_mac"], switch)
        self.assertEqual(known["connection_evidence"], "fdb_reachable_via_port")
        self.assertEqual(known["connection_count"], 0)
        missing = module.connection_details(client, dict(online, active=False,
                                                         interface_type=None), snapshot)
        self.assertEqual(missing, known)

        # Explicit WLAN and other reported media are never overridden.
        for interface in ("802.11", "unknown", "other"):
            with self.subTest(interface=interface):
                view = module.connection_details(client, dict(online, interface_type=interface), snapshot)
                self.assertNotEqual(view["connection_type"], "lan")
                self.assertNotEqual(view["connected_to_mac"], switch)

        # Missing, conflicting or ambiguous evidence cannot establish LAN.
        mesh = snapshot["mesh_links"]
        fdb = snapshot["reachable_via_port"]
        for label, change in (
            ("no_fdb", {"reachable_via_port": []}),
            ("no_mesh", {"mesh_links": []}),
            ("disconnected", {"mesh_links": [mesh[0], dict(mesh[1], link_state="DISCONNECTED")]}),
            ("mixed_medium", {"mesh_links": mesh + [dict(mesh[1], link_type="WLAN")]}),
            ("duplicate_uplink", {"mesh_links": mesh + [dict(mesh[0])]}),
            ("duplicate_client_link", {"mesh_links": mesh + [dict(mesh[1])]}),
            ("ambiguous_switch", {"mesh_links": mesh + [dict(mesh[0], target_mac=other)]}),
            ("uplink_port", {"reachable_via_port": [dict(fdb[0], interface_name="1"), fdb[1]]}),
        ):
            with self.subTest(label=label):
                view = module.connection_details(client, dict(online, interface_type=None),
                                                 dict(snapshot, **change))
                self.assertEqual(view["connection_type"], "unknown")
                self.assertNotEqual(view["connected_to_mac"], switch)

    def test_index_preserves_direct_link_last_observation_and_wlan_guard(self):
        first = {"source_mac": A, "target_mac": B, "source_port_id": 1,
                 "target_port_id": 2, "connection": "direct_confirmed",
                 "observed_at": "first"}
        last = dict(first, target_port_id=3, observed_at="last")
        snapshot = {"nodes": self.snapshot["nodes"], "direct_links": [
            first, {"source_mac": A, "target_mac": A, "connection": "direct_confirmed"},
            {"source_mac": "invalid", "target_mac": B, "connection": "direct_confirmed"},
            last]}
        index = module.ConnectionIndex(snapshot)
        result = module.connection_details(A, self.hosts[A], snapshot, index=index)
        self.assertEqual(result["connections"], [{
            "connected_to": "B", "connected_to_mac": B, "connected_to_port": "1",
            "peer_port": "3", "evidence": "lldp_last_observed", "observed_at": "last"}])
        self.assertEqual(result["connection_count"], 1)
        self.assertEqual(module.connection_details(B, self.hosts[B], snapshot, index=index)["connections"], [])
        self.assertEqual(module.connection_details("invalid", {}, snapshot, index=index)["connections"], [])

    def test_manual_publish_before_notification_and_sensor_reads_use_view(self):
        tree = ast.parse((ROOT / "coordinator.py").read_text())
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "FritzBoxDataUpdateCoordinator")
        manual = next(n for n in cls.body if isinstance(n, ast.AsyncFunctionDef)
                      and any(isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                              and c.func.attr == "async_update_listeners" for c in ast.walk(n)))
        calls = sorted((n.lineno, n.func.attr) for n in ast.walk(manual)
                       if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                       and n.func.attr in {"_publish_connection_views", "async_update_listeners"})
        self.assertEqual([name for _, name in calls], ["_publish_connection_views", "async_update_listeners"])
        for path, class_name, method in (
            ("device_connection_sensors.py", "FritzBoxDeviceConnectionSensor", "_reading"),
            ("sensor.py", "FritzBoxHostStatusSensor", "extra_state_attributes"),
        ):
            tree = ast.parse((ROOT / path).read_text())
            cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == class_name)
            fn = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == method)
            attrs = {n.attr for n in ast.walk(fn) if isinstance(n, ast.Attribute)}
            self.assertIn("get_device_connection_view", attrs)
            self.assertNotIn("get_combined_topology_snapshot", attrs)
