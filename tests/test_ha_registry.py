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


    def test_issue_139_three_part_identifier_does_not_abort_scan(self):
        reported = self.device({"a"})
        reported.identifiers = {("foreign", "device", "extra")}
        other = self.device({"a"})
        other.connections = {("mac", "11:22:33:44:55:66")}
        observations = module.registry_observations([reported, other], {"a": "brother"})
        self.assertEqual(set(observations), {"aabbccddeeff", "112233445566"})
        self.assertEqual(observations["aabbccddeeff"]["status"], "external_registry")

    def test_nonstandard_own_identifier_still_blocks_independent_evidence(self):
        device = self.device({"a"})
        device.identifiers = {(module.DOMAIN, "device", "extra")}
        result = module.registry_observations([device], {"a": "brother"})
        self.assertEqual(result["aabbccddeeff"]["status"], "shared_registry")
        self.assertEqual(module.resolve_registry_identity(result["aabbccddeeff"], {}), ({}, {}))

    def test_nonstandard_connections_are_not_mac_evidence(self):
        device = self.device({"a"})
        device.connections.update({
            ("mac", "11:22:33:44:55:66", "extra"),
            ("mac",), "xx", ("mac", None), ("mac", 123456789012),
        })
        result = module.registry_observations([device], {"a": "brother"})
        self.assertEqual(set(result), {"aabbccddeeff"})

    def test_child_without_connections_does_not_abort_scan(self):
        child = SimpleNamespace(config_entry_id="a", identifiers={("brother", "child")},
                                parent_device_id="parent")
        result = module.registry_observations([child, self.device({"a"})], {"a": "brother"})
        self.assertEqual(set(result), {"aabbccddeeff"})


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
              "device_entry_ids": module.device_entry_ids, "own_device": module.own_device,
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
              "device_entry_ids": module.device_entry_ids, "own_device": module.own_device,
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


class MerossRegistryIdentityTests(unittest.TestCase):
    def candidate(self, **metadata):
        return {"integrations": ["meross_lan"], "own_registry": False,
                "metadata": {"manufacturer": "Meross", "model": "MSS310",
                             "hw_version": "2.0.0", "sw_version": "2.1.0", **metadata}}

    def resolve(self, *candidates, authoritative=None):
        return module.resolve_registry_identity(
            {"status": "ambiguous", "candidates": list(candidates)}, authoritative or {})

    def test_meross_registry_metadata_is_matched_by_network_mac(self):
        candidate = self.candidate()
        device = SimpleNamespace(config_entries={"meross-entry"},
                                 identifiers={("meross_lan", "test-device")},
                                 connections={("mac", "AA:BB:CC:DD:EE:FF")},
                                 **candidate["metadata"])
        tracker = SimpleNamespace(config_entries={"fritz-entry"}, identifiers=set(),
                                  connections={("mac", "aa-bb-cc-dd-ee-ff")},
                                  manufacturer="FRITZ!", model="FRITZ!Box Tracked device",
                                  sw_version="old")
        child = SimpleNamespace(config_entries={"meross-entry"},
                                identifiers={("meross_lan", "test-child")}, connections=set(),
                                manufacturer="Meross", model="Unrelated child")
        observation = module.registry_observations(
            [device, tracker, child], {"meross-entry": "meross_lan", "fritz-entry": "fritz"})
        self.assertEqual(set(observation), {"aabbccddeeff"})
        values, sources = module.resolve_registry_identity(observation["aabbccddeeff"], {})
        self.assertEqual(values, {"device_manufacturer": "Meross", "device_model": "MSS310",
                                  "device_hardware_version": "2.0.0",
                                  "device_software_version": "2.1.0"})
        self.assertEqual(set(sources), set(values))
        self.assertTrue(all(source == {"source": "ha_registry", "integrations": ["meross_lan"]}
                            for source in sources.values()))

    def test_single_external_record_and_missing_optional_fields(self):
        record = {"status": "external_registry", **self.candidate(hw_version=None, sw_version="")}
        values, sources = module.resolve_registry_identity(record, {})
        self.assertEqual(values, {"device_manufacturer": "Meross", "device_model": "MSS310"})
        self.assertNotIn("device_model_id", values)
        self.assertNotIn("device_serial_number", values)
        self.assertEqual(set(sources), set(values))

    def test_shared_own_and_unverified_domains_are_not_trusted(self):
        own = {**self.candidate(), "own_registry": True}
        shared = {**self.candidate(), "integrations": ["meross_lan", "fritz"]}
        cloud = {**self.candidate(), "integrations": ["meross_cloud"]}
        self.assertEqual(self.resolve(own, shared, cloud), ({}, {}))
        self.assertEqual(module.resolve_registry_identity(
            {"status": "shared_registry", **self.candidate()}, {}), ({}, {}))

    def test_conflicting_identity_rejected_without_order_dependence(self):
        meross = self.candidate()
        shelly = RegistryIdentityTests().candidate()
        for candidates in ((meross, shelly), (shelly, meross),
                           (meross, self.candidate(model="Other"))):
            self.assertEqual(self.resolve(*candidates), ({}, {}))
        self.assertEqual(self.resolve(meross, authoritative={"device_manufacturer": "Other"}),
                         ({}, {}))

    def test_existing_protocol_metadata_wins_and_firmware_conflict_is_omitted(self):
        values, _ = self.resolve(self.candidate(), authoritative={
            "device_model": "MSS310", "device_firmware_version": "3.0.0"})
        self.assertNotIn("device_model", values)
        self.assertNotIn("device_software_version", values)
        values, sources = self.resolve(self.candidate(), self.candidate(sw_version="2.2.0"))
        self.assertNotIn("device_software_version", values)
        self.assertNotIn("device_software_version", sources)
        self.assertEqual(values["device_model"], "MSS310")

    def test_firmware_updates_and_withdrawal_use_existing_projection_policy(self):
        device = SimpleNamespace(manufacturer="Vendor", model=None, sw_version=None, hw_version=None)
        values, _ = self.resolve(self.candidate())
        changes, markers = module.registry_projection_changes(device, {}, values, {}, "Vendor")
        for field, value in changes.items():
            setattr(device, field, value)
        newer, _ = self.resolve(self.candidate(sw_version="2.2.0"))
        changes, markers = module.registry_projection_changes(device, markers, newer, {})
        self.assertEqual(changes, {"sw_version": "2.2.0"})
        device.sw_version = "2.2.0"
        changes, markers = module.registry_projection_changes(device, markers, {}, {}, "Vendor")
        self.assertEqual(changes, {"manufacturer": "Vendor", "model": None,
                                   "sw_version": None, "hw_version": None})
        self.assertEqual(markers, {})


