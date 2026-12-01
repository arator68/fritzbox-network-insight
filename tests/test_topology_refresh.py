"""Regression tests for presence-triggered topology refresh scheduling."""
import importlib.util
from pathlib import Path
import sys
import unittest

path = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight/topology_refresh.py"
spec = importlib.util.spec_from_file_location("topology_refresh_test", path)
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)

A, B, C = "02:00:00:00:00:01", "02:00:00:00:00:02", "02:00:00:00:00:03"
DEV = "02:00:00:00:00:04"

def hosts(active=True, resolved=True, interface="Ethernet"):
    return {mac: {"device_type": "switch", "active": True}
            for mac in (A, B, C)} | {
        DEV: {"active": active, "status_active": resolved, "interface_type": interface}}

class RefreshTests(unittest.TestCase):
    def setUp(self):
        self.refresh = module.TopologyRefresh()
        self.config = {A: {}, B: {}, C: {"enabled": False}}

    def test_port_offline_triggers_even_if_avm_stays_online(self):
        self.refresh.record(hosts(), hosts(resolved=False),
                            {A: [{"target_mac": DEV}]}, self.config, 100)
        self.assertEqual(self.refresh.due_switches(100), [A])
        self.assertFalse(self.refresh.mesh[DEV].online)
        self.refresh.resolve_switch(A, [{"target_mac": DEV}])
        self.assertIn((A, DEV), self.refresh.switches)
        self.refresh.resolve_switch(A, [])
        self.assertNotIn((A, DEV), self.refresh.switches)

    def test_icmp_online_before_avm_and_without_known_path(self):
        self.refresh.record(hosts(False, False, None), hosts(False, True, None),
                            {}, self.config, 100)
        self.assertEqual(self.refresh.due_switches(100), [A, B])
        self.assertTrue(self.refresh.mesh[DEV].online)
        self.refresh.resolve_switch(A, [])
        self.assertIn((A, DEV), self.refresh.switches)
        self.refresh.resolve_switch(A, [{"target_mac": DEV}])
        self.assertNotIn((A, DEV), self.refresh.switches)

    def test_wlan_does_not_trigger_fdb(self):
        self.refresh.record(hosts(False, False, "802.11"), hosts(False, True, "802.11"),
                            {}, self.config, 100)
        self.assertIn(DEV, self.refresh.mesh)
        self.assertFalse(self.refresh.switches)

    def test_regular_attempt_prevents_duplicate_and_retry_is_bounded(self):
        self.refresh.note_attempt(A, 95)
        current = hosts(False, True)
        self.refresh.record(hosts(False, False), current, {}, self.config, 100)
        self.assertEqual(self.refresh.due_switches(100), [B])
        self.refresh.note_attempt(B, 100)
        self.assertEqual(self.refresh.due_switches(160), [A, B])
        self.refresh.record(current, current, {}, self.config, 400)
        self.assertFalse(self.refresh.switches)
        self.assertFalse(self.refresh.mesh)

    def test_initial_and_unknown_states_not_events(self):
        self.refresh.record(None, hosts(), {}, self.config, 100)
        self.refresh.record(hosts(None, None), hosts(), {}, self.config, 101)
        self.assertFalse(self.refresh.mesh)
        self.assertFalse(self.refresh.switches)

    def test_mesh_waits_for_actual_report_and_handles_aliases(self):
        self.refresh.record(hosts(False, False), hosts(False, True), {}, self.config, 100)
        self.refresh.resolve_mesh({"links": []})
        self.assertIn(DEV, self.refresh.mesh)
        self.refresh.resolve_mesh({"aliases": {DEV: "canonical"}, "links": [
            {"source_mac": A, "target_mac": "canonical", "link_state": "CONNECTED"}]})
        self.assertNotIn(DEV, self.refresh.mesh)

    def test_latest_status_change_replaces_pending_event(self):
        self.refresh.record(hosts(), hosts(resolved=False), {A:[{"target_mac":DEV}]}, self.config, 100)
        self.refresh.record(hosts(resolved=False), hosts(), {A:[{"target_mac":DEV}]}, self.config, 101)
        self.assertTrue(self.refresh.switches[(A, DEV)].online)

    def test_prior_live_port_path_used_after_fdb_removed(self):
        old = hosts()
        old[DEV]["switch_port_observations"] = [{"switch_mac": A}]
        self.refresh.record(old, hosts(resolved=False), {}, self.config, 100)
        self.assertEqual(self.refresh.due_switches(100), [A])
