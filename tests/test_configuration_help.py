"""Check bilingual configuration guidance and preserve translation contracts."""
import json
from pathlib import Path
import re
import unittest

REPO = Path(__file__).resolve().parents[1]
ROOT = REPO / "custom_components" / "fritzbox_network_insight"
HELP_STEPS = {"init", "repeaters", "repeater_edit", "repeater_discovery",
              "repeater_target", "snmp", "snmp_edit", "snmp_target",
              "icmp", "icmp_devices", "port_status", "fritzbox"}
FIELD_STEPS = {"init": {"section"}, "repeater_edit": {"host", "username", "password", "enabled"},
               "repeater_discovery": {"host"}, "snmp_edit": {"mac", "snmp_username",
               "auth_protocol", "auth_password", "priv_protocol", "priv_password", "enabled"},
               "port_status": {"devices"}}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def shape(value):
    if isinstance(value, dict):
        return {key: shape(child) for key, child in value.items()}
    return type(value).__name__


class ConfigurationHelpTests(unittest.TestCase):
    def setUp(self):
        self.de = read(ROOT / "translations/de.json")
        self.en = read(ROOT / "translations/en.json")

    def test_bilingual_help_coverage(self):
        self.assertEqual(self.en, read(ROOT / "strings.json"))
        for language in (self.de, self.en):
            steps = language["options"]["step"]
            for key in HELP_STEPS:
                self.assertTrue(steps[key]["description"].strip(), key)
            for key, fields in FIELD_STEPS.items():
                self.assertEqual(set(steps[key]["data_description"]), fields)
                self.assertTrue(fields <= steps[key]["data"].keys())
                self.assertTrue(all(v.strip() for v in steps[key]["data_description"].values()))
        self.assertEqual(shape(self.de["options"]), shape(self.en["options"]))
        self.assertEqual(shape(self.de["selector"]), shape(self.en["selector"]))
        for key in HELP_STEPS:
            self.assertNotEqual(self.de["options"]["step"][key]["description"],
                                self.en["options"]["step"][key]["description"], key)

    def test_result_placeholders_preserved(self):
        for language in (self.de, self.en):
            for key, expected in {
                "repeater_test": {"host", "count"}, "repeater_test_failed": {"host"},
                "snmp_test": {"device"}, "snmp_test_failed": {"device"},
            }.items():
                actual = set(re.findall(r"\{(\w+)\}", language["options"]["step"][key]["description"]))
                self.assertEqual(actual, expected)

    def test_selector_values_unchanged(self):
        expected = {
            "options_section": {"repeaters", "snmp", "icmp", "port_status", "fritzbox"},
            "icmp_mode": {"off", "all", "selected"},
            "repeater_action": {"discover", "add", "edit", "test", "enable", "disable", "remove", "back"},
            "snmp_action": {"add", "edit", "test", "enable", "disable", "remove", "back"},
        }
        for language in (self.de, self.en):
            for key, values in expected.items():
                self.assertEqual(set(language["selector"][key]["options"]), values)

    def test_bilingual_manuals_link_to_each_other(self):
        docs = REPO / "docs"
        self.assertIn("(CONFIGURATION.de.md)", (docs / "CONFIGURATION.md").read_text(encoding="utf-8"))
        self.assertIn("(CONFIGURATION.md)", (docs / "CONFIGURATION.de.md").read_text(encoding="utf-8"))
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        for path in ("docs/CONFIGURATION.md", "docs/CONFIGURATION.de.md"):
            self.assertIn(path, readme)


if __name__ == "__main__":
    unittest.main()
