"""Tests for Easy Smart interface selection."""
import ast
import importlib.util
import re
from typing import Any
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight/discovery/tplink_interfaces.py"
spec = importlib.util.spec_from_file_location("tplink_interfaces_test", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class TestInterfaces(unittest.TestCase):
    def test_enabled_unique_ipv4(self):
        adapter = {"enabled": True, "name": "test0",
                   "ipv4": [{"address": "192.0.2.10"}, {"address": "192.0.2.10"},
                            {"address": "127.0.0.1"}, {"address": "169.254.1.1"},
                            {"address": "0.0.0.0"}, {"address": "invalid"}]}
        self.assertEqual(module.select_interfaces([adapter], lambda _: "02:11:22:33:44:55"),
                         [("192.0.2.10", bytes.fromhex("021122334455"))])

    def test_disabled_or_invalid_mac(self):
        for enabled, mac in [(False, "02:11:22:33:44:55"), (True, None),
                             (True, "ff:ff:ff:ff:ff:ff"), (True, "00:00:00:00:00:00")]:
            self.assertEqual(module.select_interfaces([{"enabled": enabled, "name": "test0",
                "ipv4": [{"address": "192.0.2.10"}]}], lambda _: mac), [])

    def test_multiple_interfaces(self):
        adapters = [{"enabled": True, "mac": "02:11:22:33:44:55",
                     "ipv4": [{"address": ip}]} for ip in ("192.0.2.10", "198.51.100.10")]
        self.assertEqual(len(module.select_interfaces(adapters, lambda _: "02:11:22:33:44:55")), 2)


class TestEnrichment(unittest.TestCase):
    def setUp(self):
        from types import SimpleNamespace
        self.identity = SimpleNamespace(mac="02:11:22:33:44:55", model="TL-SG1024DE", hardware=None, firmware=None)

    def test_identity_only(self):
        host = {"mac": self.identity.mac.upper(), "connected_to": "router", "ip_address": "192.0.2.10"}
        before = host.copy()
        module.enrich_host(host, self.identity)
        self.assertEqual(host["detected_device_type"], "switch")
        self.assertEqual(host["device_model"], "TL-SG1024DE")
        self.assertEqual(host["detected_device_type_source"], "tplink_easy_smart_discovery")
        self.assertEqual({k: host[k] for k in before}, before)
        self.assertEqual(set(host) - set(before), {"detected_device_type", "detected_device_type_source", "device_manufacturer", "device_model"})

    def test_existing_evidence_preserved(self):
        for extra, identification in [({"mesh_role": "slave"}, None),
                                      ({"detected_device_type": "nas"}, None),
                                      ({}, {"device_type": "switch"})]:
            host = {"mac": self.identity.mac, **extra}
            before = host.copy()
            module.enrich_host(host, self.identity, identification)
            self.assertEqual(host, before)

    def test_mac_mismatch_and_missing_identity(self):
        host = {"mac": "02:11:22:33:44:56"}
        before = host.copy()
        for identity in (self.identity, None):
            module.enrich_host(host, identity)
            self.assertEqual(host, before)

    def test_ordinary_mesh_client_can_be_classified(self):
        for role in ("client", "none", "unknown", None):
            host = {"mac": self.identity.mac, "mesh_role": role}
            module.enrich_host(host, self.identity)
            self.assertEqual(host["detected_device_type"], "switch")
            self.assertEqual(host["mesh_role"], role)

    def test_mesh_master_preserved(self):
        host = {"mac": self.identity.mac, "mesh_role": "master"}
        before = host.copy()
        module.enrich_host(host, self.identity)
        self.assertEqual(host, before)

    def test_optional_versions(self):
        self.identity.hardware = "TL-SG1024DE 7.0"
        self.identity.firmware = "1.0.0"
        host = {"mac": self.identity.mac}
        module.enrich_host(host, self.identity)
        self.assertEqual(host["device_hardware_version"], self.identity.hardware)
        self.assertEqual(host["device_firmware_version"], self.identity.firmware)


class TestPersistentIdentity(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.mac = "EC:75:0C:C2:68:F7"
        self.identity = SimpleNamespace(mac=self.mac.lower(), model="TL-SG1024DE",
                                        hardware="7.0", firmware="1.0.0")
        self.comp = path.parents[1]
        # Exercise the actual coordinator enrichment block without importing HA.
        tree = ast.parse((self.comp / "coordinator.py").read_text())
        method = next(node for node in ast.walk(tree) if isinstance(node, ast.AsyncFunctionDef)
                      and node.name == "_async_collect_data")
        loop = next(node for node in ast.walk(method) if isinstance(node, ast.For)
                    and any(isinstance(stmt, ast.Assign)
                            and any(isinstance(t, ast.Name) and t.id == "observed_identity"
                                    for t in stmt.targets) for stmt in node.body))
        start = next(i for i, stmt in enumerate(loop.body) if isinstance(stmt, ast.Assign)
                     and isinstance(stmt.targets[0], ast.Name) and stmt.targets[0].id == "identity")
        stop = next(i for i, stmt in enumerate(loop.body[start:], start) if isinstance(stmt, ast.If)
                    and isinstance(stmt.test, ast.Name) and stmt.test.id == "identification")
        self.block = compile(ast.Module(body=loop.body[start:stop+1], type_ignores=[]),
                             "<coordinator identity enrichment>", "exec")
        save = next(stmt for stmt in method.body if isinstance(stmt, ast.If)
                    and isinstance(stmt.test, ast.Name) and stmt.test.id == "registry_projection_changed")
        func = ast.parse("async def persist(self, registry_projection_changed): pass").body[0]
        func.body = [save]
        scope = {}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[func], type_ignores=[])),
                     "<coordinator identity persistence>", "exec"), scope)
        self.persist = scope["persist"]

        classifier_path = self.comp / "device_classifier.py"
        spec = importlib.util.spec_from_file_location("tplink_classifier_test", classifier_path)
        classifier = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(classifier)
        self.classify = classifier.classify_device

        storage = ast.parse((self.comp / "identification_store.py").read_text())
        assignments = [node for node in storage.body if isinstance(node, ast.Assign)
                       and any(isinstance(t, ast.Name) and t.id in {"MAC_PATTERN", "ALLOWED_FIELDS"}
                               for t in node.targets)]
        klass = next(node for node in storage.body if isinstance(node, ast.ClassDef))
        sanitizer = next(node for node in klass.body if isinstance(node, ast.FunctionDef)
                         and node.name == "_sanitize")
        sanitizer.decorator_list = []
        ns = {"Any": Any, "re": re}
        exec(compile(ast.Module(body=[*assignments, sanitizer], type_ignores=[]),
                     "<identity store sanitizer>", "exec"), ns)
        self.sanitize = ns["_sanitize"]

    def coordinator(self, saved=None, identity=None):
        store = SimpleNamespace(devices=saved or {})
        coordinator = SimpleNamespace(
            device_identifications=self.sanitize(store.devices),
            _tplink_identities={self.mac: identity} if identity else {},
            _update_identified_device_registry=Mock(),
        )

        async def persist():
            store.devices = self.sanitize(coordinator.device_identifications)
        coordinator._async_save_identifications = AsyncMock(side_effect=persist)
        return coordinator, store

    async def project(self, coordinator, **host_fields):
        host = {"mac": self.mac, "ip_address": "192.0.2.49", **host_fields}
        scope = {"self": coordinator, "mac": self.mac, "host": host,
                 "enrich_tplink_host": module.enrich_host, "registry_projection_changed": False}
        exec(self.block, scope)
        await self.persist(coordinator, scope["registry_projection_changed"])
        host.update(self.classify(host))
        return host

    async def test_first_discovery_survives_restart_without_network_reply(self):
        coordinator, store = self.coordinator(identity=self.identity)
        host = await self.project(coordinator)
        self.assertEqual(host["device_type"], "switch")
        coordinator._async_save_identifications.assert_awaited_once()
        self.assertEqual(store.devices[self.mac]["device_model"], "TL-SG1024DE")
        self.assertEqual(store.devices[self.mac]["device_hardware_version"], "7.0")
        self.assertEqual(store.devices[self.mac]["device_firmware_version"], "1.0.0")

        restarted, _ = self.coordinator(saved=store.devices)
        host = await self.project(restarted, ip_address="192.0.2.99")
        self.assertEqual(host["device_type"], "switch")
        self.assertEqual(host["device_type_source"], "tplink_easy_smart_discovery")
        self.assertEqual(host["ip_address"], "192.0.2.99")
        self.assertEqual(host["device_firmware_version"], "1.0.0")
        restarted._async_save_identifications.assert_not_awaited()

    async def test_refresh_updates_changed_versions_and_does_not_repeat_writes(self):
        coordinator, store = self.coordinator(identity=self.identity)
        await self.project(coordinator)
        coordinator._async_save_identifications.reset_mock()
        await self.project(coordinator)
        coordinator._async_save_identifications.assert_not_awaited()

        self.identity.firmware = "1.0.1"
        self.identity.hardware = None
        await self.project(coordinator)
        self.assertEqual(store.devices[self.mac]["device_firmware_version"], "1.0.1")
        self.assertEqual(store.devices[self.mac]["device_hardware_version"], "7.0")
        coordinator._async_save_identifications.assert_awaited_once()

    async def test_stronger_identity_and_avm_mesh_role_preserved(self):
        strong = {"detected_device_type": "switch", "detected_device_type_source": "snmp_sys_object_id",
                  "device_model": "Verified SNMP model"}
        coordinator, store = self.coordinator(saved={self.mac: strong}, identity=self.identity)
        result = await self.project(coordinator)
        self.assertEqual(result["device_model"], "Verified SNMP model")
        self.assertEqual(result["device_type_source"], "snmp_sys_object_id")
        coordinator._async_save_identifications.assert_not_awaited()

        coordinator, store = self.coordinator(identity=self.identity)
        await self.project(coordinator)
        restarted, _ = self.coordinator(saved=store.devices)
        result = await self.project(restarted, mesh_role="master")
        self.assertEqual(result["device_type"], "router")
        self.assertEqual(result["device_type_source"], "avm_mesh_role")

    async def test_registry_markers_alone_do_not_block_verified_identity(self):
        markers = {"registry_identity_projected_model": "old registry model"}
        coordinator, store = self.coordinator(saved={self.mac: markers}, identity=self.identity)
        result = await self.project(coordinator)
        self.assertEqual(result["device_type"], "switch")
        self.assertEqual(store.devices[self.mac]["registry_identity_projected_model"], "old registry model")

    async def test_partial_snmp_metadata_cannot_be_overwritten_by_easy_smart(self):
        coordinator, store = self.coordinator(identity=self.identity)
        await self.project(coordinator)
        spec = importlib.util.spec_from_file_location("tplink_snmp_merge_test",
                  self.comp / "discovery/standard_identity.py")
        snmp = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(snmp)
        previous = store.devices[self.mac]
        identified = snmp.merge_snmp_identity(previous, {"device_model": "Verified SNMP model"})
        restarted, _ = self.coordinator(saved={self.mac: identified}, identity=self.identity)
        result = await self.project(restarted)
        self.assertEqual(result["device_model"], "Verified SNMP model")
        self.assertEqual(result["device_type_source"], "tplink_easy_smart_discovery")
        restarted._async_save_identifications.assert_not_awaited()
        self.identity.firmware = "1.1.0"
        result = await self.project(restarted)
        self.assertEqual(result["device_model"], "Verified SNMP model")
        self.assertEqual(result["device_firmware_version"], "1.1.0")
        restarted._async_save_identifications.assert_awaited_once()
