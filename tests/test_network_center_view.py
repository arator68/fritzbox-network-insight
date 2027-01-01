"""Network Center projection uses the central resolver, not names or UI sensors."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import importlib
import sys
import types
import unittest
from unittest.mock import patch
from copy import deepcopy

BASE = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
PKG = "_network_center_test"
package = types.ModuleType(PKG)
package.__path__ = [str(BASE)]
sys.modules[PKG] = package
model = importlib.import_module(PKG + ".network_center_view")
DeviceDetails = importlib.import_module(PKG + ".device_details").DeviceDetails
PublishedWlanViews = importlib.import_module(PKG + ".wlan_views").PublishedWlanViews

R = "00:00:00:00:00:01"
S = "00:00:00:00:00:02"
A = "00:00:00:00:00:03"
W = "00:00:00:00:00:04"
E = "00:00:00:00:00:05"
O = "00:00:00:00:00:06"
U = "00:00:00:00:00:07"
ALIAS = "00:00:00:00:00:08"


class NetworkCenterTests(unittest.TestCase):
    def setUp(self):
        self.hosts = {
            R: {"name": "Router", "device_type": "router", "active": True},
            S: {"name": "Switch", "device_type": "switch", "active": True, "interface_type": "Ethernet"},
            A: {"name": "AP", "device_type": "access_point", "active": True, "interface_type": "Ethernet"},
            W: {"name": "WLAN", "active": True, "interface_type": "802.11", "device_model": "Shelly"},
            E: {"name": "LAN", "active": True, "interface_type": "Ethernet"},
            O: {"name": "Offline", "active": True, "status_active": False, "interface_type": "Ethernet"},
            U: {"name": "Switch", "active": None, "interface_type": "Ethernet"},
        }
        self.snapshot = {
            "nodes": [dict(host, mac=mac, mesh_role="master" if mac == R else None)
                      for mac, host in self.hosts.items()],
            "mesh_links": [
                {"source_mac": R, "target_mac": S, "source_interface": "LAN 1", "target_interface": "1",
                 "link_type": "LAN", "link_state": "CONNECTED"},
                {"source_mac": R, "target_mac": E, "source_interface": "LAN 1", "target_interface": None,
                 "link_type": "LAN", "link_state": "CONNECTED"},
                {"source_mac": R, "target_mac": O, "source_interface": "LAN 1",
                 "link_type": "LAN", "link_state": "CONNECTED"},
            ],
            "reachable_via_port": [
                {"source_mac": S, "target_mac": E, "interface_name": "2", "connection": "reachable_via_port"},
                {"source_mac": S, "target_mac": U, "interface_name": "3", "connection": "reachable_via_port"},
                {"source_mac": S, "target_mac": W, "interface_name": "4", "connection": "reachable_via_port"},
            ],
        }
        self.details = {W: DeviceDetails(W)}
        self.details[W].add("mesh_reported_link", {"peer_mac": ALIAS, "link_type": "WLAN",
                            "link_state": "CONNECTED"}, source="avm_mesh")
        self.details[W].add("repeater_tr064_wifi_signal_strength", 93, source="tr064_repeater")
        self.mesh = {"aliases": {ALIAS: A}, "nodes": [{"mac": A, "name": "AP"}]}

    def view(self):
        return model.build_network_center(self.hosts, self.snapshot, self.details, self.mesh,
                                          entity_ids={W: "sensor.renamed_status"},
                                          router_names={R: "FRITZ!Box 7590 AX"})

    def test_selected_connections_and_status(self):
        view = self.view()
        nodes = {n["id"]: n for n in view["nodes"]}
        groups = {g["component_id"]: g["device_ids"] for g in view["groups"]}
        self.assertEqual(groups[S], [E])
        self.assertEqual(groups[A], [W])
        self.assertEqual(view["offline_ids"], [O])
        self.assertEqual(view["unassigned_ids"], [U])
        self.assertIsNone(nodes[U]["online"])
        self.assertEqual(nodes[W]["peer"]["mac"], A)
        self.assertEqual(nodes[W]["peer"]["evidence"], "avm_mesh")
        self.assertFalse(nodes[E]["peer"]["physical_link_confirmed"])
        self.assertEqual(nodes[E]["peer"]["evidence"], "fdb_reachable_via_port")
        self.assertEqual(nodes[R]["name"], "FRITZ!Box 7590 AX")
        self.assertEqual(nodes[W]["status_entity_id"], "sensor.renamed_status")
        self.assertEqual(nodes[W]["device_model"], "Shelly")
        self.assertEqual(view["stats"]["online"], 5)
        self.assertEqual(view["stats"]["offline"], 1)
        self.assertEqual(view["stats"]["access_point"], 1)
        self.assertEqual(nodes[W]["signal"]["bars"], 4)
        self.assertFalse(nodes[W]["signal"]["derived_grade"])
        self.assertIsNone(nodes[E]["signal"])

    def test_full_map_contains_every_device_with_only_resolver_edges(self):
        view = self.view()
        full = view["full_view"]
        expected = [n["id"] for n in view["nodes"]]
        self.assertCountEqual(full["node_ids"], expected)
        self.assertCountEqual([mac for row in full["layout_rows"] for mac in row], expected)
        self.assertEqual(full["offline_ids"], [O])
        expected_edges = [*view["component_edges"]]
        for detail in view["detail_views"].values():
            expected_edges.extend(detail["edges"])
        self.assertEqual(full["edges"], expected_edges)
        self.assertFalse(any(O in (edge["source"], edge["target"]) or
                             U in (edge["source"], edge["target"]) for edge in full["edges"]))
        self.assertTrue(any(edge["source"] == S and edge["target"] == E and
                            edge["evidence"] == "fdb_reachable_via_port"
                            for edge in full["edges"]))
        self.assertEqual(self.view()["full_view"], full)

    def test_full_map_large_group_and_unassigned_rows(self):
        components = [R]
        online = [f"01:00:00:00:00:{i:02x}" for i in range(35)]
        offline = [f"02:00:00:00:00:{i:02x}" for i in range(17)]
        nodes = {R: {"online": True}}
        nodes.update({mac: {"online": True} for mac in online})
        nodes.update({mac: {"online": False} for mac in offline})
        edges = [{"source": R, "target": mac, "medium": "wlan"} for mac in online]
        full = model._full_map_view(nodes, components, [],
                                    {R: {"node_ids": [R, *online], "edges": edges}},
                                    [R], [], offline)
        self.assertCountEqual([mac for row in full["layout_rows"] for mac in row], nodes)
        self.assertLessEqual(max(map(len, full["layout_rows"])), 12)
        self.assertEqual(full["edges"], edges)
        self.assertEqual(full["offline_ids"], offline)

    def test_map_icon_is_independent_of_topology_and_status(self):
        before = self.view()
        self.hosts[W].update({
            "device_model": "Shelly Plus Plug S",
            "registry_identity_sources": {
                "device_model": {"source": "ha_registry", "integrations": ["shelly"]},
            },
        })
        after = self.view()
        nodes = {n["id"]: n for n in after["nodes"]}
        self.assertEqual(nodes[W]["kind"], "device")
        self.assertIsNone(nodes[W]["device_type"])
        self.assertEqual(nodes[W]["map_icon"], "smart_plug")
        self.assertEqual(nodes[W]["map_icon_source"], "ha_registry")
        self.assertEqual(nodes[R]["map_icon"], "router")
        self.assertEqual(nodes[S]["map_icon"], "switch")
        self.assertEqual(nodes[A]["map_icon"], "access_point")
        self.assertEqual(nodes[E]["map_icon"], "unknown")
        self.assertEqual(nodes[U]["map_icon"], "unknown")
        for field in ("component_ids", "component_edges", "groups", "layout_rows",
                      "offline_ids", "unassigned_ids", "detail_views", "stats"):
            self.assertEqual(before[field], after[field], field)

    def test_camera_entity_evidence_changes_only_the_backend_map_symbol(self):
        registry = importlib.import_module(PKG + ".discovery.ha_registry")
        camera = types.SimpleNamespace(
            id="camera-device", config_entry_id="reolink-entry", identifiers=set(),
            connections={("mac", W)}, manufacturer="Reolink", model="Reolink Altas PT Ultra",
        )
        stream = types.SimpleNamespace(
            device_id=camera.id, config_entry_id=camera.config_entry_id,
            platform="reolink", domain="camera", disabled_by=None, entity_category=None,
        )
        observations = registry.registry_observations(
            [camera], {camera.config_entry_id: "reolink"}, lambda device_id: [stream],
        )
        values, sources = registry.resolve_registry_identity(
            observations[registry.normalize_mac(W)], {},
        )
        evidence = values.pop("registry_entity_roles")
        self.hosts[W].update(values, registry_identity_sources=sources)
        before = self.view()
        self.hosts[W]["registry_entity_roles"] = evidence
        after = self.view()
        before_node = next(n for n in before["nodes"] if n["id"] == W)
        after_node = next(n for n in after["nodes"] if n["id"] == W)
        self.assertEqual(before_node["map_icon"], "unknown")
        self.assertEqual(after_node["map_icon"], "camera")
        self.assertEqual(after_node["map_icon_source"], "ha_registry_entities")
        self.assertIsNone(after_node["device_type"])
        for field in ("component_ids", "component_edges", "groups", "layout_rows",
                      "offline_ids", "unassigned_ids", "detail_views", "stats"):
            self.assertEqual(before[field], after[field], field)

    def test_raspberry_pi_vendor_symbol_does_not_change_device_or_topology(self):
        before = self.view()
        for mac in (E, O):
            self.hosts[mac].update({
                "mac_vendor": "Raspberry Pi (Trading) Ltd",
                "mac_vendor_source": "ieee_prefix",
                "mac_vendor_status": "matched",
            })
        after = self.view()
        nodes_before = {n["id"]: n for n in before["nodes"]}
        nodes_after = {n["id"]: n for n in after["nodes"]}
        for mac in (E, O):
            node = nodes_after[mac]
            self.assertEqual(node["map_icon"], "raspberry_pi")
            self.assertEqual(node["map_icon_source"], "ieee_prefix")
            self.assertIsNone(node["device_type"])
            for field in ("kind", "device_type", "online", "peer", "connection_type", "connection_metrics"):
                self.assertEqual(node[field], nodes_before[mac][field])
        for field in ("component_ids", "component_edges", "groups", "layout_rows",
                      "offline_ids", "unassigned_ids", "detail_views", "stats"):
            self.assertEqual(before[field], after[field], field)

    def test_offline_display_name_is_backend_history_not_current_dns(self):
        self.hosts[O].update({
            "name": "notebook-example-test", "dns_name": None,
            "last_verified_dns_name": "notebook.example.test",
            "display_name": "notebook.example.test",
            "display_name_source": "dns_last_verified",
        })
        self.hosts[R]["display_name"] = "router.example.test"
        nodes = {n["id"]: n for n in self.view()["nodes"]}
        self.assertEqual(nodes[O]["name"], "notebook.example.test")
        self.assertFalse(nodes[O]["online"])
        self.assertNotIn("dns_name", nodes[O])
        self.assertEqual(nodes[O]["last_verified_dns_name"], "notebook.example.test")
        self.assertEqual(nodes[O]["display_name_source"], "dns_last_verified")
        self.assertEqual(nodes[R]["name"], "FRITZ!Box 7590 AX")

    def test_component_edges_only_from_selected_connections(self):
        view = self.view()
        self.assertEqual(len(view["component_edges"]), 1)
        edge = view["component_edges"][0]
        self.assertEqual((edge["source"], edge["target"]), (R, S))
        self.assertFalse(edge["physical_link_confirmed"])
        self.assertEqual(edge["evidence"], "avm_mesh")
        self.assertEqual(set(sum(view["layout_rows"], [])), {R, S, A})

    def test_no_wlan_name_fallback_or_fdb_promotion(self):
        self.mesh["aliases"] = {}
        self.mesh["nodes"] = [{"mac": ALIAS, "name": "AP"}]
        view = self.view()
        self.assertIn(W, view["unassigned_ids"])
        self.assertNotIn(W, [mac for g in view["groups"] for mac in g["device_ids"]])

    def test_matched_repeater_signal_overrides_master_zero_in_both_projections(self):
        health = importlib.import_module(PKG + ".network_health_view")
        now = datetime.now(timezone.utc)
        stamp = (now - timedelta(seconds=120)).isoformat()
        old_mesh_stamp = (now - timedelta(seconds=710)).isoformat()
        self.hosts[A]["ip_address"] = "192.0.2.30"
        details = self.details[W] = DeviceDetails(W)
        details.add("mesh_reported_link", {"peer_mac": ALIAS, "link_type": "WLAN",
                    "link_state": "CONNECTED"}, source="avm_mesh")
        for field, value, source, observed_at in (
            ("wifi_signal_strength", 0, "tr064_wlan_configuration_1", stamp),
            ("wifi_speed_mbps", 0, "tr064_wlan_configuration_1", stamp),
            ("mesh_rx_rcpi_raw", -48, "avm_mesh_radio", old_mesh_stamp),
            ("repeater_tr064_wifi_signal_strength", 93, "tr064_repeater:192.0.2.30", stamp),
            ("repeater_tr064_wifi_speed_mbps", 6, "tr064_repeater:192.0.2.30", stamp),
            ("repeater_tr064_wifi_signal_strength", 12, "tr064_repeater:192.0.2.99", stamp),
        ):
            details.add(field, value, source=source, observed_at=observed_at)
        wlan_views = importlib.import_module(PKG + ".wlan_views").PublishedWlanViews()
        wlan_views.publish(self.hosts, self.details, self.mesh)
        wlan = wlan_views.view(W)
        signal = model.select_wlan_signal(wlan["rows"], wlan["metadata"], self.hosts,
                                          self.mesh, now=now)
        node = next(n for n in self.view()["nodes"] if n["id"] == W)
        self.assertEqual(node["signal"], signal)
        self.assertEqual(signal["observation"]["value"], 93)
        self.assertEqual(signal["observation"]["source"], "tr064_repeater:192.0.2.30")
        self.assertEqual(signal["bars"], 4)
        self.assertEqual(signal["quality"], "good")
        result = health.build_health_view(self.hosts, {}, {W: signal},
                                          router=R, scan_ok=True, enabled_snmp=set())
        self.assertEqual(result["wlan"]["poor"], 0)
        self.assertEqual(result["wlan"]["measured"], 1)
        self.assertEqual(wlan["metrics"]["signal_strength"]["value"], -48)
        self.assertIn(0, [r["value"] for r in wlan["rows"]
                          if r["field"] == "wifi_signal_strength"])
        self.assertIsNone(model.select_wlan_signal(wlan["rows"], wlan["metadata"],
                          self.hosts, self.mesh, now=now+timedelta(seconds=661)))
        ambiguous = dict(self.hosts, **{S: dict(self.hosts[S], ip_address="192.0.2.30")})
        self.assertIsNone(model.select_wlan_signal(wlan["rows"], wlan["metadata"],
                          ambiguous, self.mesh, now=now))
        missing = [row for row in wlan["rows"]
                   if row.get("source") != "tr064_repeater:192.0.2.30"]
        self.assertIsNone(model.select_wlan_signal(missing, wlan["metadata"],
                          self.hosts, self.mesh, now=now))
        zero = [{**row, "value": 0} if row.get("source") == "tr064_repeater:192.0.2.30"
                else row for row in wlan["rows"]]
        self.assertIsNone(model.select_wlan_signal(zero, wlan["metadata"], self.hosts,
                          self.mesh, now=now))
        weak = [{**row, "value": 30} if row.get("source") == "tr064_repeater:192.0.2.30"
                and row["field"] == "repeater_tr064_wifi_signal_strength" else row
                for row in wlan["rows"]]
        self.assertEqual(model.select_wlan_signal(weak, wlan["metadata"], self.hosts,
                         self.mesh, now=now)["quality"], "poor")

    def _mesh_zero_fixture(self):
        now = datetime.now(timezone.utc)
        self.hosts[A]["ip_address"] = "192.0.2.30"
        details = self.details[W] = DeviceDetails(W)
        details.add("mesh_reported_link", {"peer_mac": A, "link_type": "WLAN",
                    "link_state": "CONNECTED"}, source="avm_mesh")
        tr_stamp = (now - timedelta(seconds=120)).isoformat()
        mesh_stamp = (now - timedelta(seconds=130)).isoformat()
        for field, value in (("wifi_signal_strength", 0), ("wifi_speed_mbps", 0)):
            details.add(field, value, source="tr064_wlan_configuration_1", observed_at=tr_stamp)
        for field, value in (
            ("wifi_mesh_signal_rx_raw", -46), ("mesh_rx_rcpi_raw", -46),
            ("mesh_tx_rcpi_raw", 255), ("wifi_rate_rx_mbps", 0), ("wifi_rate_tx_mbps", 72),
            ("peer_node_uid", "ap-node"),
            ("mesh_connected_ap_interface_mac", ALIAS),
            ("mesh_connected_ap_interface_ref_matches_link", True),
            ("mesh_connected_ap_interface_type", "WLAN"),
        ):
            details.add(field, value, source="avm_mesh_radio", observed_at=mesh_stamp)
        views = PublishedWlanViews()
        views.publish(self.hosts, self.details, self.mesh)
        return now, views.view(W)

    def test_unconfirmed_master_zero_uses_verified_current_mesh_sample(self):
        health = importlib.import_module(PKG + ".network_health_view")
        now, wlan = self._mesh_zero_fixture()
        before = deepcopy(wlan)
        signal = model.select_wlan_signal(wlan["rows"], wlan["metadata"],
                                          self.hosts, self.mesh, now=now)
        node = next(n for n in self.view()["nodes"] if n["id"] == W)
        self.assertEqual(node["signal"], signal)
        self.assertEqual(signal["bars"], 4)
        self.assertEqual(signal["quality"], "good")
        self.assertTrue(signal["derived_grade"])
        self.assertEqual(signal["observation"]["source"], "avm_mesh_radio")
        self.assertEqual(signal["observation"]["value"], -46)
        self.assertEqual(node["peer"]["mac"], A)
        self.assertEqual(wlan["metrics"]["signal_strength"]["value"], -46)
        result = health.build_health_view(self.hosts, {}, {W: signal},
                                          router=R, scan_ok=True, enabled_snmp=set())
        self.assertEqual(result["wlan"]["measured"], 1)
        self.assertEqual(result["wlan"]["poor"], 0)
        self.assertEqual(wlan, before)

    def test_verified_mesh_fallback_preserves_confirmed_tr064_priority(self):
        now, wlan = self._mesh_zero_fixture()
        for source, field, speed in (
            ("tr064_wlan_configuration_1", "wifi_signal_strength", "wifi_speed_mbps"),
            ("tr064_repeater:192.0.2.30", "repeater_tr064_wifi_signal_strength",
             "repeater_tr064_wifi_speed_mbps"),
        ):
            for strength, rate, expected in ((30, 0, 30), (0, 6, 0), (0, 0, -46)):
                with self.subTest(source=source, strength=strength, rate=rate):
                    rows = [r for r in wlan["rows"] if r["source"] == "avm_mesh_radio"]
                    rows += [
                        {"field": name, "value": value, "source": source,
                         "observed_at": now.isoformat()}
                        for name, value in ((field, strength), (speed, rate))
                    ]
                    signal = model.select_wlan_signal(rows, wlan["metadata"],
                                                      self.hosts, self.mesh, now=now)
                    self.assertEqual(signal["observation"]["value"], expected)
                    self.assertEqual(signal["derived_grade"], expected == -46)
        stale = [*wlan["rows"], {
            "field": "repeater_tr064_wifi_signal_strength", "value": 0,
            "source": "tr064_repeater:192.0.2.30",
            "observed_at": (now - timedelta(seconds=661)).isoformat(),
        }]
        self.assertIsNone(model.select_wlan_signal(stale, wlan["metadata"],
                          self.hosts, self.mesh, now=now))

    def test_unconfirmed_zero_rejects_unverified_mesh_fallback(self):
        now, wlan = self._mesh_zero_fixture()
        rows = wlan["rows"]
        def replace(field, **updates):
            return [{**row, **updates} if row["field"] == field else row for row in rows]

        def without(field):
            return [row for row in rows if row["field"] != field]

        cases = {
            "other radio": replace("mesh_connected_ap_interface_mac", value=S),
            "missing radio": without("mesh_connected_ap_interface_mac"),
            "missing link reference": without("mesh_connected_ap_interface_ref_matches_link"),
            "mismatched link reference": replace("mesh_connected_ap_interface_ref_matches_link", value=False),
            "wrong medium": replace("mesh_connected_ap_interface_type", value="LAN"),
            "different read": replace("mesh_connected_ap_interface_mac", observed_at=now.isoformat()),
            "invalid timestamp": replace("mesh_connected_ap_interface_mac", observed_at="invalid"),
            "naive timestamp": replace("mesh_connected_ap_interface_mac",
                                       observed_at=now.replace(tzinfo=None).isoformat()),
            "wrong source": replace("mesh_connected_ap_interface_mac", source="other"),
            "conflicting RX": replace("mesh_rx_rcpi_raw", value=-80),
            "invalid RX": replace("mesh_rx_rcpi_raw", value=255),
            "missing RX": [row for row in rows if row["field"] not in
                           ("mesh_rx_rcpi_raw", "wifi_mesh_signal_rx_raw")],
            "ambiguous radio": [*rows, *[
                {**row, "value": S} for row in rows
                if row["field"] == "mesh_connected_ap_interface_mac"
            ]],
            "future sample": [{**row, "observed_at": (now + timedelta(seconds=1)).isoformat()}
                              if row["source"] == "avm_mesh_radio" else row for row in rows],
            "stale sample": [{**row, "observed_at": (now - timedelta(seconds=661)).isoformat()}
                              if row["source"] == "avm_mesh_radio" else row for row in rows],
        }
        for label, rejected in cases.items():
            with self.subTest(label=label):
                self.assertIsNone(model.select_wlan_signal(rejected, wlan["metadata"],
                                  self.hosts, self.mesh, now=now))
        self.assertIsNone(model.select_wlan_signal(rows, wlan["metadata"],
                          self.hosts, {"aliases": {}}, now=now))
        ambiguous = dict(self.hosts, **{S: dict(self.hosts[S], ip_address="192.0.2.30")})
        self.assertIsNone(model.select_wlan_signal(rows, wlan["metadata"],
                          ambiguous, self.mesh, now=now))

    def test_peer_source_index_preserves_unique_ip_and_exact_host_keys(self):
        hosts = {
            A: {"ip_address": "192.0.2.30"},
            R: {"ip_address": "192.0.2.1"},
            S: {"ip_address": "2001:0db8:0:0:0:0:0:1"},
            W: {"ip_address": "2001:db8::1"},
            E: {"ip_address": "invalid"},
            O: {"ip_address": None},
            U: {},
            ALIAS.lower(): {"ip_address": "192.0.2.31"},
        }
        self.assertEqual(model.build_wlan_peer_sources(hosts), {
            A: "tr064_repeater:192.0.2.30",
            R: "tr064_repeater:192.0.2.1",
            ALIAS.lower(): "tr064_repeater:192.0.2.31",
        })
        hosts.pop(W)
        self.assertEqual(model.build_wlan_peer_sources(hosts)[S], "tr064_repeater:2001:db8::1")

    def test_repeated_signal_selection_uses_one_ip_parse_per_host(self):
        now = datetime.now(timezone.utc)
        hosts = {A: {"ip_address": "192.0.2.30"},
                 R: {"ip_address": "192.0.2.1"}, W: {"ip_address": "192.0.2.50"}}
        metadata = {"peer": {"source": "avm_mesh", "peer_mac": ALIAS}}
        mesh = {"aliases": {ALIAS: A}}
        rows = [{"field": "wifi_signal_strength", "value": 20,
                 "source": "tr064_wlan_configuration_1", "observed_at": now.isoformat()},
                {"field": "repeater_tr064_wifi_signal_strength", "value": 90,
                 "source": "tr064_repeater:192.0.2.30", "observed_at": now.isoformat()}]
        expected = model.select_wlan_signal(rows, metadata, hosts, mesh, now=now)
        self.assertEqual(expected["quality"], "good")
        with patch.object(model, "ip_address", wraps=model.ip_address) as parse:
            index = model.build_wlan_peer_sources(hosts)
            for _ in range(100):
                self.assertEqual(model.select_wlan_signal(rows, metadata, hosts, mesh,
                                 now=now, peer_sources=index), expected)
            self.assertEqual(parse.call_count, len(hosts))
        # A rebuilt index must respect changed ownership immediately.
        hosts[W]["ip_address"] = hosts[A]["ip_address"]
        index = model.build_wlan_peer_sources(hosts)
        self.assertNotIn(A, index)
        self.assertEqual(model.select_wlan_signal(rows, metadata, hosts, mesh,
                         now=now, peer_sources=index)["quality"], "poor")

    def test_empty_peer_source_index_is_not_rebuilt_and_freshness_still_applies(self):
        now = datetime.now(timezone.utc)
        hosts = {A: {"ip_address": "192.0.2.30"}}
        metadata = {"peer": {"source": "avm_mesh", "peer_mac": A}}
        rows = [{"field": "repeater_tr064_wifi_signal_strength", "value": 90,
                 "source": "tr064_repeater:192.0.2.30", "observed_at": now.isoformat()}]
        index = model.build_wlan_peer_sources(hosts)
        with patch.object(model, "build_wlan_peer_sources", side_effect=AssertionError("unexpected rebuild")):
            self.assertIsNone(model.select_wlan_signal(rows, metadata, hosts, {},
                              now=now + timedelta(seconds=661), peer_sources=index))
            self.assertEqual(model.select_wlan_signal(rows, metadata, hosts, {},
                             now=now, peer_sources={})["quality"], "good")

    def test_reuse_published_wlan_rows_metadata_metrics_preserves_entire_view(self):
        for mac in self.hosts:
            self.details.setdefault(mac, DeviceDetails(mac))
        self.details[W].add("wifi_channel", 108, source="tr064", observed_at="sample")
        self.details[W].add("wifi_rate_rx_mbps", 0, source="mesh")
        self.details[W].add("mesh_rx_rcpi_raw", -58, source="mesh")
        views = PublishedWlanViews()
        views.publish(self.hosts, self.details, self.mesh)
        published = views.for_snapshot(self.hosts, self.details, self.mesh)
        expected = self.view()
        before = deepcopy(published)
        with patch.object(model, "wlan_details_attribute", side_effect=AssertionError("rows rebuilt")), \
             patch.object(model, "connection_metadata", side_effect=AssertionError("metadata rebuilt")), \
             patch.object(model, "metric_observation", side_effect=AssertionError("metric rebuilt")):
            actual = model.build_network_center(self.hosts, self.snapshot, self.details, self.mesh,
                         entity_ids={W: "sensor.renamed_status"},
                         router_names={R: "FRITZ!Box 7590 AX"}, wlan_views=published)
        self.assertEqual(actual, expected)
        self.assertEqual(published, before)

    def test_reuse_preserves_resolved_status_and_missing_views(self):
        self.details[W].add("wifi_channel", 108, source="tr064")
        views = PublishedWlanViews()
        for raw, resolved in ((False, True), (True, False), (1, True), (None, True)):
            with self.subTest(raw=raw, resolved=resolved):
                self.hosts[W].update(active=raw, status_active=resolved)
                views.publish(self.hosts, self.details, self.mesh)
                published = views.for_snapshot(self.hosts, self.details, self.mesh)
                expected = self.view()
                for supplied in (published, {}, None):
                    actual = model.build_network_center(self.hosts, self.snapshot, self.details, self.mesh,
                                 entity_ids={W: "sensor.renamed_status"},
                                 router_names={R: "FRITZ!Box 7590 AX"}, wlan_views=supplied)
                    self.assertEqual(actual, expected)

    def test_reuse_ignores_views_when_host_keys_need_normalizing(self):
        host = self.hosts.pop(W)
        self.hosts[W.replace(":", "-")] = host
        expected = self.view()
        # A supplied view cannot be trusted after host-key normalization.
        actual = model.build_network_center(self.hosts, self.snapshot, self.details, self.mesh,
                     entity_ids={W: "sensor.renamed_status"},
                     router_names={R: "FRITZ!Box 7590 AX"},
                     wlan_views={W: {"metadata": {"invalid": True}}})
        self.assertEqual(actual, expected)

    def test_signal_missing_invalid_offline(self):
        self.details[W] = DeviceDetails(W)
        self.details[W].add("mesh_rx_rcpi_raw", 255, source="mesh")
        self.assertIsNone(next(n for n in self.view()["nodes"] if n["id"] == W)["signal"])
        self.details[W].add("mesh_rx_rcpi_raw", -65, source="mesh")
        signal = next(n for n in self.view()["nodes"] if n["id"] == W)["signal"]
        self.assertTrue(signal["derived_grade"])
        self.assertEqual(signal["observation"]["value"], -65)
        self.hosts[W]["status_active"] = False
        self.assertIsNone(next(n for n in self.view()["nodes"] if n["id"] == W)["signal"])

    def test_layout_does_not_remove_cross_links(self):
        edges = [{"source": R, "target": S}, {"source": S, "target": A},
                 {"source": R, "target": A}]
        before = list(edges)
        rows = model._layout_rows([R, S, A, E], edges, [R])
        self.assertEqual(set(sum(rows, [])), {R, S, A, E})
        self.assertEqual(edges, before)

    def test_multiple_confirmed_component_links_survive_without_parent_selection(self):
        self.snapshot["mesh_links"] = []
        self.snapshot["direct_links"] = [
            {"source_mac": S, "target_mac": R, "connection": "direct_confirmed",
             "source_port_id": "1", "target_port_id": "LAN 1"},
            {"source_mac": S, "target_mac": A, "connection": "direct_confirmed",
             "source_port_id": "2", "target_port_id": "LAN 1"},
        ]
        view = self.view()
        nodes = {n["id"]: n for n in view["nodes"]}
        self.assertIsNone(nodes[S]["peer"])
        self.assertEqual({frozenset((e["source"], e["target"])) for e in view["component_edges"]},
                         {frozenset((R, S)), frozenset((S, A))})
        self.assertTrue(all(e["physical_link_confirmed"] for e in view["component_edges"]))

    def test_repeater_uplink_reaches_map_without_frontend_inference(self):
        self.hosts[A].update({"device_type": "repeater", "interface_type": "802.11"})
        self.details[A] = DeviceDetails(A)
        self.mesh["links"] = [
            {"source_mac": A, "target_mac": R, "source_interface": "UPLINK:2G:0",
             "target_interface": "AP:2G:0", "link_type": "WLAN", "link_state": "CONNECTED"},
            {"source_mac": R, "target_mac": A, "source_interface": "AP:5G:0",
             "target_interface": "UPLINK:5G:0", "link_type": "WLAN", "link_state": "CONNECTED"},
            {"source_mac": A, "target_mac": W, "source_interface": "AP:2G:0",
             "link_type": "WLAN", "link_state": "CONNECTED"},
        ]
        for peer in (R, W):
            self.details[A].add("mesh_reported_link", {
                "peer_mac": peer, "link_type": "WLAN", "link_state": "CONNECTED",
            }, source="avm_mesh")
        view = self.view()
        nodes = {n["id"]: n for n in view["nodes"]}
        self.assertEqual(nodes[A]["peer"]["mac"], R)
        self.assertEqual(nodes[A]["peer"]["name"], "FRITZ!Box 7590 AX")
        self.assertEqual([edge for edge in view["component_edges"] if edge["medium"] == "wlan"],
                         [{"source": R, "target": A, "evidence": "avm_mesh",
                           "medium": "wlan", "physical_link_confirmed": False}])
        groups = {g["component_id"]: g["device_ids"] for g in view["groups"]}
        self.assertEqual(groups[A], [W])
        self.assertIn(A, view["layout_rows"][1])

    def test_component_detail_graph_shows_only_selected_component_and_endpoints(self):
        view = self.view()
        graph = view["detail_views"][S]
        self.assertEqual(graph["node_ids"], [S, E])
        self.assertEqual(graph["layout_rows"], [[S], [E]])
        self.assertEqual(len(view["component_edges"]), 1)
        self.assertEqual((view["component_edges"][0]["source"], view["component_edges"][0]["target"]), (R, S))
        self.assertNotIn(view["component_edges"][0], graph["edges"])
        self.assertEqual(len(graph["edges"]), 1)
        self.assertEqual(graph["edges"][0], {
            "source": S, "target": E, "evidence": "fdb_reachable_via_port",
            "medium": "lan", "physical_link_confirmed": False,
        })
        self.assertNotIn(O, graph["node_ids"])
        self.assertNotIn(U, graph["node_ids"])
        self.assertNotIn(W, graph["node_ids"])
        wlan = view["detail_views"][A]
        self.assertEqual(wlan["node_ids"], [A, W])
        self.assertEqual(wlan["edges"][0]["medium"], "wlan")
        self.assertEqual(wlan["edges"][0]["evidence"], "avm_mesh")
        self.assertFalse(wlan["edges"][0]["physical_link_confirmed"])

    def test_detail_graph_rows_keep_every_endpoint_in_large_group(self):
        devices = [f"00:00:00:00:01:{index:02X}" for index in range(23)]
        nodes = {mac: {"peer": {"mac": R, "medium": "wlan",
                                "evidence": "avm_mesh", "physical_link_confirmed": False}}
                 for mac in devices}
        groups = {R: {"device_ids": devices}}
        graph = model._component_detail_views(nodes, groups)[R]
        self.assertEqual(graph["layout_rows"][0], [R])
        self.assertEqual(sum(graph["layout_rows"][1:], []), devices)
        self.assertTrue(all(len(row) <= 4 for row in graph["layout_rows"]))
        self.assertEqual(len(graph["edges"]), len(devices))

    def test_device_metrics_reuse_sensor_values_and_exclude_wrong_medium(self):
        for field, value in (("wifi_rate_rx_mbps", 0), ("wifi_rate_tx_mbps", 72),
                             ("mesh_rx_rcpi_raw", -43), ("mesh_wifi_channel", 7),
                             ("mesh_connected_ap_band_mhz", 2400)):
            self.details[W].add(field, value, source="avm_mesh")
        self.details[W].add("lan_switch_port", {"switch_mac": S, "interface_name": "4",
                            "endpoint_access": "ethernet", "switch_port_reported_speed_mbps": 1000},
                            source="snmp")
        self.details[E] = DeviceDetails(E)
        self.details[E].add("lan_switch_port", {"switch_mac": S, "interface_name": "2",
                            "endpoint_access": "ethernet", "switch_port_reported_speed_mbps": 1000},
                            source="snmp")
        nodes = {n["id"]: n for n in self.view()["nodes"]}
        wlan = nodes[W]["connection_metrics"]
        self.assertEqual(wlan["rx_rate"]["value"], 0)
        self.assertEqual(wlan["tx_rate"]["value"], 72)
        self.assertEqual(wlan["signal_strength"]["unit"], "dBm")
        self.assertEqual(wlan["channel"]["value"], 7)
        self.assertEqual(wlan["band"]["value"], "2,4 GHz")
        self.assertNotIn("port_speed", wlan)
        lan = nodes[E]["connection_metrics"]
        self.assertEqual(lan["switch_port"]["value"], "2")
        self.assertEqual(lan["port_speed"]["value"], 1000)
        self.assertEqual(lan["port_speed"]["direct_connection"], "unconfirmed")
        self.assertNotIn("rx_rate", lan)
        self.assertEqual(nodes[O]["connection_metrics"], {})
        self.assertEqual(nodes[U]["connection_metrics"], {})


    def avm_readings(self, port=2, speed=1000, raw_active=True, resolved=True,
                     mesh_port="LAN:2", interface="Ethernet", master=True, extra_fdb=True):
        self.hosts[E].update(active=raw_active, status_active=resolved,
                             interface_type=interface, mac=E,
                             tr064_observed_at="2026-12-02T08:11:12+00:00",
                             raw={"X_AVM-DE_Port": port, "X_AVM-DE_Speed": speed})
        self.details[E] = importlib.import_module(PKG + ".device_details").details_from_host(self.hosts[E])
        self.snapshot["mesh_links"][1]["source_interface"] = mesh_port
        self.snapshot["nodes"][0]["mesh_role"] = "master" if master else None
        if extra_fdb:
            self.details[E].add("lan_switch_port", {
                "switch_mac": S, "interface_name": "2", "endpoint_access": "ethernet",
                "switch_port_reported_speed_mbps": 2500}, source="snmp")
        node = next(n for n in self.view()["nodes"] if n["id"] == E)
        return node["connection_metrics"]

    def test_avm_reported_lan_speed_uses_host_fields_not_unrelated_switch(self):
        for port, speed in ((2, 1000), ("2", "1000")):
            metrics = self.avm_readings(port, speed)
            self.assertEqual(metrics["avm_lan_port"]["value"], 2)
            self.assertEqual(metrics["avm_lan_speed"]["value"], 1000)
            self.assertEqual(metrics["avm_lan_speed"]["source"], "tr064")
            self.assertEqual(metrics["avm_lan_speed"]["source_field"], "X_AVM-DE_Speed")
            self.assertEqual(metrics["avm_lan_speed"]["unit"], "Mbit/s")
            self.assertEqual(metrics["avm_lan_speed"]["observed_at"], "2026-12-02T08:11:12+00:00")
            self.assertNotIn("port_speed", metrics)
            self.assertNotIn("rx_rate", metrics)

    def test_avm_port_mismatch_does_not_publish(self):
        for port in (None, 1, 0, True, "2.0", "invalid"):
            self.assertNotIn("avm_lan_speed", self.avm_readings(port=port))
            self.assertNotIn("avm_lan_port", self.avm_readings(port=port))

    def test_avm_missing_or_invalid_speed_does_not_invent_value(self):
        for speed in (None, 0, -1, True, 1000.5, "invalid"):
            metrics = self.avm_readings(speed=speed)
            self.assertIn("avm_lan_port", metrics)
            self.assertNotIn("avm_lan_speed", metrics)

    def test_avm_lan_readings_require_online_ethernet_and_master(self):
        for kwargs in ({"raw_active":False}, {"resolved":False}, {"interface":"802.11"},
                       {"interface":None}, {"master":False}):
            self.assertNotIn("avm_lan_speed", self.avm_readings(**kwargs))

    def test_avm_lan_readings_do_not_override_selected_switch(self):
        metrics = self.avm_readings(port=1, mesh_port="LAN 1")
        self.assertNotIn("avm_lan_speed", metrics)
        self.assertEqual(metrics["port_speed"]["value"], 2500)

    def test_identity_sources_only_for_displayed_fields(self):
        self.hosts[W].update({
            "device_manufacturer": "Meross", "device_model": "mss305-un",
            "device_hardware_version": "8.0.0", "device_software_version": "8.3.15",
            "mac_vendor": "Chengdu Meross Technology Co., Ltd.", "mac_vendor_source": "ieee_prefix",
            "registry_identity_sources": {
                field: {"source": "ha_registry", "integrations": ["meross_lan"]}
                for field in ("device_manufacturer", "device_model", "device_hardware_version",
                              "device_software_version", "device_model_id")
            },
        })
        node = next(n for n in self.view()["nodes"] if n["id"] == W)
        self.assertEqual(node["identity_sources"], {
            "device_manufacturer": "ha_registry · meross_lan",
            "device_model": "ha_registry · meross_lan",
            "device_hardware_version": "ha_registry · meross_lan",
            "device_software_version": "ha_registry · meross_lan",
            "mac_vendor": "ieee_prefix",
        })
        self.assertNotIn("device_model_id", node)
        self.assertNotIn("registry_identity_sources", node)

    def test_identity_source_not_inferred_from_classification_or_unselected_registry(self):
        self.hosts[W].update({"device_type_source": "snmp_sys_object_id",
                              "ha_registry": {"metadata": {"model": "Shelly"}},
                              "registry_identity_sources": {"device_model": {"source": "ha_registry"}}})
        node = next(n for n in self.view()["nodes"] if n["id"] == W)
        self.assertNotIn("identity_sources", node)

    def test_protocol_firmware_source_only_when_its_value_is_displayed(self):
        self.hosts[E].update({"device_firmware_version": "1.2.3",
                              "device_firmware_source": "entity_mib",
                              "device_model": "Switch", "device_model_source": "snmp_sys_object_id"})
        node = next(n for n in self.view()["nodes"] if n["id"] == E)
        self.assertEqual(node["device_software_version"], "1.2.3")
        self.assertEqual(node["identity_sources"], {"device_software_version": "entity_mib",
                                                    "device_model": "snmp_sys_object_id"})
        self.hosts[E]["device_software_version"] = "2.0"
        node = next(n for n in self.view()["nodes"] if n["id"] == E)
        self.assertEqual(node["device_software_version"], "2.0")
        self.assertNotIn("device_software_version", node["identity_sources"])