class CameraRegistryIdentityTests(unittest.TestCase):
    hub_mac = "AA:BB:CC:DD:EE:01"
    camera_mac = "AA:BB:CC:DD:EE:02"
    tapo_mac = "AA:BB:CC:DD:EE:03"

    def device(self, domain, name, mac, **metadata):
        return SimpleNamespace(
            config_entries={domain + "-entry"},
            identifiers={(domain, name)},
            connections={("mac", mac)} if mac else set(),
            **metadata,
        )

    def observations(self, *devices):
        return module.registry_observations(devices, {
            domain + "-entry": domain for domain in
            ("reolink", "tapo_control", "fritz", "shelly", "tplink", "unverified", module.DOMAIN)
        })

    def reolink(self, name="hub", mac=hub_mac, **metadata):
        fields = {"manufacturer": "Reolink", "model": "Home Hub",
                  "model_id": "test-item", "hw_version": "test-hardware",
                  "sw_version": "v1.2.3", "serial_number": "TEST-UID"}
        fields.update(metadata)
        return self.device("reolink", name, mac, **fields)

    def tapo(self, **metadata):
        fields = {"manufacturer": "TP-Link", "model": "C200",
                  "hw_version": "3.0", "sw_version": "1.3.0"}
        fields.update(metadata)
        return self.device("tapo_control", "camera", self.tapo_mac, **fields)

    def resolve(self, observations, mac, authoritative=None):
        return module.resolve_registry_identity(
            observations.get(module.normalize_mac(mac)), authoritative or {})

    def test_reolink_hub_and_camera_with_distinct_macs(self):
        hub = self.reolink()
        camera = self.reolink("camera", self.camera_mac, model="RLC-810A",
                              model_id="camera-item", serial_number="CAMERA-UID")
        observations = self.observations(hub, camera)
        values, sources = self.resolve(observations, self.hub_mac)
        self.assertEqual(values["device_model"], "Home Hub")
        self.assertEqual(values["device_serial_number"], "TEST-UID")
        self.assertEqual(values["device_model_id"], "test-item")
        self.assertEqual(values["device_hardware_version"], "test-hardware")
        self.assertEqual(values["device_software_version"], "v1.2.3")
        self.assertEqual(values["device_manufacturer"], "Reolink")
        self.assertTrue(all(s == {"source": "ha_registry", "integrations": ["reolink"]}
                            for s in sources.values()))
        camera_values, _ = self.resolve(observations, self.camera_mac)
        self.assertEqual(camera_values["device_model"], "RLC-810A")
        self.assertEqual(camera_values["device_serial_number"], "CAMERA-UID")

    def test_child_without_network_mac_does_not_inherit_hub_identity(self):
        child = self.reolink("camera-channel", None, model="Camera",
                             serial_number="CHILD-UID")
        child.via_device_id = "hub"
        child.connections = {("bluetooth", self.camera_mac)}
        observations = self.observations(self.reolink(), child)
        self.assertEqual(set(observations), {module.normalize_mac(self.hub_mac)})
        self.assertEqual(self.resolve(observations, self.camera_mac), ({}, {}))
        self.assertEqual(self.resolve(observations, self.hub_mac)[0]["device_model"],
                         "Home Hub")

    def test_conflicting_hub_and_camera_mac_is_rejected(self):
        hub = self.reolink()
        child = self.reolink("camera-channel", self.hub_mac, model="Camera",
                             serial_number="CHILD-UID")
        for devices in ((hub, child), (child, hub)):
            self.assertEqual(self.resolve(self.observations(*devices), self.hub_mac), ({}, {}))

    def test_tapo_metadata_and_provenance_without_invented_fields(self):
        camera = self.tapo()
        tracker = self.device("fritz", "tracker", self.tapo_mac.lower().replace(":", "-"),
                              manufacturer="FRITZ!", model="Tracked device")
        values, sources = self.resolve(self.observations(camera, tracker), self.tapo_mac)
        self.assertEqual(values, {"device_manufacturer": "TP-Link", "device_model": "C200",
                                  "device_hardware_version": "3.0",
                                  "device_software_version": "1.3.0"})
        self.assertEqual(set(sources), set(values))
        self.assertTrue(all(s == {"source": "ha_registry", "integrations": ["tapo_control"]}
                            for s in sources.values()))

    def test_camera_sources_do_not_override_authoritative_protocol_metadata(self):
        observations = self.observations(self.tapo())
        values, sources = self.resolve(observations, self.tapo_mac, {
            "device_model": "C200", "device_firmware_version": "2.0"})
        self.assertNotIn("device_model", values)
        self.assertNotIn("device_software_version", values)
        self.assertNotIn("device_software_version", sources)
        self.assertEqual(self.resolve(observations, self.tapo_mac, {
            "device_model": "different"}), ({}, {}))

    def test_shared_camera_records_and_unapproved_domain_rejected(self):
        for camera in (self.reolink(), self.tapo()):
            mac = next(iter(camera.connections))[1]
            camera.config_entries.add(module.DOMAIN + "-entry")
            self.assertEqual(self.resolve(self.observations(camera), mac), ({}, {}))
        other = self.device("unverified", "device", self.tapo_mac,
                            manufacturer="TP-Link", model="C200")
        self.assertEqual(self.resolve(self.observations(other), self.tapo_mac), ({}, {}))

    def test_conflicting_tapo_and_reolink_records_rejected(self):
        camera = self.tapo()
        other = self.reolink("other-camera", self.tapo_mac)
        self.assertEqual(self.resolve(self.observations(camera, other), self.tapo_mac), ({}, {}))

    def test_camera_firmware_conflict_and_missing_optional_fields(self):
        first = self.tapo(hw_version=None)
        second = self.tapo(sw_version="1.4.0", hw_version=None)
        values, sources = self.resolve(self.observations(first, second), self.tapo_mac)
        self.assertEqual(values, {"device_manufacturer": "TP-Link", "device_model": "C200"})
        self.assertEqual(set(sources), set(values))


