import ast
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest

spec = importlib.util.spec_from_file_location("ha_registry", Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight/discovery/ha_registry.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class RegistryTests(unittest.TestCase):
    def device(self, entries):
        return SimpleNamespace(config_entries=entries, identifiers=set(),
            connections={("mac", "AA:BB:CC:DD:EE:FF")}, model="Test")
    def test_external(self):
        result = module.registry_observations([self.device({"a"})], {"a":"brother"})
        self.assertEqual(result["aabbccddeeff"]["status"], "external_registry")
    def test_shared(self):
        result = module.registry_observations([self.device({"a","b"})], {"a":"brother","b":module.DOMAIN})
        self.assertEqual(result["aabbccddeeff"]["status"], "shared_registry")
    def test_own(self):
        self.assertEqual(module.registry_observations([self.device({"b"})], {"b":module.DOMAIN}), {})
    def test_ambiguous(self):
        result = module.registry_observations([self.device({"a"}),self.device({"b"})], {"a":"brother","b":module.DOMAIN})
        self.assertEqual(result["aabbccddeeff"]["status"], "ambiguous")
        self.assertEqual(len(result["aabbccddeeff"]["candidates"]), 2)
        self.assertEqual(result["aabbccddeeff"]["candidates"][0]["integrations"], ["brother"])


class RegistrySoftwareTests(unittest.TestCase):
    identity = {"device_manufacturer": "Brother", "device_model": "HL-3040CN series",
                "device_serial_number": "TEST-SERIAL-001"}

    def candidate(self, domain="brother", version="1.18", **metadata):
        return {"integrations": [domain], "own_registry": False, "metadata": {
            "manufacturer": "Brother", "model": "HL-3040CN",
            "serial_number": "TEST-SERIAL-001", "sw_version": version, **metadata}}

    def resolve(self, *candidates):
        return module.resolve_registry_software(
            {"status": "ambiguous", "candidates": list(candidates)}, self.identity)

    def test_independent_matching_identity_ignores_tracker_and_own(self):
        tracker = self.candidate("fritz", manufacturer="FRITZ!", model="FRITZ!Box Tracked device")
        own = self.candidate(module.DOMAIN, version="1.08")
        own["own_registry"] = True
        self.assertEqual(self.resolve(self.candidate(), tracker, own),
                         {"registry_software_version": "1.18",
                          "registry_software_integrations": ["brother"]})

    def test_mismatched_serial_or_model_rejected(self):
        self.assertEqual(self.resolve(self.candidate(serial_number="different")), {})
        self.assertEqual(self.resolve(self.candidate(model="Other model")), {})
        self.assertEqual(self.resolve(self.candidate(serial_number="")), {})

    def test_conflict_not_resolved_by_order(self):
        self.assertEqual(self.resolve(self.candidate(), self.candidate("other", "2.00")), {})

    def test_agreement_retains_sources(self):
        self.assertEqual(self.resolve(self.candidate(), self.candidate("other")),
                         {"registry_software_version": "1.18",
                          "registry_software_integrations": ["brother", "other"]})

    def test_shared_record_rejected(self):
        shared = self.candidate()
        shared["own_registry"] = True
        self.assertEqual(self.resolve(shared), {})
        shared["own_registry"] = False
        shared["integrations"].append("other")
        self.assertEqual(self.resolve(shared), {})

    def test_unique_external_record(self):
        observation = {"status": "external_registry", **self.candidate()}
        self.assertEqual(module.resolve_registry_software(observation, self.identity)
                         ["registry_software_version"], "1.18")
        observation["status"] = "shared_registry"
        self.assertEqual(module.resolve_registry_software(observation, self.identity), {})


class RegistryProjectionTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import Mock
        tree = ast.parse((Path(__file__).resolve().parents[1] / "custom_components"
                          / "fritzbox_network_insight" / "coordinator.py").read_text())
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef)
                   and n.name == "FritzBoxDataUpdateCoordinator")
        fn = next(n for n in cls.body if isinstance(n, ast.FunctionDef)
                  and n.name == "_refresh_registry_software")
        self.device = SimpleNamespace(id="own", config_entries={"own-entry"}, sw_version=None)
        self.registry = SimpleNamespace(
            async_get_device=Mock(return_value=self.device),
            async_update_device=Mock(side_effect=self.update_device))
        ns = {"dr": SimpleNamespace(async_get=lambda hass: self.registry),
              "DOMAIN": module.DOMAIN,
              "resolve_registry_software": module.resolve_registry_software}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[])),
                     "<registry projection>", "exec"), ns)
        self.refresh = ns["_refresh_registry_software"]
        self.coordinator = SimpleNamespace(hass=None, entry=SimpleNamespace(entry_id="own-entry"))
        self.identity = dict(RegistrySoftwareTests.identity)
        self.host = {}
        self.observation = {"status": "external_registry",
                            **RegistrySoftwareTests().candidate()}

    def update_device(self, device_id, **changes):
        for key, value in changes.items():
            setattr(self.device, key, value)

    def run_projection(self, observation):
        return self.refresh(self.coordinator, "AA:BB:CC:DD:EE:FF",
                            self.host, self.identity, observation)

    def test_projection_withdrawal_and_repeat(self):
        self.assertTrue(self.run_projection(self.observation))
        self.assertEqual(self.device.sw_version, "1.18")
        self.assertEqual(self.identity["registry_projected_software_version"], "1.18")
        self.assertFalse(self.run_projection(self.observation))
        self.assertEqual(self.registry.async_update_device.call_count, 1)
        self.assertTrue(self.run_projection(None))
        self.assertIsNone(self.device.sw_version)
        self.assertNotIn("registry_projected_software_version", self.identity)
        self.assertNotIn("registry_software_version", self.host)

    def test_shared_record_not_modified(self):
        self.device.config_entries.add("external-entry")
        self.assertFalse(self.run_projection(self.observation))
        self.registry.async_update_device.assert_not_called()

    def test_authoritative_protocol_version_not_overwritten(self):
        self.identity["device_software_version"] = "2.00"
        self.device.sw_version = "2.00"
        self.assertFalse(self.run_projection(self.observation))
        self.assertEqual(self.device.sw_version, "2.00")
        self.registry.async_update_device.assert_not_called()

    def test_withdrawal_does_not_clear_a_different_version(self):
        self.run_projection(self.observation)
        self.device.sw_version = "3.00"
        self.assertTrue(self.run_projection(None))
        self.assertEqual(self.device.sw_version, "3.00")
        self.assertNotIn("registry_projected_software_version", self.identity)


