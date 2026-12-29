"""TR-064 connection reuse, error recovery and fresh reads."""
import ast
import logging
from pathlib import Path
from threading import Lock
from time import monotonic
from typing import Any
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"


class ClientReuseTests(unittest.TestCase):
    def setUp(self):
        tree = ast.parse((ROOT / "fritzbox_client.py").read_text())
        nodes = [node for node in tree.body if isinstance(node, ast.ClassDef)]
        self.auth = type("FritzAuthorizationError", (Exception,), {})
        self.security = type("FritzSecurityError", (Exception,), {})
        self.transport = type("FritzConnectionException", (Exception,), {})
        self.connections = [Mock(modelname="Router"), Mock(modelname="Router"), Mock(modelname="Router")]
        self.connect = Mock(side_effect=self.connections)
        self.hosts = Mock()
        self.hosts.get_hosts_attributes.side_effect = [
            [{"mac": "A", "active": True}], [{"mac": "A", "active": False}]]
        self.metrics = Mock(side_effect=[{"uptime": 1}, {"uptime": 2}])
        ns = {"Lock": Lock, "monotonic": monotonic, "Any": Any,
              "FritzConnection": self.connect, "FritzHosts": Mock(return_value=self.hosts),
              "FritzAuthorizationError": self.auth, "FritzSecurityError": self.security,
              "FritzConnectionException": self.transport, "normalize_host": lambda row: row,
              "read_router_metrics": self.metrics, "_LOGGER": logging.getLogger(__name__)}
        exec(compile(ast.Module(body=nodes, type_ignores=[]), "<client>", "exec"), ns)
        self.client = ns["FritzBoxClient"]("router", "user", "secret")
        self.auth_error = ns["FritzBoxAuthenticationError"]
        self.connection_error = ns["FritzBoxConnectionError"]

    def test_reuses_connection_but_not_measurements(self):
        self.assertTrue(self.client.get_hosts()[0]["active"])
        self.assertFalse(self.client.last_host_scan_phases["connection_reused"])
        self.assertIn("connection_setup_seconds", self.client.last_host_scan_phases)
        self.assertFalse(self.client.get_hosts()[0]["active"])
        self.assertTrue(self.client.last_host_scan_phases["connection_reused"])
        self.assertNotIn("connection_setup_seconds", self.client.last_host_scan_phases)
        self.assertIn("host_list_seconds", self.client.last_host_scan_phases)
        self.assertNotIn("router_metrics_seconds", self.client.last_host_scan_phases)
        self.connect.assert_called_once()
        self.metrics.assert_not_called()

    def test_metrics_use_independent_connection_and_no_host_lock(self):
        self.client.get_hosts()
        with self.client._host_scan_lock:
            self.assertEqual(self.client.get_router_metrics(), {"uptime": 1})
            self.assertEqual(self.client.get_router_metrics(), {"uptime": 2})
        self.assertEqual(self.connect.call_count, 2)
        self.assertEqual(self.metrics.call_count, 2)
        self.metrics.assert_called_with(self.connections[1])
        self.assertEqual(self.client.router_metrics, {})
        self.client.get_hosts()
        self.assertEqual(self.connect.call_count, 2)

    def test_missing_metrics_reconnect_without_disturbing_host_session(self):
        self.client.get_hosts()
        self.metrics.side_effect = [{}, {"uptime": 4}]
        self.assertEqual(self.client.get_router_metrics(), {})
        self.connections[1].session.close.assert_called_once()
        self.assertEqual(self.client.get_router_metrics(), {"uptime": 4})
        self.client.get_hosts()
        self.assertEqual(self.connect.call_count, 3)
        self.connections[0].session.close.assert_not_called()

    def test_transport_failure_discards_client_and_next_scan_reconnects(self):
        self.hosts.get_hosts_attributes.side_effect = [
            [{"mac": "A"}], OSError("timeout"), [{"mac": "B"}]]
        self.client.get_hosts()
        with self.assertRaises(self.connection_error):
            self.client.get_hosts()
        self.connections[0].session.close.assert_called_once()
        self.assertEqual(self.connect.call_count, 1)
        self.assertEqual(self.client.get_hosts(), [{"mac": "B"}])
        self.assertEqual(self.connect.call_count, 2)
        self.assertFalse(self.client.last_host_scan_phases["connection_reused"])

    def test_auth_failure_preserves_classification_and_does_not_retry(self):
        self.hosts.get_hosts_attributes.side_effect = self.auth()
        with self.assertRaises(self.auth_error):
            self.client.get_hosts()
        self.connections[0].session.close.assert_called_once()
        self.connect.assert_called_once()
        self.metrics.assert_not_called()

    def test_host_close_failure_preserves_auth_classification(self):
        self.hosts.get_hosts_attributes.side_effect = self.auth("rejected")
        self.connections[0].session.close.side_effect = OSError("fixture-only-do-not-log")
        with self.assertLogs(__name__, level="DEBUG") as log:
            with self.assertRaises(self.auth_error):
                self.client.get_hosts()
        self.assertIsNone(self.client._connection)
        self.connect.assert_called_once()
        self.assertTrue(any("Could not close TR-064 host session (OSError)"
                            in message for message in log.output))
        self.assertFalse(any("fixture-only-do-not-log" in message for message in log.output))

    def test_metrics_close_failure_preserves_original_exception(self):
        self.metrics.side_effect = [ValueError("original"), {"uptime": 4}]
        self.connections[0].session.close.side_effect = OSError("fixture-only-do-not-log")
        with self.assertLogs(__name__, level="DEBUG") as log:
            with self.assertRaisesRegex(ValueError, "original"):
                self.client.get_router_metrics()
        self.assertIsNone(self.client._metrics_connection)
        self.assertEqual(self.client.get_router_metrics(), {"uptime": 4})
        self.assertTrue(any("Could not close TR-064 metrics session (OSError)"
                            in message for message in log.output))
        self.assertFalse(any("fixture-only-do-not-log" in message for message in log.output))