class OfficialTPLinkRegistryIdentityTests(unittest.TestCase):
    hub_mac = CameraRegistryIdentityTests.hub_mac
    camera_mac = CameraRegistryIdentityTests.camera_mac
    tapo_mac = CameraRegistryIdentityTests.tapo_mac
    device = CameraRegistryIdentityTests.device
    observations = CameraRegistryIdentityTests.observations
    tapo = CameraRegistryIdentityTests.tapo
    resolve = CameraRegistryIdentityTests.resolve

    def tplink(self, name="plug", mac=CameraRegistryIdentityTests.tapo_mac, **metadata):
        fields = {"manufacturer": "TP-Link", "model": "P110",
                  "hw_version": "1.0", "sw_version": "1.2.3"}
        fields.update(metadata)
        return self.device("tplink", name, mac, **fields)

    def test_tplink_metadata_and_provenance(self):
        plug = self.tplink()
        values, sources = self.resolve(self.observations(plug), self.tapo_mac)
        self.assertEqual(values, {"device_manufacturer": "TP-Link", "device_model": "P110",
                                  "device_hardware_version": "1.0",
                                  "device_software_version": "1.2.3"})
        self.assertEqual(set(sources), set(values))
        self.assertTrue(all(source == {"source": "ha_registry", "integrations": ["tplink"]}
                            for source in sources.values()))

    def test_tplink_hub_child_without_network_mac_is_not_assigned(self):
        hub = self.tplink("hub", self.hub_mac, model="H100")
        child = self.tplink("child", None, model="T100")
        child.via_device_id = "hub"
        observations = self.observations(hub, child)
        self.assertEqual(set(observations), {module.normalize_mac(self.hub_mac)})
        self.assertEqual(self.resolve(observations, self.camera_mac), ({}, {}))
        self.assertEqual(self.resolve(observations, self.hub_mac)[0]["device_model"], "H100")

    def test_independent_tplink_and_tapo_agreement_retains_both_sources(self):
        camera = self.tapo()
        other = self.tplink(model="C200", hw_version="3.0", sw_version="1.3.0")
        values, sources = self.resolve(self.observations(camera, other), self.tapo_mac)
        self.assertEqual(values["device_model"], "C200")
        self.assertEqual(values["device_software_version"], "1.3.0")
        self.assertTrue(all(source["integrations"] == ["tapo_control", "tplink"]
                            for source in sources.values()))

    def test_conflicting_tplink_and_tapo_models_are_rejected(self):
        camera = self.tapo()
        other = self.tplink()
        for devices in ((camera, other), (other, camera)):
            self.assertEqual(self.resolve(self.observations(*devices), self.tapo_mac), ({}, {}))

    def test_shared_tplink_tapo_record_is_not_independent(self):
        device = self.tplink(model="C200")
        device.config_entries.add("tapo_control-entry")
        self.assertEqual(self.resolve(self.observations(device), self.tapo_mac), ({}, {}))

    def test_tplink_firmware_conflict_and_authoritative_metadata(self):
        camera = self.tapo()
        other = self.tplink(model="C200", hw_version="3.0", sw_version="2.0")
        values, sources = self.resolve(self.observations(camera, other), self.tapo_mac)
        self.assertEqual(values["device_model"], "C200")
        self.assertNotIn("device_software_version", values)
        self.assertNotIn("device_software_version", sources)
        values, _ = self.resolve(self.observations(other), self.tapo_mac,
                                 {"device_firmware_version": "3.0"})
        self.assertNotIn("device_software_version", values)


