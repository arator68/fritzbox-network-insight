"""Exercise the actual coordinator recorder with isolated dependencies."""
import ast
import asyncio
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from types import SimpleNamespace
from typing import Any
import unittest
from unittest.mock import AsyncMock, Mock

from test_internal_graph import _load_module, PACKAGE
from test_port_telemetry import module as port_module

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
matcher = _load_module(PACKAGE + ".lldp_matcher", "lldp_matcher.py")
model = _load_module(PACKAGE + ".model", "model.py")
fdb_model = _load_module(PACKAGE + ".fdb_model", "fdb_model.py")
SW = "02:00:00:00:00:01"
HOST = "02:00:00:00:00:02"
OLD = "2026-11-30T12:00:00+00:00"


def port_record():
    return {"protocols": ["snmp"], "last_run": OLD, "port_telemetry_status": "ok",
            "port_telemetry_observed_at": OLD,
            "port_telemetry": json.dumps([{"if_index": 16,
                "interface_name": "gigabitEthernet 1/0/16", "reported_speed_mbps": 1000}])}


def neighbor(port=16):
    return {"local_port_number": str(port), "local_port_id": f"gigabitEthernet 1/0/{port}",
            "chassis_id_subtype": "4", "chassis_id": HOST, "port_id": "eth0"}


def fdb_row(port=16):
    return {"mac": HOST, "bridge_port": str(port), "vlan_id": "1",
            "interface_name": f"gigabitEthernet 1/0/{port}",
            "if_index": str(port), "connection": "reachable_via_port"}


class SnmpRefreshPublicationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tree = ast.parse((ROOT / "coordinator.py").read_text(encoding="utf-8"))
        self.cls = next(n for n in tree.body if isinstance(n, ast.ClassDef)
                        and n.name == "FritzBoxDataUpdateCoordinator")
        fn = next(n for n in self.cls.body if isinstance(n, ast.AsyncFunctionDef)
                  and n.name == "async_record_manual_discovery")
        ns = {"Any": Any, "SnmpResponse": object, "json": json,
              "datetime": datetime, "timezone": timezone, "monotonic": lambda: 1000,
              "match_lldp_neighbors": matcher.match_lldp_neighbors,
              "build_lldp_links": model.build_lldp_links,
              "build_fdb_observations": fdb_model.build_fdb_observations,
              "merge_port_telemetry": port_module.merge_port_telemetry,
              "merge_port_history": lambda old, new: old + new,
              "_LOGGER": logging.getLogger(__name__)}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), "<recorder>", "exec"), ns)
        self.record = ns[fn.name]
        self.hosts = {SW: {"mac": SW, "name": "Switch"}, HOST: {"mac": HOST, "name": "Server"}}
        self.old_links = model.build_lldp_links(
            SW, matcher.match_lldp_neighbors([neighbor()], self.hosts), observed_at=OLD)
        self.old_fdb = fdb_model.build_fdb_observations(SW, [fdb_row()], self.hosts, observed_at=OLD)
        self.c = SimpleNamespace(
            data=self.hosts, device_details={}, entry=SimpleNamespace(options={}),
            topology_observations={SW: list(self.old_links)},
            fdb_observations={SW: list(self.old_fdb)}, port_history=[],
            discovery_results={SW: port_record()},
            _topology_save_lock=asyncio.Lock(), _device_status=SimpleNamespace(record_snmp=Mock()),
            _port_status_monitor=SimpleNamespace(record_snapshot=Mock()),
            _topology_refresh=SimpleNamespace(record=Mock()),
            _record_snmp_identity=Mock(return_value=True), _async_save_identifications=AsyncMock(),
            async_save_discovery_summary=AsyncMock(), _async_save_port_telemetry=AsyncMock(),
            _apply_device_status=Mock(), _publish_connection_views=Mock(),
            async_update_listeners=Mock(),
            topology_store=SimpleNamespace(async_save=AsyncMock()),
            fdb_topology_store=SimpleNamespace(async_save=AsyncMock()),
            port_history_store=SimpleNamespace(async_save=AsyncMock()))

    async def apply(self, details, publish=False, protocols=("snmp",)):
        return await self.record(self.c, SW, status="responded" if protocols else "no_response",
                                 requested=1, checked=1, protocols=protocols,
                                 details=details, publish=publish, scan_hosts=self.hosts)

    async def test_successful_lldp_and_identity_independent_of_fdb_failure(self):
        accepted = await self.apply({"lldp_status": "ok",
            "lldp_neighbors": json.dumps([neighbor(17)]), "fdb_status": "unavailable",
            "port_telemetry_status": "unavailable", "port_telemetry": "[]"})
        self.assertFalse(accepted)
        self.assertEqual(self.c.topology_observations[SW][0]["source_port_number"], "17")
        self.c.topology_store.async_save.assert_awaited_once()
        self.c._record_snmp_identity.assert_called_once()
        self.c._async_save_identifications.assert_awaited_once()
        self.assertEqual(self.c.fdb_observations[SW], self.old_fdb)
        self.c.fdb_topology_store.async_save.assert_not_awaited()
        self.assertEqual(self.c.discovery_results[SW]["port_telemetry_observed_at"], OLD)
        self.c._port_status_monitor.record_snapshot.assert_not_called()
        self.c.async_update_listeners.assert_not_called()
        self.c._publish_connection_views.assert_not_called()

    async def test_failed_lldp_preserves_port16_while_fdb_updates(self):
        accepted = await self.apply({"lldp_status": "timeout", "lldp_neighbors": "[]",
            "fdb_status": "ok", "fdb_truncated": "false", "fdb_entries": json.dumps([fdb_row()])})
        self.assertTrue(accepted)
        self.assertEqual(self.c.topology_observations[SW], self.old_links)
        self.c.topology_store.async_save.assert_not_awaited()
        self.c.fdb_topology_store.async_save.assert_awaited_once()
        self.assertNotEqual(self.c.fdb_observations[SW][0]["observed_at"], OLD)
        self.c._port_status_monitor.record_snapshot.assert_not_called()

    async def test_incomplete_or_missing_lldp_status_cannot_erase_links(self):
        for details in ({"lldp_status": "incomplete", "lldp_neighbors": "[]"},
                        {"lldp_neighbors": "[]"},
                        {"lldp_status": "ok", "lldp_neighbors": "[]"},
                        {"lldp_status": "empty", "lldp_neighbors": "invalid"}):
            with self.subTest(details=details):
                await self.apply(details)
                self.assertEqual(self.c.topology_observations[SW], self.old_links)
        self.c.topology_store.async_save.assert_not_awaited()

    async def test_successful_empty_lldp_table_can_remove_links(self):
        await self.apply({"lldp_status": "empty", "lldp_neighbors": "[]",
                          "fdb_status": "unavailable"})
        self.assertEqual(self.c.topology_observations[SW], [])
        self.c.topology_store.async_save.assert_awaited_once()
        self.assertEqual(self.c.fdb_observations[SW], self.old_fdb)

    async def test_incomplete_invalid_or_empty_automatic_fdb_retains_previous(self):
        for details in ({"fdb_status": "ok", "fdb_truncated": "true", "fdb_entries": "[]"},
                        {"fdb_status": "ok", "fdb_truncated": "false", "fdb_entries": "[]"},
                        {"fdb_status": "ok", "fdb_truncated": "false", "fdb_entries": "[{}]"},
                        {"fdb_status": "ok", "fdb_truncated": "false", "fdb_entries": "invalid"}):
            with self.subTest(details=details):
                self.assertFalse(await self.apply(details))
                self.assertEqual(self.c.fdb_observations[SW], self.old_fdb)
        self.c.fdb_topology_store.async_save.assert_not_awaited()

    async def test_fresh_telemetry_without_fdb_is_persisted_without_new_binding(self):
        attempt = port_record()
        attempt.pop("last_run")
        self.assertFalse(await self.apply({**attempt, "fdb_status": "unavailable"}))
        self.c._async_save_port_telemetry.assert_awaited_once()
        self.assertNotEqual(self.c.discovery_results[SW]["port_telemetry_observed_at"], OLD)
        self.c._port_status_monitor.record_snapshot.assert_not_called()
        self.c.async_update_listeners.assert_not_called()

    async def test_manual_no_response_retains_port_data_and_publishes_once(self):
        publication = Mock()
        publication.attach_mock(self.c._publish_connection_views, "views")
        publication.attach_mock(self.c.async_update_listeners, "listeners")
        await self.apply({}, publish=True, protocols=())
        self.assertEqual(self.c.topology_observations[SW], self.old_links)
        self.assertEqual(self.c.discovery_results[SW]["port_telemetry_observed_at"], OLD)
        self.c._async_save_port_telemetry.assert_not_awaited()
        self.c.async_update_listeners.assert_called_once()
        self.c._publish_connection_views.assert_called_once_with(self.hosts)
        self.assertEqual([call[0] for call in publication.mock_calls], ["views", "listeners"])
        self.c._port_status_monitor.record_snapshot.assert_not_called()

    def test_automatic_scan_defers_publication(self):
        fn = next(n for n in self.cls.body if isinstance(n, ast.AsyncFunctionDef)
                  and n.name == "_async_refresh_snmp_topology")
        calls = [node for node in ast.walk(fn) if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Attribute)
                 and node.func.attr == "async_record_manual_discovery"]
        self.assertEqual(len(calls), 1)
        options = {kw.arg: kw.value for kw in calls[0].keywords}
        self.assertIs(options["publish"].value, False)
        self.assertFalse(any(isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                             and node.func.attr == "async_update_listeners" for node in ast.walk(fn)))


if __name__ == "__main__":
    unittest.main()
