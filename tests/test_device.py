"""Tests for FRITZ!Box host normalization without importing Home Assistant."""
import importlib.util
import re
from pathlib import Path
import unittest

DEVICE_PATH = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "fritzbox_network_insight"
    / "device.py"
)
SPEC = importlib.util.spec_from_file_location("fritzbox_network_device", DEVICE_PATH)
assert SPEC is not None and SPEC.loader is not None
DEVICE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DEVICE)

normalize_mac = DEVICE.normalize_mac
normalize_host = DEVICE.normalize_host
as_bool = DEVICE.as_bool


class TestNormalizeMac(unittest.TestCase):
    def test_normalizes_separators_and_case(self):
        self.assertEqual(normalize_mac("04-b4-fe-18-79-65"), "04:B4:FE:18:79:65")

    def test_rejects_invalid_mac(self):
        self.assertIsNone(normalize_mac("not-a-mac"))

    def test_matches_legacy_normalization_for_unusual_inputs(self):
        class UnhashableString(str):
            __hash__ = None

        class EqualString(str):
            def __eq__(self, other):
                return True

            def __hash__(self):
                return 1

        inputs = [
            None, 123, b"001122334455", [], {},
            "", "not-a-mac", "001122334455", "00:11:22:33:44:55",
            "00-11-22-33-44-55", " 0011.2233.4455 ",
            "ab\u00e4cd\u2603ef!012345", "0011223344556",
            "ＡＢＣＤＥＦ１２３４５６", "A" * 6 + "?" * 80 + "B" * 6,
            UnhashableString("00:11:22:33:44:55"),
            EqualString("001122334455"), EqualString("001122334466"),
        ]
        for value in inputs:
            with self.subTest(value=value):
                compact = re.sub(r"[^0-9A-Fa-f]", "", value) if isinstance(value, str) else ""
                expected = (
                    ":".join(compact[i:i + 2] for i in range(0, 12, 2)).upper()
                    if len(compact) == 12 else None
                )
                self.assertEqual(normalize_mac(value), expected)

    def test_repeated_inputs_use_bounded_cache(self):
        cache = DEVICE._cached_normalize_mac
        cache.cache_clear()
        self.addCleanup(cache.cache_clear)
        for value in ("001122334455", "invalid"):
            normalize_mac(value)
            normalize_mac(value)
        self.assertEqual(cache.cache_info().hits, 2)
        self.assertEqual(cache.cache_info().misses, 2)
        for index in range(2200):
            self.assertEqual(normalize_mac(f"{index:012x}"),
                             ":".join(f"{index:012X}"[i:i + 2] for i in range(0, 12, 2)))
        self.assertEqual(cache.cache_info().currsize, 2048)
        self.assertEqual(normalize_mac("001122334455"), "00:11:22:33:44:55")

    def test_long_inputs_and_string_subclasses_do_not_enter_cache(self):
        cache = DEVICE._cached_normalize_mac
        cache.cache_clear()
        self.addCleanup(cache.cache_clear)

        class StringSubclass(str):
            pass

        self.assertEqual(normalize_mac("A" * 6 + "?" * 80 + "B" * 6),
                         "AA:AA:AA:BB:BB:BB")
        self.assertEqual(normalize_mac(StringSubclass("001122334455")),
                         "00:11:22:33:44:55")
        self.assertEqual(cache.cache_info().currsize, 0)


class TestNormalizeHost(unittest.TestCase):
    def test_maps_raw_tr064_fields(self):
        host = normalize_host({
            "MACAddress": "04:b4:fe:18:79:65",
            "HostName": "router",
            "IPAddress": "192.168.178.1",
            "InterfaceType": "Ethernet",
            "Active": "1",
        })
        self.assertIsNotNone(host)
        self.assertEqual(host["mac"], "04:B4:FE:18:79:65")
        self.assertEqual(host["name"], "router")
        self.assertEqual(host["ip_address"], "192.168.178.1")
        self.assertIs(host["active"], True)

    def test_ignores_entries_without_valid_mac(self):
        self.assertIsNone(normalize_host({"HostName": "invalid"}))


class TestAsBool(unittest.TestCase):
    def test_known_values(self):
        self.assertIs(as_bool("1"), True)
        self.assertIs(as_bool("0"), False)
        self.assertIs(as_bool("unknown"), None)


if __name__ == "__main__":
    unittest.main()