class AdditionalNetworkRegistryIdentityTests(unittest.TestCase):
    mac = "AA:BB:CC:DD:EE:04"
    fixtures = {
        "synology_dsm": {"manufacturer": "Synology", "model": "DS920+",
                         "sw_version": "7.2.2"},
        "hue": {"manufacturer": "Signify", "model_id": "BSB002",
                "sw_version": "1968096020"},
        "brother": {"manufacturer": "Brother", "model_id": "HL-3040CN",
                    "serial_number": "TEST-SERIAL", "sw_version": "1.18"},
        "sonos": {"manufacturer": "Sonos", "model": "One",
                  "model_id": "S13", "sw_version": "test-version"},
        "esphome": {"manufacturer": "Example project", "model": "Network node",
                    "sw_version": "2026.11.0"},
        "wled": {"manufacturer": "WLED", "model": "FOSS",
                 "hw_version": "esp32", "sw_version": "0.15.0"},
        "androidtv_remote": {"manufacturer": "Example TV", "model": "TV"},
        "samsungtv": {"manufacturer": "Samsung", "model_id": "TEST-TV"},
    }

    def device(self, domain, mac=None, **metadata):
        return SimpleNamespace(
            config_entries={domain + "-entry"},
            identifiers={(domain, "test-identifier")},
            connections={("mac", mac)} if mac else set(),
            **metadata,
        )

    def resolve(self, devices, authoritative=None):
        domains = {entry: entry.removesuffix("-entry")
                   for device in devices for entry in device.config_entries}
        observations = module.registry_observations(devices, domains)
        return module.resolve_registry_identity(
            observations.get(module.normalize_mac(self.mac)), authoritative or {})

    def test_all_eight_sources_supply_only_their_actual_fields(self):
        for domain, metadata in self.fixtures.items():
            with self.subTest(domain=domain):
                values, sources = self.resolve([self.device(domain, self.mac, **metadata)])
                expected = {module.IDENTITY_FIELDS[field]: value
                            for field, value in metadata.items()}
                self.assertEqual(values, expected)
                self.assertEqual(set(sources), set(expected))
                self.assertTrue(all(source == {"source": "ha_registry",
                                               "integrations": [domain]}
                                    for source in sources.values()))

    def test_network_mac_required_for_every_source(self):
        for domain, metadata in self.fixtures.items():
            with self.subTest(domain=domain):
                device = self.device(domain, **metadata)
                device.via_device_id = "hub"
                device.connections = {("bluetooth", self.mac)}
                self.assertEqual(self.resolve([device]), ({}, {}))
                device.connections = {("mac", "AA:BB:CC:DD:EE:05")}
                self.assertEqual(self.resolve([device]), ({}, {}))

    def test_synology_multiple_reported_macs_do_not_merge_hosts(self):
        nas = self.device("synology_dsm", self.mac, **self.fixtures["synology_dsm"])
        second_mac = "AA:BB:CC:DD:EE:05"
        nas.connections.add(("mac", second_mac))
        observations = module.registry_observations([nas], {"synology_dsm-entry": "synology_dsm"})
        self.assertEqual(set(observations), {module.normalize_mac(self.mac),
                                             module.normalize_mac(second_mac)})
        for observation in observations.values():
            values, _ = module.resolve_registry_identity(observation, {})
            self.assertEqual(values["device_model"], "DS920+")

    def test_hue_bridge_does_not_inherit_zigbee_child_identity(self):
        bridge = self.device("hue", self.mac, **self.fixtures["hue"])
        bulb = self.device("hue", manufacturer="Signify", model="Zigbee lamp")
        bulb.connections = {("zigbee", self.mac)}
        bulb.via_device_id = "bridge"
        values, _ = self.resolve([bridge, bulb])
        self.assertEqual(values["device_model_id"], "BSB002")
        self.assertNotIn("device_model", values)

    def test_model_id_only_source_requires_manufacturer_and_real_id(self):
        for metadata in ({"model_id": "BSB002"},
                         {"manufacturer": "Signify", "model_id": "unknown"},
                         {"manufacturer": "Signify", "model_id": ""},
                         {"manufacturer": "Signify", "sw_version": "1.0"}):
            self.assertEqual(self.resolve([self.device("hue", self.mac, **metadata)]),
                             ({}, {}))

    def test_brother_model_id_corroborates_existing_protocol_model(self):
        printer = self.device("brother", self.mac, **self.fixtures["brother"])
        values, sources = self.resolve([printer], {
            "device_manufacturer": "Brother", "device_model": "HL-3040CN series",
            "device_serial_number": "TEST-SERIAL",
        })
        self.assertEqual(values, {"device_model_id": "HL-3040CN",
                                  "device_software_version": "1.18"})
        self.assertEqual(sources["device_software_version"]["integrations"], ["brother"])
        self.assertEqual(self.resolve([printer], {
            "device_manufacturer": "Brother", "device_model": "Different model",
        }), ({}, {}))

    def test_matching_explicit_model_id_allows_different_model_name(self):
        bridge = self.device("hue", self.mac, **self.fixtures["hue"])
        values, _ = self.resolve([bridge], {
            "device_manufacturer": "Signify", "device_model": "Hue Bridge",
            "device_model_id": "BSB002",
        })
        self.assertEqual(values, {"device_software_version": "1968096020"})

    def test_disagreeing_model_ids_are_rejected(self):
        bridge = self.device("hue", self.mac, **self.fixtures["hue"])
        other = self.device("hue", self.mac, manufacturer="Signify", model_id="OTHER")
        self.assertEqual(self.resolve([bridge, other]), ({}, {}))
        self.assertEqual(self.resolve([bridge], {"device_model_id": "OTHER"}), ({}, {}))

    def test_model_id_and_model_name_without_corroboration_are_not_combined(self):
        tv = self.device("samsungtv", self.mac, **self.fixtures["samsungtv"])
        remote = self.device("androidtv_remote", self.mac, manufacturer="Samsung",
                             model="Different model")
        self.assertEqual(self.resolve([tv, remote]), ({}, {}))
        remote.model = "TEST-TV"
        values, _ = self.resolve([tv, remote])
        self.assertEqual(values["device_model_id"], "TEST-TV")
        self.assertEqual(values["device_model"], "TEST-TV")

    def test_shared_registry_records_remain_untrusted(self):
        for domain, metadata in self.fixtures.items():
            with self.subTest(domain=domain):
                device = self.device(domain, self.mac, **metadata)
                device.config_entries.add(module.DOMAIN + "-entry")
                self.assertEqual(self.resolve([device]), ({}, {}))


