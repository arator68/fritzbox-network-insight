import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight/discovery/entity_mib.py"
spec = importlib.util.spec_from_file_location("entity_mib_test", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class TestEntityIdentity(unittest.TestCase):
    def test_chassis_only(self):
        rows = {4: {"1": "0", "2": "1"}, 5: {"1": "3", "2": "10"},
                8: {"1": "7.0", "2": "port revision"},
                9: {"1": "1.0"}, 10: {"1": "2.0"},
                11: {"1": "serial"}, 12: {"1": "vendor"}, 13: {"1": "model"}}
        self.assertEqual(module.parse_identity(rows), {
            "device_hardware_version": "7.0", "device_firmware_version": "1.0",
            "device_software_version": "2.0", "device_serial_number": "serial",
            "device_manufacturer": "vendor", "device_model": "model"})

    def test_ambiguous_chassis(self):
        self.assertEqual(module.parse_identity({4: {"1": "0", "2": "0"},
            5: {"1": "3", "2": "3"}, 8: {"1": "7.0"}}), {})

    def test_missing_or_placeholder(self):
        self.assertEqual(module.parse_identity({4: {"1": "0"}, 5: {"1": "3"},
            8: {"1": "unknown"}, 9: {"1": " "}, 13: {"1": "model"}}),
            {"device_model": "model"})
        self.assertEqual(module.parse_identity({}), {})

    def test_component_only(self):
        self.assertEqual(module.parse_identity({4: {"1": "0"}, 5: {"1": "10"},
            8: {"1": "port revision"}}), {})
