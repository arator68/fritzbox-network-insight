"""Safe absence tracking and MAC-scoped automatic lifecycle cleanup."""
import ast
import asyncio
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
PKG = "_device_cleanup_test"
package = types.ModuleType(PKG)
package.__path__ = [str(ROOT)]
sys.modules[PKG] = package
model = importlib.import_module(PKG + ".device_cleanup")
NS = types.SimpleNamespace
A = "D8:3A:DD:BA:FD:84"
B = "D8:3A:DD:BA:FD:83"
C = "D8:3A:DD:BA:FD:85"
DOMAIN = model.DOMAIN
ENTRY = "network-insight"


def entity(mac, name="status", *, entry=ENTRY, platform=DOMAIN, device=None):
    return NS(platform=platform, config_entry_id=entry, device_id=device or mac,
              unique_id=f"host_{mac.replace(':', '').lower()}_{name}",
              entity_id=f"sensor.{mac.replace(':', '').lower()}_{name}")


def device(mac, entries=None):
    return NS(id=mac, identifiers={(DOMAIN, mac)}, config_entries=entries or {ENTRY})


class MissingDeviceTests(unittest.TestCase):
    def test_three_successive_missing_scans_and_offline_kept(self):
        tracker = model.MissingDeviceTracker()
        hosts = {B: {"active": False}, C: {"active": None}}
        for _ in range(2):
            self.assertEqual(tracker.observe({A, B, C}, hosts, confirmed={A}), set())
        self.assertEqual(tracker.observe({A, B, C}, hosts, confirmed={A}), {A})

    def test_failed_partial_or_empty_scan_resets_streak(self):
        for present, complete in (({B}, False), (set(), True)):
            tracker = model.MissingDeviceTracker()
            for _ in range(2):
                tracker.observe({A, B}, {B}, confirmed={A})
            self.assertEqual(tracker.observe({A, B}, present, confirmed={A} if complete else set()), set())
            self.assertEqual(tracker.observe({A, B}, {B}, confirmed={A}), set())

    def test_return_and_restart_reset_streak(self):
        tracker = model.MissingDeviceTracker()
        tracker.observe({A, B}, {B}, confirmed={A})
        tracker.observe({A, B}, {A, B}, confirmed={A})
        tracker.observe({A, B}, {B}, confirmed={A})
        self.assertEqual(tracker.observe({A, B}, {B}, confirmed={A}), set())
        self.assertEqual(model.MissingDeviceTracker().observe({A, B}, {B}, confirmed={A}), set())

    def test_unconfirmed_absence_or_present_reply_never_advances(self):
        tracker = model.MissingDeviceTracker()
        for _ in range(5):
            self.assertEqual(tracker.observe({A, B}, {B}, confirmed=set()), set())
        self.assertEqual(tracker.counts, {})

    def test_bounded_candidates_rotate_and_prioritize_pending(self):
        tracker = model.MissingDeviceTracker()
        known = {f"02:00:00:00:00:{i:02X}" for i in range(20)}
        first = tracker.candidates(known, {B})
        self.assertEqual(len(first), model.MAX_VERIFICATIONS)
        tracker.observe(known, {B}, confirmed={first[0]})
        second = tracker.candidates(known, {B})
        self.assertEqual(second[0], first[0])
        self.assertFalse(set(first[1:]) & set(second))

    def test_registry_only_orphan_and_protected_global_router(self):
        central = NS(platform=DOMAIN, config_entry_id=ENTRY, device_id=B, unique_id="entry_overview")
        known, protected = model.registry_inventory([entity(A), central,
            entity(C, entry="foreign")], [device(A), device(B)], ENTRY)
        self.assertEqual(known, {A, B})
        self.assertEqual(protected, {B})
        tracker = model.MissingDeviceTracker()
        for _ in range(3):
            result = tracker.observe(known, {C}, confirmed={A}, protected=protected)
        self.assertEqual(result, {A})

    def test_registry_only_device_without_entities_is_candidate(self):
        self.assertEqual(model.registry_inventory([], [device(A)], ENTRY), ({A}, set()))

    def test_ip_reuse_is_not_identity(self):
        tracker = model.MissingDeviceTracker()
        hosts = {B: {"ip_address": "192.168.178.9", "active": True}}
        for _ in range(3):
            result = tracker.observe({A, B}, hosts, confirmed={A})
        self.assertEqual(result, {A})

    def test_topology_removes_both_directions_and_exact_chassis(self):
        rows = {A: [{"source_mac": A, "target_mac": B}],
                B: [{"source_mac": B, "target_mac": A},
                    {"source_mac": B, "target_chassis_mac": A},
                    {"source_mac": B, "target_mac": C}]}
        self.assertEqual(model.prune_topology(rows, {A}), {B: [rows[B][2]]})
        mesh = {"nodes": [{"mac": A}, {"mac": B}],
                "links": rows[B], "aliases": {A: A, B: B, C: A}}
        result = model.prune_mesh(mesh, {A})
        self.assertEqual(result["nodes"], [{"mac": B}])
        self.assertEqual(result["aliases"], {B: B})
        self.assertEqual(result["links"], [rows[B][2]])