class VacuumXiaomiRegistryIdentityTests(unittest.TestCase):
    mac = "AA:BB:CC:DD:EE:06"
    fixtures = {
        "dreame_vacuum": {"manufacturer": "Dreame", "model": "dreame.vacuum.test",
                          "serial_number": "TEST-DREAME", "sw_version": "4.3.9",
                          "hw_version": "test-hardware"},
        "roborock": {"manufacturer": "Roborock", "model": "roborock.vacuum.test",
                     "model_id": "roborock.vacuum.test", "serial_number": "TEST-ROBOROCK",
                     "sw_version": "3.2.1"},
        "xiaomi_miot": {"manufacturer": "example", "model": "example.device.test",
                        "sw_version": "2.1.8"},
    }

    def device(self, domain, mac=None, **overrides):
        return SimpleNamespace(
            config_entries={domain + "-entry"},
            identifiers={(domain, "test-identifier")},
            connections={("mac", mac)} if mac else set(),
            name="same-name", **{**self.fixtures[domain], **overrides},
        )

    def observe(self, *devices):
        domains = {entry: entry.removesuffix("-entry")
                   for device in devices for entry in device.config_entries}
        return module.registry_observations(devices, domains).get(
            module.normalize_mac(self.mac))

    def resolve(self, *devices, authoritative=None):
        return module.resolve_registry_identity(self.observe(*devices), authoritative or {})

    def test_all_three_domains_and_exact_field_provenance(self):
        for domain, metadata in self.fixtures.items():
            with self.subTest(domain=domain):
                values, sources = self.resolve(self.device(domain, self.mac))
                expected = {module.IDENTITY_FIELDS[key]: value
                            for key, value in metadata.items()}
                self.assertEqual(values, expected)
                self.assertEqual(set(sources), set(expected))
                self.assertTrue(all(source == {"source": "ha_registry",
                                               "integrations": [domain]}
                                    for source in sources.values()))

    def test_matching_network_mac_required(self):
        for domain in self.fixtures:
            with self.subTest(domain=domain):
                device = self.device(domain)
                device.identifiers = {(domain, self.mac)}
                device.connections = {("bluetooth", self.mac)}
                self.assertEqual(self.resolve(device), ({}, {}))
                device.connections = {("mac", "AA:BB:CC:DD:EE:07")}
                self.assertEqual(self.resolve(device), ({}, {}))
                device.connections = {("mac", "invalid")}
                self.assertEqual(self.resolve(device), ({}, {}))

    def test_dreame_linux_hardware_fallback_is_not_hardware_identity(self):
        for fallback in ("Linux", " linux "):
            with self.subTest(fallback=fallback):
                observation = self.observe(self.device("dreame_vacuum", self.mac,
                                                       hw_version=fallback))
                values, sources = module.resolve_registry_identity(observation, {})
                self.assertNotIn("device_hardware_version", values)
                self.assertNotIn("device_hardware_version", sources)
                self.assertEqual(values["device_software_version"], "4.3.9")
                self.assertEqual(observation["metadata"]["hw_version"], fallback)
        values, sources = self.resolve(self.device("dreame_vacuum", self.mac,
                                                    hw_version="test-hardware"))
        self.assertEqual(values["device_hardware_version"], "test-hardware")
        self.assertEqual(sources["device_hardware_version"]["integrations"],
                         ["dreame_vacuum"])

    def test_roborock_dock_without_mac_does_not_supply_identity(self):
        vacuum = self.device("roborock", self.mac)
        dock = self.device("roborock", model="Dock", model_id="Dock")
        dock.identifiers = {("roborock", "test-identifier_dock")}
        values, _ = self.resolve(vacuum, dock)
        self.assertEqual(values["device_model"], self.fixtures["roborock"]["model"])

    def test_xiaomi_composite_versions_are_separated_without_mutating_observation(self):
        for decorated in ("2.1.8@1.0 ☁️", "2.1.8@1.0 🛜",
                          "2.1.8@1.0", "2.1.8@1.0 (local)"):
            with self.subTest(decorated=decorated):
                observation = self.observe(self.device("xiaomi_miot", self.mac,
                                                       sw_version=decorated))
                values, sources = module.resolve_registry_identity(observation, {})
                self.assertEqual(values["device_software_version"], "2.1.8")
                self.assertEqual(values["device_hardware_version"], "1.0")
                self.assertEqual(sources["device_hardware_version"]["integrations"],
                                 ["xiaomi_miot"])
                self.assertEqual(observation["metadata"]["sw_version"], decorated)

    def test_xiaomi_invalid_or_unknown_version_not_invented(self):
        for version in (None, "None@1.0", "unknown", "2.1.8@1.0@2.0",
                        "2.1.8 (unexpected)", "2.1.8@"):
            with self.subTest(version=version):
                values, _ = self.resolve(self.device("xiaomi_miot", self.mac,
                                                     sw_version=version))
                self.assertNotIn("device_software_version", values)
                self.assertNotIn("device_hardware_version", values)
                self.assertIn("device_model", values)
        values, _ = self.resolve(self.device("xiaomi_miot", self.mac,
                                             sw_version="2.1.8@unknown"))
        self.assertEqual(values["device_software_version"], "2.1.8")
        self.assertNotIn("device_hardware_version", values)

    def test_xiaomi_hardware_conflict_and_protocol_precedence(self):
        device = self.device("xiaomi_miot", self.mac, sw_version="2.1.8@1.0",
                             hw_version="2.0")
        values, _ = self.resolve(device)
        self.assertNotIn("device_hardware_version", values)
        values, _ = self.resolve(device, authoritative={"device_firmware_version": "3.0"})
        self.assertNotIn("device_software_version", values)

    def test_xiaomi_proxy_is_not_trusted_even_with_matching_mac(self):
        proxy = self.device("xiaomi_miot", self.mac)
        proxy.via_device_id = "gateway"
        self.assertTrue(self.observe(proxy)["proxied"])
        self.assertEqual(self.resolve(proxy), ({}, {}))
        vacuum = self.device("dreame_vacuum", self.mac)
        values, sources = self.resolve(proxy, vacuum)
        self.assertEqual(values["device_manufacturer"], "Dreame")
        self.assertEqual(sources["device_model"]["integrations"], ["dreame_vacuum"])

    def test_shared_and_conflicting_records_are_rejected(self):
        for domain in self.fixtures:
            with self.subTest(domain=domain):
                device = self.device(domain, self.mac)
                device.config_entries.add(module.DOMAIN + "-entry")
                self.assertEqual(self.resolve(device), ({}, {}))
        dreame = self.device("dreame_vacuum", self.mac)
        roborock = self.device("roborock", self.mac)
        self.assertEqual(self.resolve(dreame, roborock), ({}, {}))
        self.assertEqual(self.resolve(roborock, dreame), ({}, {}))
        self.assertEqual(self.resolve(dreame, authoritative={"device_model": "different"}),
                         ({}, {}))

    def test_xiaomi_legacy_software_resolver_uses_same_field_validation(self):
        device = self.device("xiaomi_miot", self.mac, sw_version="2.1.8@1.0 ☁️",
                             serial_number="TEST")
        identity = {"device_manufacturer": device.manufacturer,
                    "device_model": device.model, "device_serial_number": "TEST"}
        self.assertEqual(module.resolve_registry_software(self.observe(device), identity),
                         {"registry_software_version": "2.1.8",
                          "registry_software_integrations": ["xiaomi_miot"]})
        device.via_device_id = "gateway"
        self.assertEqual(module.resolve_registry_software(self.observe(device), identity), {})


