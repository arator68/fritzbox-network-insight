"""VeSync map evidence is optional, strictly MAC-bound and read-only."""
import importlib.util
import logging
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

BASE = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
spec = importlib.util.spec_from_file_location("vesync_map_identity", BASE / "discovery/vesync_map_identity.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
read = module.read_vesync_map_identity


def device(mac, model="Core300S", product="purifier", **kwargs):
    return SimpleNamespace(mac_id=mac, device_type=model, product_type=product,
                           sub_device_no=kwargs.pop("sub_device_no", None), **kwargs)


def entry(devices, *, state="loaded", domain="vesync"):
    manager = SimpleNamespace(devices=devices, update=Mock(), login=Mock(), get_devices=Mock())
    return SimpleNamespace(domain=domain, state=SimpleNamespace(value=state),
                           runtime_data=SimpleNamespace(manager=manager))


def hass(*entries):
    return SimpleNamespace(config_entries=SimpleNamespace(async_entries=Mock(return_value=entries)))


class VeSyncMapIdentityTests(unittest.TestCase):
    def test_explicit_models_and_categories(self):
        item = entry([device("00:11:22:33:44:55"),
                      device("001122334466", "Classic300S", "humidifier"),
                      device("00-11-22-33-44-77", "CAF-P583S", "air fryer")])
        home = hass(item)
        self.assertEqual(read(home), {
            "00:11:22:33:44:55": {"icon": "air_purifier", "model": "Core300S"},
            "00:11:22:33:44:66": {"icon": "humidifier", "model": "Classic300S"},
            "00:11:22:33:44:77": {"icon": "air_fryer", "model": "CAF-P583S"},
        })
        home.config_entries.async_entries.assert_called_once_with("vesync")
        for call in ("update", "login", "get_devices"):
            getattr(item.runtime_data.manager, call).assert_not_called()

    def test_absence_unloaded_other_domain_and_future_contract(self):
        self.assertEqual(read(hass()), {})
        self.assertEqual(read(hass(entry([device("001122334455")], state="not_loaded"))), {})
        self.assertEqual(read(hass(entry([device("001122334455")], domain="other"))), {})
        self.assertEqual(read(hass(SimpleNamespace(domain="vesync", state="loaded"))), {})
        self.assertEqual(read(SimpleNamespace()), {})
        self.assertEqual(read(hass(entry(None))), {})

    def test_no_guessing_from_cid_name_ip_vendor_or_invalid_mac(self):
        for bad in (None, "Core300S-001122334455", "001122.334455",
                    "00:11-22:33:44:55", "000000000000", "FFFFFFFFFFFF",
                    "01:11:22:33:44:55", "192.168.178.61"):
            with self.subTest(mac=bad):
                self.assertEqual(read(hass(entry([device(
                    bad, cid="001122334455", device_name="001122334455",
                    ip_address="192.168.178.61")]))), {})
        for model in (None, "", "Unknown"):
            self.assertEqual(read(hass(entry([device("001122334455", model)]))), {})
        self.assertEqual(read(hass(entry([device("001122334455", product="fan")]))), {})
        self.assertEqual(read(hass(entry([device("001122334455", sub_device_no=1)]))), {})

    def test_duplicate_mac_is_ambiguous_even_across_entries_or_categories(self):
        purifier = device("001122334455")
        for duplicate in (device("00:11:22:33:44:55"),
                          device("001122334455", "Classic300S", "humidifier"),
                          device("001122334455", "unknown", "outlet", sub_device_no=1)):
            self.assertEqual(read(hass(entry([purifier, duplicate]))), {})
            self.assertEqual(read(hass(entry([purifier]), entry([duplicate]))), {})

    def test_debug_explains_rejections_without_disclosing_identifiers(self):
        items = [device(None), device("not-a-mac", "Classic300S", "humidifier"),
                 device("001122334455", sub_device_no=1),
                 device("001122334466", "Unknown"),
                 device("001122334477"), device("001122334477"),
                 device("001122334488", "PrivateModel", "air fryer")]
        with self.assertLogs("vesync_map_identity", "DEBUG") as logs:
            result = read(hass(entry(items)))
        self.assertEqual(len(result), 1)
        message = " ".join(logs.output)
        for field in ("air_purifier_missing_mac", "humidifier_invalid_mac",
                      "air_purifier_sub_device", "air_purifier_invalid_model",
                      "duplicate_mac", "accepted_air_fryer"):
            self.assertIn(field, message)
        for secret in ("001122334488", "00:11:22:33:44:88", "PrivateModel", "not-a-mac"):
            self.assertNotIn(secret, message)

    def test_mac_comparison_requires_explicit_child_logger_debug(self):
        logger = logging.getLogger("vesync_map_identity.mac_comparison")
        self.addCleanup(logger.setLevel, logger.level)
        logger.setLevel(logging.NOTSET)
        home = hass(entry([
            device("00:11:aa:bb:cc:dd", device_name="PrivateName", cid="PrivateCID"),
            device("00:11:aa:bb:cc:ee", "Classic300S", "humidifier"),
            device("00:11:aa:bb:cc:ff", "RejectedModel", sub_device_no=1),
        ]))
        with self.assertLogs("vesync_map_identity", "DEBUG") as regular:
            expected = read(home)
        self.assertNotIn("VeSync MAC comparison", " ".join(regular.output))
        self.assertNotIn("00:11:AA:BB:CC:DD", " ".join(regular.output))

        logger.setLevel(logging.DEBUG)
        with self.assertLogs("vesync_map_identity", "DEBUG") as comparison:
            self.assertEqual(read(home), expected)
        lines = [line for line in comparison.output if "VeSync MAC comparison:" in line]
        self.assertEqual(len(lines), 2)
        message = " ".join(lines)
        self.assertIn("category=air_purifier model='Core300S' mac=00:11:AA:BB:CC:DD", message)
        self.assertIn("category=humidifier model='Classic300S' mac=00:11:AA:BB:CC:EE", message)
        for secret in ("PrivateName", "PrivateCID", "RejectedModel", "00:11:AA:BB:CC:FF"):
            self.assertNotIn(secret, message)

        logger.setLevel(logging.WARNING)
        with self.assertLogs("vesync_map_identity", "DEBUG") as disabled:
            self.assertEqual(read(home), expected)
        self.assertNotIn("VeSync MAC comparison", " ".join(disabled.output))

    def test_incomplete_adapter_pass_never_publishes_partial_evidence(self):
        valid = entry([device("001122334455")])
        broken = SimpleNamespace(domain="vesync", state="loaded")
        self.assertEqual(read(hass(valid, broken)), {})
