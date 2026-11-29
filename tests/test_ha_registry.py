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