class RegistryIdentityTests(unittest.TestCase):
    def candidate(self, domain="shelly", **metadata):
        return {"integrations": [domain], "own_registry": False, "metadata": {
            "manufacturer": "Shelly", "model": "Shelly Plus Plug S",
            "model_id": "SNPL-00112EU", "sw_version": "1.7.6", "hw_version": "gen2",
            **metadata}}

    def resolve(self, *candidates, authoritative=None):
        return module.resolve_registry_identity(
            {"status": "ambiguous", "candidates": list(candidates)}, authoritative or {})

    def test_shelly_beats_stale_trackers(self):
        values, sources = self.resolve(self.candidate("fritz", manufacturer="FRITZ!", sw_version="1.7.5"),
                                       self.candidate("device_pulse", sw_version="1.7.5"),
                                       self.candidate())
        self.assertEqual(values, {"device_manufacturer": "Shelly", "device_model": "Shelly Plus Plug S",
                                  "device_model_id": "SNPL-00112EU", "device_software_version": "1.7.6",
                                  "device_hardware_version": "gen2"})
        self.assertEqual(sources["device_software_version"]["integrations"], ["shelly"])

    def test_conflicting_core_identity_and_unknown_sources(self):
        self.assertEqual(self.resolve(self.candidate(), self.candidate(model="Different")), ({}, {}))
        self.assertEqual(self.resolve(self.candidate("device_pulse")), ({}, {}))
        self.assertEqual(self.resolve(self.candidate(), authoritative={"device_manufacturer": "Brother"}), ({}, {}))

    def test_shared_and_own_rejected(self):
        candidate = self.candidate()
        candidate["own_registry"] = True
        self.assertEqual(self.resolve(candidate), ({}, {}))
        candidate["own_registry"] = False
        candidate["integrations"].append("fritz")
        self.assertEqual(self.resolve(candidate), ({}, {}))

    def test_conflicting_software_omitted_and_protocol_preferred(self):
        values, _ = self.resolve(self.candidate(), self.candidate(sw_version="1.7.5"))
        self.assertNotIn("device_software_version", values)
        values, _ = self.resolve(self.candidate(), authoritative={"device_firmware_version": "2.0"})
        self.assertNotIn("device_software_version", values)

    def test_projection_update_and_withdrawal(self):
        device = SimpleNamespace(manufacturer="Espressif Inc.", sw_version=None)
        values, _ = self.resolve(self.candidate())
        changes, markers = module.registry_projection_changes(device, {}, values, {}, "Espressif Inc.")
        self.assertEqual(changes["manufacturer"], "Shelly")
        self.assertEqual(changes["sw_version"], "1.7.6")
        for key, value in changes.items():
            setattr(device, key, value)
        self.assertEqual(module.registry_projection_changes(device, markers, values, {})[0], {})
        newer, _ = self.resolve(self.candidate(sw_version="1.8.0"))
        changes, markers = module.registry_projection_changes(device, markers, newer, {})
        self.assertEqual(changes, {"sw_version": "1.8.0"})
        device.sw_version = "1.8.0"
        changes, markers = module.registry_projection_changes(device, markers, {}, {}, "Espressif Inc.")
        self.assertEqual(changes["manufacturer"], "Espressif Inc.")
        self.assertIsNone(changes["sw_version"])
        self.assertEqual(markers, {})

    def test_withdrawal_preserves_different_value(self):
        device = SimpleNamespace(manufacturer="Other")
        changes, markers = module.registry_projection_changes(
            device, {"registry_identity_projected_manufacturer": "Shelly"}, {}, {})
        self.assertEqual(changes, {})
        self.assertEqual(markers, {})