class RegistryTests(unittest.TestCase):
    def test_only_own_entities_and_devices_removed(self):
        e1, e2, foreign = entity(A), entity(A, "ip"), entity(A, "foreign", entry="other", platform="other")
        other = entity(B)
        rows = [e1, e2, foreign, other]
        devs = [device(A), device(B)]
        registry = NS(async_remove=Mock(side_effect=lambda eid: rows.__setitem__(slice(None), [e for e in rows if e.entity_id != eid])))
        devices = NS(async_get=lambda id: next((d for d in devs if d.id == id), None),
                     async_remove_device=Mock(), async_update_device=Mock())
        er = NS(async_get=lambda hass: registry,
                async_entries_for_config_entry=lambda reg, entry: [e for e in rows if e.config_entry_id == entry],
                async_entries_for_device=lambda reg, id, **kw: [e for e in rows if e.device_id == id])
        dr = NS(async_get=lambda hass: devices, async_entries_for_config_entry=lambda reg, entry: devs)
        helper = types.ModuleType("homeassistant.helpers")
        helper.entity_registry, helper.device_registry = er, dr
        with patch.dict(sys.modules, {"homeassistant": types.ModuleType("homeassistant"),
                                      "homeassistant.helpers": helper}):
            self.assertEqual(model.remove_owned_registry_entries(None, ENTRY, {A}), {A})
            self.assertEqual(rows, [foreign, other])
            devices.async_remove_device.assert_not_called()
            rows.remove(foreign)
            model.remove_owned_registry_entries(None, ENTRY, {A})
            devices.async_remove_device.assert_called_once_with(A)

    def test_shared_legacy_device_detaches_only_our_entry(self):
        owned, foreign = entity(A), entity(A, "foreign", entry="other", platform="other")
        rows = [owned, foreign]
        d = device(A, {ENTRY, "other"})
        registry = NS(async_remove=Mock(side_effect=lambda eid: rows.remove(owned)))
        devices = NS(async_get=lambda id: d, async_remove_device=Mock(), async_update_device=Mock())
        er = NS(async_get=lambda hass: registry, async_entries_for_config_entry=lambda reg, e: [owned],
                async_entries_for_device=lambda reg, id, **kw: list(rows))
        dr = NS(async_get=lambda hass: devices, async_entries_for_config_entry=lambda reg, e: [d])
        helper = types.ModuleType("homeassistant.helpers")
        helper.entity_registry, helper.device_registry = er, dr
        with patch.dict(sys.modules, {"homeassistant": types.ModuleType("homeassistant"),
                                      "homeassistant.helpers": helper}):
            model.remove_owned_registry_entries(None, ENTRY, {A})
        self.assertEqual(rows, [foreign])
        devices.async_remove_device.assert_not_called()
        devices.async_update_device.assert_called_once_with(A, remove_config_entry_id=ENTRY)


    def test_malformed_identifier_protects_device_and_its_entities(self):
        owned = entity(A)
        mixed = device(A)
        mixed.identifiers.add(("foreign", "device", "extra"))
        malformed = device(B)
        malformed.identifiers = {(DOMAIN, B, "extra")}
        second = entity(B)
        known, protected = model.registry_inventory([owned, second], [mixed, malformed], ENTRY)
        self.assertEqual(known, {A, B})
        self.assertEqual(protected, {A, B})
        registry = NS(async_remove=Mock())
        devices = NS(async_get=Mock(), async_remove_device=Mock(), async_update_device=Mock())
        er = NS(async_get=lambda hass: registry,
                async_entries_for_config_entry=lambda reg, entry: [owned, second],
                async_entries_for_device=lambda reg, id, **kw: [])
        dr = NS(async_get=lambda hass: devices,
                async_entries_for_config_entry=lambda reg, entry: [mixed, malformed])
        helper = types.ModuleType("homeassistant.helpers")
        helper.entity_registry, helper.device_registry = er, dr
        with patch.dict(sys.modules, {"homeassistant": types.ModuleType("homeassistant"),
                                      "homeassistant.helpers": helper}):
            self.assertEqual(model.remove_owned_registry_entries(None, ENTRY, {A, B}), set())
        registry.async_remove.assert_not_called()
        devices.async_remove_device.assert_not_called()
        devices.async_update_device.assert_not_called()

    def test_nonstandard_identifier_on_current_record_blocks_removal(self):
        candidate = device(A)
        current = device(A)
        current.identifiers.add(("foreign", "device", "extra"))
        registry = NS(async_remove=Mock())
        devices = NS(async_get=lambda id: current, async_remove_device=Mock(),
                     async_update_device=Mock())
        er = NS(async_get=lambda hass: registry,
                async_entries_for_config_entry=lambda reg, entry: [],
                async_entries_for_device=lambda reg, id, **kw: [])
        dr = NS(async_get=lambda hass: devices,
                async_entries_for_config_entry=lambda reg, entry: [candidate])
        helper = types.ModuleType("homeassistant.helpers")
        helper.entity_registry, helper.device_registry = er, dr
        with patch.dict(sys.modules, {"homeassistant": types.ModuleType("homeassistant"),
                                      "homeassistant.helpers": helper}):
            model.remove_owned_registry_entries(None, ENTRY, {A})
        devices.async_remove_device.assert_not_called()
        devices.async_update_device.assert_not_called()


