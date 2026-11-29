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

    def test_printer_controller_version_is_not_device_firmware(self):
        values = {"sys_descr": "Brother NC-6700h, Firmware Ver.1.08 (11.05.12),MID 84E-201",
                  "host_resources_mib_rows": '{"1":{"description":"Brother HL-3040CN series"}}'}
        result = module.extract_standard_identity(values)
        self.assertEqual(result["snmp_system_firmware_version"], "1.08")
        self.assertNotIn("device_firmware_version", result)

    def test_migrate_matching_legacy_firmware(self):
        previous = {"device_firmware_version": "1.08", "device_model": "Example"}
        observed = {"snmp_system_firmware_version": "1.08"}
        self.assertEqual(module.merge_snmp_identity(previous, observed),
                         {"device_model": "Example", "snmp_system_firmware_version": "1.08"})
        self.assertEqual(previous["device_firmware_version"], "1.08")

    def test_keep_verified_entity_firmware(self):
        previous = module.merge_snmp_identity({}, {"device_firmware_version": "1.08"})
        merged = module.merge_snmp_identity(previous, {"snmp_system_firmware_version": "1.08"})
        self.assertEqual(merged["device_firmware_version"], "1.08")
        self.assertEqual(merged["device_firmware_source"], "entity_mib")

    def test_explicit_entity_firmware_wins_over_system_version(self):
        merged = module.merge_snmp_identity({"device_firmware_version": "1.08"},
            {"snmp_system_firmware_version": "1.08", "device_firmware_version": "1.18"})
        self.assertEqual(merged["device_firmware_version"], "1.18")
        self.assertEqual(merged["snmp_system_firmware_version"], "1.08")

    def test_unrelated_legacy_value_not_retracted_without_evidence(self):
        merged = module.merge_snmp_identity({"device_firmware_version": "4.5"},
            {"snmp_system_firmware_version": "1.08"})
        self.assertEqual(merged["device_firmware_version"], "4.5")
