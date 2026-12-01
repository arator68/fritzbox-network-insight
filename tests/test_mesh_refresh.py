import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight/mesh_refresh.py"
spec = importlib.util.spec_from_file_location("mesh_refresh", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

MAC = "AA:BB:CC:DD:EE:FF"
PEER = "AA:BB:CC:DD:EE:01"
ONLINE = {MAC: {"active": True}}
OFFLINE = {MAC: {"active": False}}


class MeshRefreshTests(unittest.TestCase):
    def test_initial_and_regular_refresh_unchanged(self):
        self.assertEqual(module.pending_mesh_refresh(None, ONLINE, {}, 100), {})
        self.assertTrue(module.mesh_refresh_due(0, 100, {}))
        self.assertFalse(module.mesh_refresh_due(100, 999, {}))
        self.assertTrue(module.mesh_refresh_due(100, 1000, {}))

    def test_returning_host_triggers_refresh_with_rate_limit(self):
        pending = module.pending_mesh_refresh(OFFLINE, ONLINE, {}, 120)
        self.assertEqual(pending, {MAC: 420})
        self.assertFalse(module.mesh_refresh_due(100, 159, pending))
        self.assertTrue(module.mesh_refresh_due(100, 160, pending))
        self.assertEqual(module.pending_mesh_refresh(ONLINE, ONLINE, pending, 180), pending)

    def test_missing_host_now_online_triggers_refresh(self):
        self.assertEqual(module.pending_mesh_refresh({}, ONLINE, {}, 100), {MAC: 400})

    def test_retry_until_connected_observation(self):
        pending = {MAC: 400}
        self.assertEqual(module.resolve_mesh_refresh(pending, {"links": []}), pending)
        link = {"source_mac": PEER, "target_mac": MAC, "link_state": "DISCONNECTED"}
        self.assertEqual(module.resolve_mesh_refresh(pending, {"links": [link]}), pending)
        link["link_state"] = "CONNECTED"
        self.assertEqual(module.resolve_mesh_refresh(pending, {"links": [link]}), {})

    def test_alias_is_matched_only_to_explicit_link(self):
        canonical = "AA:BB:CC:DD:EE:02"
        snapshot = {"aliases": {MAC: canonical}, "links": [
            {"source_mac": PEER, "target_mac": canonical, "link_state": "CONNECTED"}]}
        self.assertEqual(module.resolve_mesh_refresh({MAC: 400}, snapshot), {})

    def test_retry_expires_and_does_not_restart_for_unchanged_host(self):
        self.assertEqual(module.pending_mesh_refresh(ONLINE, ONLINE, {MAC: 400}, 400), {})
        self.assertEqual(module.pending_mesh_refresh(ONLINE, ONLINE, {}, 460), {})
        self.assertEqual(module.pending_mesh_refresh(ONLINE, OFFLINE, {MAC: 400}, 200), {})

    def test_multiple_hosts_share_one_refresh(self):
        current = {MAC: {"active": True}, PEER: {"active": True}}
        pending = module.pending_mesh_refresh({}, current, {}, 120)
        self.assertEqual(pending, {MAC: 420, PEER: 420})
        self.assertTrue(module.mesh_refresh_due(100, 180, pending))