class StorageTests(unittest.IsolatedAsyncioTestCase):
    def coordinator(self):
        def store():
            return NS(async_save=AsyncMock(), async_load=AsyncMock(return_value={A: {}, B: {}}))
        values = {A: {"name": "removed"}, B: {"name": "kept"}}
        records = {B: [{"source_mac": B, "target_mac": A},
                       {"source_mac": B, "target_mac": C}]}
        return NS(
            _identification_save_lock=asyncio.Lock(), _topology_save_lock=asyncio.Lock(),
            _discovery_summary_lock=asyncio.Lock(),
            device_identifications=dict(values), discovery_summaries={**values, None: {"status": "global"}},
            topology_observations=records, fdb_observations=records,
            port_history=list(records[B]), discovery_results=dict(values),
            device_details=dict(values), _wlan_observations=dict(values), _mesh_wlan_details=dict(values),
            _mesh_refresh_pending=dict(values), _tplink_identities=dict(values),
            _icmp_discovery=NS(attempts=dict(values)),
            _repeater_client_values={"ap": dict(values)}, _repeater_diag_values={},
            entry=NS(options={}), mesh_topology={"nodes": [{"mac": A}, {"mac": B}], "links": [], "aliases": {}},
            _device_status=NS(forget=Mock()), _port_status_monitor=NS(forget=Mock()),
            _topology_refresh=NS(forget=Mock()), refresh_diagnostics=NS(forget=Mock()),
            _dns_resolver=NS(async_forget=AsyncMock()),
            identification_store=store(), discovery_summary_store=store(), topology_store=store(),
            fdb_topology_store=store(), port_history_store=store(), switch_port_telemetry_store=store())

    async def test_purge_all_persistent_stores_and_preserve_unrelated_mac(self):
        c = self.coordinator()
        await model.purge_device_data(c, {A})
        self.assertEqual(set(c.device_identifications), {B})
        self.assertEqual(set(c.discovery_summaries), {B, None})
        self.assertEqual(set(c.discovery_results), {B})
        self.assertEqual(c.fdb_observations[B], [{"source_mac": B, "target_mac": C}])
        self.assertEqual(c.port_history, c.fdb_observations[B])
        c.switch_port_telemetry_store.async_save.assert_awaited_once_with({B: {}})
        c.discovery_summary_store.async_save.assert_awaited_once_with({B: {"name": "kept"}, "global": {"status": "global"}})
        for store in (c.identification_store, c.topology_store, c.fdb_topology_store, c.port_history_store):
            store.async_save.assert_awaited_once()
        c._dns_resolver.async_forget.assert_awaited_once_with({A})
        self.assertEqual(c._repeater_client_values["ap"], {B: {"name": "kept"}})

    async def test_storage_failure_leaves_in_memory_state_for_retry(self):
        c = self.coordinator()
        c.port_history_store.async_save.side_effect = OSError("disk unavailable")
        with self.assertRaises(OSError):
            await model.purge_device_data(c, {A})
        self.assertIn(A, c.device_identifications)
        self.assertIn(A, c.discovery_results)
        c._dns_resolver.async_forget.assert_not_awaited()


class CoordinatorLifecycleTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tree = ast.parse((ROOT / "coordinator.py").read_text())
        cls = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                   and node.name == "FritzBoxDataUpdateCoordinator")
        fn = next(node for node in cls.body if isinstance(node, ast.AsyncFunctionDef)
                  and node.name == "_async_update_data")
        self.cleanup = AsyncMock()
        ns = {"Any": object, "async_cleanup_missing_devices": self.cleanup, "_LOGGER": Mock()}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), "<update>", "exec"), ns)
        self.update = ns[fn.name]
        self.coordinator = NS(_device_lifecycle_lock=asyncio.Lock(), retired_macs={A},
                              _missing_devices=model.MissingDeviceTracker(),
                              refresh_diagnostics=NS(set_cleanup=Mock(), begin_cycle=Mock(), mark_cycle=Mock(), finish_cycle=Mock()),
                              _async_collect_data=AsyncMock(return_value={B: {"active": False}}),
                              _publish_connection_views=Mock(), _schedule_optional_refreshes=Mock())

    async def test_startup_basis_defers_cleanup_until_full_refresh(self):
        self.coordinator._startup_basis_only = True
        self.coordinator._startup_needs_full_refresh = True
        self.coordinator.startup_diagnostics = Mock()
        await self.update(self.coordinator)
        self.cleanup.assert_not_awaited()
        self.coordinator._publish_connection_views.assert_called_once_with({B: {"active": False}})
        self.coordinator.startup_diagnostics.begin_follow_up.assert_not_called()
        self.assertTrue(self.coordinator._startup_needs_full_refresh)
        self.coordinator._startup_basis_only = False
        await self.update(self.coordinator)
        self.cleanup.assert_awaited_once()
        self.coordinator.startup_diagnostics.begin_follow_up.assert_called_once()
        self.coordinator.startup_diagnostics.end_follow_up.assert_called_once_with("completed")
        self.assertFalse(self.coordinator._startup_needs_full_refresh)
        await self.update(self.coordinator)
        self.coordinator.startup_diagnostics.begin_follow_up.assert_called_once()

    async def test_failed_follow_up_remains_pending_for_retry(self):
        self.coordinator._startup_basis_only = False
        self.coordinator._startup_needs_full_refresh = True
        self.coordinator.startup_diagnostics = Mock()
        self.coordinator._async_collect_data.side_effect = OSError("unreachable")
        with self.assertRaises(OSError):
            await self.update(self.coordinator)
        self.cleanup.assert_not_awaited()
        self.assertTrue(self.coordinator._startup_needs_full_refresh)
        self.coordinator.startup_diagnostics.end_follow_up.assert_called_once_with("failed")
        self.coordinator._publish_connection_views.assert_not_called()

    async def test_cleanup_after_complete_collection(self):
        self.assertEqual(await self.update(self.coordinator), {B: {"active": False}})
        self.cleanup.assert_awaited_once_with(self.coordinator, {B: {"active": False}})
        self.coordinator._publish_connection_views.assert_called_once_with({B: {"active": False}})
        self.coordinator._schedule_optional_refreshes.assert_called_once_with({B: {"active": False}})
        self.assertEqual(self.coordinator.retired_macs, set())

    async def test_failed_collection_resets_and_never_removes(self):
        self.coordinator._missing_devices.observe({A, B}, {B}, confirmed={A})
        self.coordinator._async_collect_data.side_effect = OSError("unreachable")
        with self.assertRaises(OSError):
            await self.update(self.coordinator)
        self.cleanup.assert_not_awaited()
        self.assertEqual(self.coordinator._missing_devices.counts, {})

    async def test_cleanup_failure_does_not_break_monitoring(self):
        self.cleanup.side_effect = OSError("storage unavailable")
        self.assertEqual(await self.update(self.coordinator), {B: {"active": False}})


