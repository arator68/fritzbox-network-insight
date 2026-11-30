"""WLAN connection metadata must not infer topology or radio bands."""
import importlib.util
import pathlib
import sys
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
PACKAGE = "wlan_metadata_test_package"
pkg = types.ModuleType(PACKAGE)
pkg.__path__ = [str(ROOT)]
sys.modules.setdefault(PACKAGE, pkg)


def load(name):
    spec = importlib.util.spec_from_file_location(f"{PACKAGE}.{name}", ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


details_module = load("device_details")
module = load("wlan_connection_metadata")


class WlanConnectionMetadataTests(unittest.TestCase):
    MAC = "68:F6:3B:6B:48:0A"
    PEER = "66:B5:8D:22:C9:0C"

    def test_explicit_wlan_role_band_and_connected_peer(self):
        details = details_module.DeviceDetails(self.MAC)
        details.add("wifi_frequency_band_mhz", 5000, source="tr064")
        details.add("mesh_reported_link", {
            "peer_mac": self.PEER, "link_type": "WLAN", "link_state": "CONNECTED",
        }, source="avm_mesh")
        host = {"active": True, "interface_type": "802.11"}
        mesh = {"aliases": {self.PEER: self.PEER},
                "nodes": [{"mac": self.PEER, "name": "Repeater-Flur.koch.local"}]}
        observed = module.connection_metadata(self.MAC, host, details, {}, mesh)
        self.assertEqual(observed["role"]["value"], "Endgerät")
        self.assertEqual(observed["band"]["value"], "5 GHz")
        self.assertEqual(observed["peer"]["value"], "Repeater-Flur.koch.local")
        self.assertEqual(observed["peer"]["connection_scope"], "avm_reported_wlan_link")

    def test_channel_band_without_disconnected_peer(self):
        details = details_module.DeviceDetails(self.MAC)
        details.add("mesh_wifi_channel", 104, source="avm_mesh")
        details.add("mesh_reported_link", {
            "peer_mac": self.PEER, "link_type": "WLAN", "link_state": "DISCONNECTED",
        }, source="avm_mesh")
        observed = module.connection_metadata(
            self.MAC, {"active": True, "interface_type": "802.11"}, details, {}, {}
        )
        self.assertEqual(set(observed), {"role", "band"})
        self.assertEqual(observed["band"]["value"], "5 GHz")
        self.assertNotIn("peer", observed)

    def test_channel_104_derives_five_ghz_with_provenance(self):
        details = details_module.DeviceDetails(self.MAC)
        details.add("mesh_peer_interface_channel", 104, source="avm_mesh_radio")
        observed = module.connection_metadata(
            self.MAC, {"active": True, "interface_type": "802.11"}, details, {}, {}
        )
        self.assertEqual(observed["band"]["value"], "5 GHz")
        self.assertEqual(observed["band"]["source"], "derived_from_wlan_channel")
        self.assertEqual(observed["band"]["channel"], 104)
        self.assertEqual(observed["band"]["source_field"], "mesh_peer_interface_channel")

    def test_explicit_band_takes_precedence_over_channel(self):
        details = details_module.DeviceDetails(self.MAC)
        details.add("wifi_frequency_band_mhz", 5000, source="tr064")
        details.add("mesh_peer_interface_channel", 104, source="avm_mesh_radio")
        observed = module.connection_metadata(
            self.MAC, {"active": True, "interface_type": "802.11"}, details, {}, {}
        )
        self.assertEqual(observed["band"]["source"], "tr064")

    def test_channel_one_is_ambiguous_without_radio_band(self):
        details = details_module.DeviceDetails(self.MAC)
        details.add("mesh_peer_interface_channel", 1, source="avm_mesh_radio")
        observed = module.connection_metadata(
            self.MAC, {"active": True, "interface_type": "802.11"}, details, {}, {}
        )
        self.assertNotIn("band", observed)

    def test_channel_one_with_explicit_two_point_four_band(self):
        details = details_module.DeviceDetails(self.MAC)
        details.add("mesh_peer_interface_channel", 1, source="avm_mesh_radio")
        details.add("wifi_frequency_band_mhz", 2400, source="tr064")
        observed = module.connection_metadata(
            self.MAC, {"active": True, "interface_type": "802.11"}, details, {}, {}
        )
        self.assertEqual(observed["band"]["value"], "2,4 GHz")
        self.assertEqual(observed["band"]["source"], "tr064")

    def test_connected_repeater_interface_band_without_tr064(self):
        details = details_module.DeviceDetails(self.MAC)
        details.add("mesh_connected_ap_band_mhz", 2400, source="avm_mesh_radio")
        details.add("mesh_peer_interface_channel", 7, source="avm_mesh_radio")
        observed = module.connection_metadata(
            self.MAC, {"active": True, "interface_type": "802.11"}, details, {}, {}
        )
        self.assertEqual(observed["band"]["value"], "2,4 GHz")
        self.assertEqual(observed["band"]["source"], "avm_mesh_connected_ap_interface")

    def test_offline_and_non_wlan_have_no_connection_metadata(self):
        details = details_module.DeviceDetails(self.MAC)
        for host in ({"active": False, "interface_type": "802.11"},
                     {"active": True, "interface_type": "Ethernet"}):
            self.assertEqual(
                module.connection_metadata(self.MAC, host, details, {}, {}), {}
            )


    def _repeater_metadata(self, links, aliases=None):
        router = "04:B4:FE:18:79:65"
        client = self.MAC
        details = details_module.DeviceDetails(self.PEER)
        for peer in (router, client):
            details.add("mesh_reported_link", {
                "peer_mac": peer, "link_type": "WLAN", "link_state": "CONNECTED",
            }, source="avm_mesh")
        hosts = {
            router: {"name": "Router"},
            client: {"name": "Client"},
        }
        return module.connection_metadata(
            self.PEER, {"active": True, "interface_type": "802.11", "device_type": "repeater"},
            details, hosts, {"links": links, "aliases": aliases or {}},
        )

    def _link(self, source, target, source_interface, target_interface, state="CONNECTED"):
        return {"source_mac": source, "target_mac": target,
                "source_interface": source_interface, "target_interface": target_interface,
                "link_type": "WLAN", "link_state": state}

    def test_repeater_dual_band_uplink_not_downstream_clients(self):
        router = "04:B4:FE:18:79:65"
        radio = "04:B4:FE:18:79:67"
        links = [
            self._link(self.PEER, router, "UPLINK:2G:0", "AP:2G:0"),
            self._link(radio, self.PEER, "AP:5G:0", "UPLINK:5G:0"),
            self._link(self.PEER, self.MAC, "AP:2G:0", None),
        ]
        observed = self._repeater_metadata(links, {radio: router})
        self.assertEqual(observed["peer"]["peer_mac"], router)
        self.assertEqual(observed["peer"]["value"], "Router")

    def test_repeater_without_explicit_uplink_does_not_select_client(self):
        links = [self._link(self.PEER, self.MAC, "AP:2G:0", None),
                 self._link(self.PEER, "04:B4:FE:18:79:65",
                            "UPLINK:2G:0", "AP:2G:0", "DISCONNECTED")]
        self.assertNotIn("peer", self._repeater_metadata(links))

    def test_repeater_with_conflicting_upstream_macs_remains_unassigned(self):
        links = [self._link(self.PEER, "04:B4:FE:18:79:65", "UPLINK:2G:0", "AP:2G:0"),
                 self._link(self.PEER, self.MAC, "UPLINK:5G:0", "AP:5G:0")]
        self.assertNotIn("peer", self._repeater_metadata(links))


if __name__ == "__main__":
    unittest.main()