class ExtendedRegistrySourceTests(unittest.TestCase):
    mac = "AA:BB:CC:DD:EE:08"
    fixtures = {
        "xiaomi_miio": {"manufacturer": "Xiaomi", "model": "xiaomi.device.test"},
        "ecovacs": {"manufacturer": "Ecovacs", "model": "Test vacuum",
                    "model_id": "test-class", "serial_number": "TEST-ECOVACS",
                    "sw_version": "1.2.3"},
        "androidtv": {"manufacturer": "Amazon", "model": "TEST-TV (Fire TV)",
                      "sw_version": "test-os-version"},
        "tasmota": {"manufacturer": "Test manufacturer", "model": "Test module",
                     "sw_version": "14.1.0"},
    }

    def device(self, domain, mac=None, **overrides):
        return SimpleNamespace(
            config_entries={domain + "-entry"},
            identifiers={(domain, "test-identifier")},
            connections={("mac", mac)} if mac else set(),
            name="same-name", **{**self.fixtures[domain], **overrides},
        )

    def resolve(self, *devices, authoritative=None):
        domains = {entry: entry.removesuffix("-entry")
                   for device in devices for entry in device.config_entries}
        observations = module.registry_observations(devices, domains)
        return module.resolve_registry_identity(
            observations.get(module.normalize_mac(self.mac)), authoritative or {})

    def test_exact_metadata_and_provenance_for_four_new_sources(self):
        for domain, metadata in self.fixtures.items():
            with self.subTest(domain=domain):
                values, sources = self.resolve(self.device(domain, self.mac))
                expected = {module.IDENTITY_FIELDS[key]: value
                            for key, value in metadata.items()}
                self.assertEqual(values, expected)
                self.assertEqual(set(sources), set(expected))
                self.assertTrue(all(source == {"source": "ha_registry",
                                               "integrations": [domain]}
                                    for source in sources.values()))

    def test_network_mac_required_not_name_identifier_or_bluetooth(self):
        for domain in self.fixtures:
            with self.subTest(domain=domain):
                device = self.device(domain)
                device.identifiers = {(domain, self.mac)}
                for connections in (set(), {("bluetooth", self.mac)},
                                    {("mac", "AA:BB:CC:DD:EE:09")},
                                    {("mac", "invalid")}):
                    device.connections = connections
                    self.assertEqual(self.resolve(device), ({}, {}))
                device.connections = {("mac", "aa-bb-cc-dd-ee-08")}
                self.assertIn("device_model", self.resolve(device)[0])

    def test_xiaomi_miio_gateway_child_without_network_mac_is_ignored(self):
        gateway = self.device("xiaomi_miio", self.mac)
        child = self.device("xiaomi_miio", model="Zigbee child")
        child.via_device_id = "gateway"
        child.connections = {("zigbee", self.mac)}
        values, _ = self.resolve(gateway, child)
        self.assertEqual(values["device_model"], gateway.model)

    def test_ecovacs_model_id_only_and_optional_values(self):
        device = self.device("ecovacs", self.mac, model=None,
                             serial_number=None, sw_version="unknown")
        values, _ = self.resolve(device)
        self.assertEqual(values, {"device_manufacturer": "Ecovacs",
                                  "device_model_id": "test-class"})

    def test_shared_records_and_protocol_conflicts_remain_rejected(self):
        for domain in self.fixtures:
            with self.subTest(domain=domain):
                device = self.device(domain, self.mac)
                device.config_entries.add(module.DOMAIN + "-entry")
                self.assertEqual(self.resolve(device), ({}, {}))
                device.config_entries = {domain + "-entry", "fritz-entry"}
                self.assertEqual(self.resolve(device), ({}, {}))
                device.config_entries = {domain + "-entry"}
                self.assertEqual(self.resolve(device, authoritative={
                    "device_manufacturer": "Different manufacturer"}), ({}, {}))
                values, _ = self.resolve(device, authoritative={
                    "device_firmware_version": "protocol-version"})
                self.assertNotIn("device_software_version", values)

    def test_conflicting_sources_rejected_and_trackers_ignored(self):
        tv = self.device("androidtv", self.mac)
        conflicting = self.device("tasmota", self.mac)
        self.assertEqual(self.resolve(tv, conflicting), ({}, {}))
        self.assertEqual(self.resolve(conflicting, tv), ({}, {}))
        tracker = SimpleNamespace(config_entries={"fritz-entry"}, identifiers=set(),
                                  connections={("mac", self.mac)},
                                  manufacturer="FRITZ!", model="Tracked device")
        values, sources = self.resolve(tv, tracker)
        self.assertEqual(values["device_model"], tv.model)
        self.assertEqual(sources["device_model"]["integrations"], ["androidtv"])

    def test_androidtv_os_version_not_mislabelled_as_firmware(self):
        values, _ = self.resolve(self.device("androidtv", self.mac))
        self.assertEqual(values["device_software_version"], "test-os-version")
        self.assertNotIn("device_firmware_version", values)

    def test_unverified_tuya_and_vesync_still_excluded(self):
        for domain in ("tuya", "localtuya", "tuya_local", "vesync"):
            with self.subTest(domain=domain):
                device = SimpleNamespace(config_entries={domain + "-entry"},
                                         identifiers={(domain, "test-identifier")},
                                         connections={("mac", self.mac)},
                                         manufacturer="Test", model="Test")
                self.assertEqual(self.resolve(device), ({}, {}))


