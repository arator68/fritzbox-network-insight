"""Verify the WLAN projection is built once, then read without work."""
import ast
from pathlib import Path
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight"


class WlanViewTests(unittest.TestCase):
    def setUp(self):
        tree = ast.parse((ROOT / "wlan_views.py").read_text())
        cls = next(node for node in tree.body if isinstance(node, ast.ClassDef))
        self.rows = Mock(side_effect=lambda details, interface: details or [])
        self.metric = Mock(side_effect=lambda rows, key: next(
            ({"value": r["value"], "source": r["source"]} for r in rows if r["field"] == key), None))
        self.metadata = Mock(return_value={"band": {"value": "5 GHz"}})
        ns = {"wlan_details_attribute": self.rows, "WLAN_METRICS": {"channel": (), "rate": ()},
              "metric_observation": self.metric, "connection_metadata": self.metadata}
        exec(compile(ast.Module(body=[cls], type_ignores=[]), "<wlan views>", "exec"), ns)
        self.views = ns[cls.name]()

    def test_reads_do_not_recompute_and_publish_replaces_old_values(self):
        hosts = {"A": {"active": True, "interface_type": "802.11"}}
        details = {"A": [{"field": "channel", "value": 104, "source": "mesh"}]}
        self.views.publish(hosts, details, {})
        for _ in range(20):
            self.assertEqual(self.views.view("A")["metrics"]["channel"],
                             {"value": 104, "source": "mesh"})
        self.rows.assert_called_once()
        self.assertEqual(self.metric.call_count, 2)
        self.metadata.assert_called_once()
        self.views.publish(hosts, {"A": []}, {})
        self.assertEqual(self.views.view("A")["metrics"], {})
        self.views.publish({}, {}, {})
        self.assertEqual(self.views.view("A"), {})

    def test_snapshot_identity_and_failed_publication_guard(self):
        hosts = {"A": {"active": True}}
        details = {"A": [{"field": "channel", "value": 104, "source": "mesh"}]}
        mesh = {}
        self.assertIsNone(self.views.for_snapshot(hosts, details, mesh))
        self.views.publish(hosts, details, mesh)
        original = self.views.for_snapshot(hosts, details, mesh)
        self.assertIs(original["A"], self.views.view("A"))
        for replacement in ((dict(hosts), details, mesh),
                            (hosts, dict(details), mesh), (hosts, details, dict(mesh))):
            self.assertIsNone(self.views.for_snapshot(*replacement))
        new_hosts = dict(hosts)
        self.rows.side_effect = ValueError("projection failed")
        with self.assertRaises(ValueError):
            self.views.publish(new_hosts, details, mesh)
        self.assertIsNone(self.views.for_snapshot(new_hosts, details, mesh))
        self.assertIs(self.views.for_snapshot(hosts, details, mesh), original)

    def test_offline_keeps_raw_observations_but_no_live_metric(self):
        self.views.publish({"A": {"active": False, "interface_type": "802.11"}},
                           {"A": [{"field": "channel", "value": 104, "source": "mesh"}]}, {})
        self.assertEqual(self.views.view("A")["metrics"], {})
        self.assertEqual(self.views.view("A")["rows"][0]["value"], 104)
        self.metric.assert_not_called()