class RegistryHostNameTests(unittest.TestCase):
    mac = "AA:BB:CC:DD:EE:FF"

    def setUp(self):
        from unittest.mock import Mock
        tree = ast.parse((Path(__file__).resolve().parents[1] / "custom_components"
                          / "fritzbox_network_insight" / "coordinator.py").read_text())
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef)
                   and n.name == "FritzBoxDataUpdateCoordinator")
        fn = next(n for n in cls.body if isinstance(n, ast.FunctionDef)
                  and n.name == "_refresh_host_registry_names")
        self.assertTrue(any(isinstance(node, ast.Call)
                            and isinstance(node.func, ast.Attribute)
                            and node.func.attr == "_refresh_host_registry_names"
                            for method in cls.body if method is not fn
                            for node in ast.walk(method)))
        self.device = SimpleNamespace(id="own", config_entries={"own-entry"},
                                      name="old-name", name_by_user=None)
        self.registry = SimpleNamespace(
            async_get_device=Mock(return_value=self.device),
            async_update_device=Mock(side_effect=self.update_device))
        self.router_mac = Mock(return_value=None)
        ns = {"dr": SimpleNamespace(async_get=lambda hass: self.registry),
              "DOMAIN": module.DOMAIN, "normalize_mac": module.normalize_mac,
              "router_mac": self.router_mac}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[])),
                     "<registry host name>", "exec"), ns)
        self.refresh = ns["_refresh_host_registry_names"]
        self.coordinator = SimpleNamespace(hass=None, entry=SimpleNamespace(
            entry_id="own-entry", data={"host": "192.0.2.1"}))
        self.host = {"name": "new-name", "ip_address": "192.0.2.23"}

    def update_device(self, device_id, **changes):
        for key, value in changes.items():
            setattr(self.device, key, value)

    def run_refresh(self):
        self.refresh(self.coordinator, {self.mac: self.host})

    def test_rename_preserves_registry_identity_and_is_idempotent(self):
        self.run_refresh()
        self.registry.async_get_device.assert_called_with(
            identifiers={(module.DOMAIN, self.mac)})
        self.registry.async_update_device.assert_called_once_with("own", name="new-name")
        self.assertEqual(self.device.id, "own")
        self.assertEqual(self.device.name, "new-name")
        self.run_refresh()
        self.registry.async_update_device.assert_called_once()

    def test_manual_name_is_preserved(self):
        self.device.name_by_user = "My custom name"
        self.run_refresh()
        self.registry.async_update_device.assert_not_called()

    def test_shared_or_foreign_registry_is_not_modified(self):
        for entries in ({"own-entry", "external"}, {"external"}):
            self.device.config_entries = entries
            self.run_refresh()
        self.registry.async_update_device.assert_not_called()

    def test_missing_registry_is_not_created(self):
        self.registry.async_get_device.return_value = None
        self.run_refresh()
        self.registry.async_update_device.assert_not_called()

    def test_missing_or_fallback_names_do_not_replace_existing_name(self):
        for name in (None, "", "  ", self.mac, "aabbccddeeff", "192.0.2.23"):
            self.host["name"] = name
            self.run_refresh()
        self.registry.async_update_device.assert_not_called()

    def test_configured_router_model_name_is_preserved(self):
        self.host["ip_address"] = "192.0.2.1"
        self.run_refresh()
        self.host["ip_address"] = "192.0.2.2"
        self.router_mac.return_value = self.mac
        self.run_refresh()
        self.registry.async_update_device.assert_not_called()