class ModernRegistryOwnershipTests(unittest.TestCase):
    def test_modern_owner_does_not_read_deprecated_property(self):
        class Device:
            config_entry_id = "brother"
            identifiers = set()
            connections = {("mac", "00:11:22:33:44:55")}
            model = "Printer"
            @property
            def config_entries(self):
                raise AssertionError("deprecated property accessed")
        self.assertEqual(module.device_entry_ids(Device()), {"brother"})
        self.assertEqual(module.registry_observations([Device()], {"brother": "brother"})
                         ["001122334455"]["status"], "external_registry")

    def test_composite_not_treated_as_single_owner(self):
        device = SimpleNamespace(config_entry_id="own", is_composite_device=True)
        self.assertEqual(module.device_entry_ids(device), set())

    def test_scoped_modern_lookup(self):
        from unittest.mock import Mock
        registry = SimpleNamespace(async_get_device_by_identifier=Mock(return_value="own"),
                                   async_get_device=Mock())
        self.assertEqual(module.own_device(registry, "entry", identifier=(module.DOMAIN, "mac")), "own")
        registry.async_get_device_by_identifier.assert_called_once_with((module.DOMAIN, "mac"), "entry")
        registry.async_get_device.assert_not_called()


class RegistryIterationTests(unittest.TestCase):
    def setUp(self):
        self.device = SimpleNamespace(
            id="device-1", config_entry_id="shelly-entry", identifiers=set(),
            connections={("mac", "00:11:22:33:44:55")},
            manufacturer="Shelly", model="Plug",
        )

    def test_modern_collection_iterates_entries_without_mapping_access(self):
        from unittest.mock import Mock
        device = self.device

        class ModernCollection:
            def __iter__(self):
                return iter([device])

            def values(self):
                raise AssertionError("deprecated mapping access")

            def __getitem__(self, key):
                raise AssertionError("deprecated mapping access")

        registry = SimpleNamespace(devices=ModernCollection(), async_get=Mock())
        observations = module.registry_observations(
            module.registry_devices(registry), {"shelly-entry": "shelly"}
        )
        self.assertEqual(observations["001122334455"]["status"], "external_registry")
        self.assertEqual(observations["001122334455"]["metadata"]["manufacturer"], "Shelly")
        registry.async_get.assert_not_called()

    def test_legacy_mapping_resolves_device_ids_with_public_lookup(self):
        from unittest.mock import Mock
        devices = {"device-1": self.device}
        registry = SimpleNamespace(devices=devices, async_get=Mock(side_effect=devices.get))
        self.assertEqual(list(module.registry_devices(registry)), [self.device])
        registry.async_get.assert_called_once_with("device-1")

    def test_empty_collection_and_missing_legacy_entry(self):
        from unittest.mock import Mock
        registry = SimpleNamespace(devices={}, async_get=Mock(return_value=None))
        self.assertEqual(list(module.registry_devices(registry)), [])
        registry.async_get.assert_not_called()
        registry.devices = {"removed": self.device}
        self.assertEqual(list(module.registry_devices(registry)), [])
        registry.async_get.assert_called_once_with("removed")


