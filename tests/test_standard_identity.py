import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("standard_identity", Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight/discovery/standard_identity.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class StandardIdentityTests(unittest.TestCase):
    def test_observed_scanner(self):
        values = {"sys_descr": "Brother NC-10h, Firmware Ver.3.23, MID 5WD-B03",
                  "host_resources_mib_rows": '{"1":{"description":"Brother ADS-4700W"}}',
                  "printer_mib_rows": '{"1":{"serial_number":"example"}}'}
        self.assertEqual(module.extract_standard_identity(values), {
            "device_manufacturer": "Brother", "device_model": "ADS-4700W",
            "device_serial_number": "example", "snmp_system_firmware_version": "3.23"})
    def test_no_model_no_firmware(self):
        self.assertEqual(module.extract_standard_identity({"sys_descr": "Firmware Ver.3.23"}), {})
    def test_conflicting_versions(self):
        values = {"sys_descr": "Vendor Firmware Ver.1.2, Firmware Ver.3.4",
                  "host_resources_mib_rows": '{"1":{"description":"Vendor Model"}}'}
        self.assertNotIn("snmp_system_firmware_version", module.extract_standard_identity(values))