class DirectVerificationTests(unittest.TestCase):
    def setUp(self):
        tree = ast.parse((ROOT / "fritzbox_client.py").read_text())
        cls = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                   and node.name == "FritzBoxClient")
        fn = next(node for node in cls.body if isinstance(node, ast.FunctionDef)
                  and node.name == "verify_missing_hosts")
        self.Lookup = type("FritzLookUpError", (Exception,), {})
        self.hosts = Mock()
        self.connection = Mock()
        ns = {"FritzConnection": self.connection, "FritzHosts": Mock(return_value=self.hosts),
              "FritzLookUpError": self.Lookup, "normalize_mac": model.normalize_mac,
              "_LOGGER": Mock()}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), "<verify>", "exec"), ns)
        self.verify = ns[fn.name]
        self.client = NS(host="router", username="user", password="secret", timeout=10)
        self.ok = {"NewActive": True}

    def test_explicit_714_between_successful_controls(self):
        self.hosts.get_specific_host_entry.side_effect = [self.ok, self.Lookup(), self.ok]
        self.assertEqual(self.verify(self.client, [A], B), {A: "absent"})
        self.assertEqual([call.args[0] for call in self.hosts.get_specific_host_entry.call_args_list],
                         [B, A, B])

    def test_offline_entry_is_present(self):
        self.hosts.get_specific_host_entry.side_effect = [self.ok, {"NewActive": False}, self.ok]
        self.assertEqual(self.verify(self.client, [A], B), {A: "present"})

    def test_other_errors_never_confirm_absence(self):
        for error in (TimeoutError(), ValueError(), KeyError(), OSError()):
            self.hosts.get_specific_host_entry.side_effect = [self.ok, error]
            self.assertEqual(self.verify(self.client, [A], B), {A: "unverified"})

    def test_control_failure_rejects_all_negatives(self):
        for final in (self.Lookup(), TimeoutError(), {}):
            self.hosts.get_specific_host_entry.side_effect = [self.ok, self.Lookup(), final]
            self.assertEqual(self.verify(self.client, [A], B), {A: "unverified"})
        self.hosts.get_specific_host_entry.side_effect = self.Lookup()
        self.assertEqual(self.verify(self.client, [A], B), {A: "unverified"})

    def test_connection_failure_never_confirms_absence(self):
        self.connection.side_effect = OSError()
        self.assertEqual(self.verify(self.client, [A], B), {A: "unverified"})

    def test_control_mac_never_a_candidate(self):
        self.assertEqual(self.verify(self.client, [B], B), {})
        self.connection.assert_not_called()
