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
                "device_serial_number": "M0J500327"}

    def candidate(self, domain="brother", version="1.18", **metadata):
        return {"integrations": [domain], "own_registry": False, "metadata": {
            "manufacturer": "Brother", "model": "HL-3040CN",
            "serial_number": "M0J500327", "sw_version": version, **metadata}}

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