class RegistryEntityRoleTests(unittest.TestCase):
    mac = "00:11:22:33:44:55"
    domains = {"camera-entry": "reolink", "hub-entry": "reolink",
               "own-entry": module.DOMAIN, "other-entry": "fritz",
               "shelly-entry": "shelly", "hue-entry": "hue"}

    def device(self, **overrides):
        return SimpleNamespace(**{
            "id": "camera-device", "config_entry_id": "camera-entry",
            "identifiers": {("reolink", "camera-id")},
            "connections": {("mac", self.mac)}, "manufacturer": "Reolink",
            "model": "Reolink Altas PT Ultra", **overrides,
        })

    def entity(self, **overrides):
        return SimpleNamespace(**{
            "device_id": "camera-device", "config_entry_id": "camera-entry",
            "platform": "reolink", "domain": "camera", "disabled_by": None,
            "entity_category": None, "original_device_class": None, **overrides,
        })

    def observation(self, devices, entries):
        return module.registry_observations(devices, self.domains,
                                           lambda device_id: entries.get(device_id, []))

    def resolve(self, devices, entries, authoritative=None):
        observation = self.observation(devices, entries).get(module.normalize_mac(self.mac))
        return module.resolve_registry_identity(observation, authoritative or {})[0]

    def test_altas_and_future_models_with_mac_matched_camera_entity(self):
        for name in ("Reolink Altas PT Ultra", "Future model without rule"):
            device = self.device(model=name, via_device_id="home-hub")
            values = self.resolve([device], {"camera-device": [
                self.entity(), self.entity(domain="light"), self.entity(domain="sensor"),
                self.entity(domain="switch", original_device_class="outlet"),
            ]})
            self.assertEqual(values["device_model"], name)
            self.assertEqual(values["registry_entity_roles"], {
                "source": "ha_registry_entities", "roles": {"camera": ["reolink"]},
            })
            self.assertNotIn("detected_device_type", values)

    def test_not_from_wrong_device_config_entry_platform_or_diagnostic(self):
        for invalid in (
            self.entity(device_id="home-hub"),
            self.entity(config_entry_id="hub-entry"),
            self.entity(platform="generic"),
            self.entity(disabled_by="config_entry"),
            self.entity(entity_category="diagnostic"),
            self.entity(domain="sensor"), self.entity(domain="binary_sensor"),
            self.entity(domain="light"),
        ):
            with self.subTest(entity=invalid):
                values = self.resolve([self.device()], {"camera-device": [invalid]})
                self.assertNotIn("registry_entity_roles", values)

    def test_no_mac_no_role_and_no_child_entity_leakage_to_hub(self):
        hub = self.device(id="hub-device", config_entry_id="hub-entry",
                          model="Reolink Home Hub")
        child = self.device(connections=set())
        values = self.resolve([hub, child], {"hub-device": [self.entity()],
                                             "camera-device": [self.entity()]})
        self.assertEqual(values["device_model"], "Reolink Home Hub")
        self.assertNotIn("registry_entity_roles", values)
        self.assertEqual(self.resolve([child], {"camera-device": [self.entity()]}), {})

    def test_own_shared_composite_and_conflicting_models_not_trusted(self):
        for device in (
            self.device(config_entry_id="own-entry"),
            self.device(identifiers={(module.DOMAIN, "own")}),
            self.device(is_composite_device=True),
            self.device(config_entry_id=None, config_entries={"camera-entry", "other-entry"}),
            self.device(config_entry_id="other-entry"),
            self.device(manufacturer=None),
        ):
            with self.subTest(device=device):
                values = self.resolve([device], {"camera-device": [self.entity()]})
                self.assertNotIn("registry_entity_roles", values)
        one = self.device()
        two = self.device(id="second-device", model="Different model")
        self.assertEqual(self.resolve([one, two], {"camera-device": [self.entity()]}), {})
        self.assertEqual(self.resolve([one], {"camera-device": [self.entity()]},
                                       {"device_model": "different"}), {})

    def test_role_withdrawn_when_entity_removed_and_unknown_class_not_guessed(self):
        dev = self.device()
        self.assertIn("registry_entity_roles", self.resolve([dev],
                      {"camera-device": [self.entity()]}))
        self.assertNotIn("registry_entity_roles", self.resolve([dev], {}))
        self.assertNotIn("registry_entity_roles", self.resolve([dev], {"camera-device": [
            self.entity(domain="switch", device_class="outlet", original_device_class=None),
            self.entity(domain="media_player", original_device_class=None),
        ]}))

    def test_repeated_outlets_do_not_imply_power_strip_and_hue_light(self):
        for count in (1, 2):
            dev = self.device(config_entry_id="shelly-entry", manufacturer="Shelly",
                              model="Future model")
            entities = [self.entity(config_entry_id="shelly-entry", platform="shelly",
                         domain="switch", original_device_class="outlet") for _ in range(count)]
            values = self.resolve([dev], {"camera-device": entities})
            if count == 1:
                self.assertEqual(values["registry_entity_roles"]["roles"],
                                 {"smart_plug": ["shelly"]})
            else:
                self.assertNotIn("registry_entity_roles", values)
        dev = self.device(config_entry_id="hue-entry", manufacturer="Philips",
                          model="Future model")
        values = self.resolve([dev], {"camera-device": [
            self.entity(config_entry_id="hue-entry", platform="hue", domain="light")]})
        self.assertEqual(values["registry_entity_roles"]["roles"], {"light": ["hue"]})

    def test_distinct_primary_roles_are_preserved_as_conflict(self):
        values = self.resolve([self.device()], {"camera-device": [
            self.entity(), self.entity(domain="vacuum")]})
        self.assertEqual(values["registry_entity_roles"]["roles"],
                         {"camera": ["reolink"], "robot_vacuum": ["reolink"]})
