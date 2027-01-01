"""Check bilingual configuration guidance and preserve translation contracts."""
import ast
import json
import runpy
from pathlib import Path
import re
import unittest
from urllib.parse import unquote
from string import Formatter

from translation_test_helpers import resolve_source_strings

REPO = Path(__file__).resolve().parents[1]
ROOT = REPO / "custom_components" / "fritzbox_network_insight"
HELP = runpy.run_path(str(ROOT / "configuration_help.py"))
MANIFEST_VERSION = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))["version"]
DOCS_BRANCH = "main" if re.fullmatch(r"\d+\.\d+\.\d+", MANIFEST_VERSION) else "develop"
EXPECTED_DOCS_PREFIX = f"https://github.com/arator68/fritzbox-network-insight/blob/{DOCS_BRANCH}/docs/"
HELP_STEPS = {"init", "repeaters", "repeater_edit", "repeater_discovery",
              "repeater_target", "snmp", "snmp_edit", "snmp_target",
              "icmp", "icmp_devices", "port_status", "fritzbox"}
FIELD_STEPS = {"init": {"section"}, "repeater_edit": {"host", "username", "password", "enabled"},
               "repeater_discovery": {"host"}, "snmp_edit": {"mac", "snmp_username",
               "auth_protocol", "auth_password", "priv_protocol", "priv_password", "enabled",
               "resource_monitoring"},
               "port_status": {"devices"}, "icmp": {"mode", "priority_devices", "priority_interval"}}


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
        self.assertEqual(self.en, resolve_source_strings(read(ROOT / "strings.json")))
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
                self.assertEqual(actual, expected | {"help_base_url"})

    def test_selector_values_unchanged(self):
        expected = {
            "options_section": {"repeaters", "snmp", "icmp", "port_status", "fritzbox"},
            "icmp_mode": {"off", "all", "selected"},
            "icmp_priority_interval": {"2", "5", "10", "15"},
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

    def test_manifest_documentation_opens_bilingual_help_page(self):
        manifest = read(ROOT / "manifest.json")
        self.assertEqual(
            manifest["documentation"],
            EXPECTED_DOCS_PREFIX + "HELP.md",
        )
        help_page = (REPO / "docs" / "HELP.md").read_text(encoding="utf-8")
        for heading, filename in (("Deutsch", "CONFIGURATION.de.md"),
                                  ("English", "CONFIGURATION.md")):
            self.assertIn(f"## {heading}", help_page)
            self.assertIn(f"]({filename})", help_page)
        links = re.findall(r"\]\((CONFIGURATION(?:\.de)?\.md)(?:#([^)]*))?\)", help_page)
        self.assertEqual(len(links), 16)
        for filename, anchor in links:
            self.assert_manual_anchor(filename, anchor)

    def assert_manual_anchor(self, filename, anchor):
        text = (REPO / "docs" / filename).read_text(encoding="utf-8")
        if anchor:
            headings = re.findall(r"^## (.+)$", text, re.MULTILINE)
            slugs = {re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
                     for heading in headings}
            self.assertIn(unquote(anchor), slugs, (filename, anchor))

    def test_contextual_links_use_correct_language_and_chapter(self):
        chapters = {
            "init": ("", ""),
            "fritzbox": ("fritzbox-verbindung", "fritzbox-connection"),
            "repeaters": ("repeater-verwalten", "manage-repeaters"),
            "repeater_edit": ("repeater-verwalten", "manage-repeaters"),
            "repeater_discovery": ("repeater-verwalten", "manage-repeaters"),
            "repeater_target": ("repeater-verwalten", "manage-repeaters"),
            "repeater_test": ("repeater-verwalten", "manage-repeaters"),
            "repeater_test_failed": ("fehlerbehebung", "troubleshooting"),
            "snmp": ("snmp-geräte-verwalten", "manage-snmp-devices"),
            "snmp_edit": ("snmp-geräte-verwalten", "manage-snmp-devices"),
            "snmp_target": ("snmp-geräte-verwalten", "manage-snmp-devices"),
            "snmp_test": ("snmp-geräte-verwalten", "manage-snmp-devices"),
            "snmp_test_failed": ("fehlerbehebung", "troubleshooting"),
            "icmp": ("icmp-statusprüfung", "icmp-presence-checks"),
            "icmp_devices": ("icmp-statusprüfung", "icmp-presence-checks"),
            "port_status": ("lan-port-statusprüfung", "lan-port-presence-checks"),
        }
        prefix = EXPECTED_DOCS_PREFIX
        for idx, language, filename in ((0, self.de, "CONFIGURATION.de.md"),
                                         (1, self.en, "CONFIGURATION.md")):
            steps = language["options"]["step"]
            self.assertEqual(set(steps), set(chapters))
            descriptions = {key: step["description"] for key, step in steps.items()}
            descriptions.update({key: step["description"] for key, step in language["config"]["step"].items()})
            for key, description in descriptions.items():
                with self.subTest(language=filename, step=key):
                    self.assertNotRegex(description, r"https?://")
                    self.assertEqual(len(re.findall(r"\]\(\{help_base_url\}[^)]+\)", description)), 1)
                    placeholders = HELP["help_placeholders"]()
                    self.assertEqual(placeholders, {"help_base_url": prefix})
                    anchor = chapters["fritzbox" if key in language["config"]["step"] else key][idx]
                    expected = prefix + filename + ("#" + anchor if anchor else "")
                    rendered = description.format(
                        host="repeater.example", count="3", device="Switch",
                        **placeholders,
                    )
                    self.assertIn("](" + expected + ")", unquote(rendered))
                    self.assert_manual_anchor(filename, anchor)

    def test_localized_descriptions_match_english_placeholder_contract(self):
        # Home Assistant's translation cache discards localized strings whose
        # Formatter placeholder sets differ from the English resources.
        def fields(value):
            return {field for _, field, _, _ in Formatter().parse(value)
                    if field is not None}

        for category in ("config", "options"):
            for key, english in self.en[category]["step"].items():
                with self.subTest(category=category, step=key):
                    german = self.de[category]["step"][key]
                    self.assertEqual(fields(german["description"]),
                                     fields(english["description"]))
                    self.assertIn("help_base_url", fields(german["description"]))
                    self.assertNotEqual(german["description"], english["description"])

    def test_native_form_preserves_all_arguments_and_existing_placeholders(self):
        class FakeFlow:
            def async_show_form(self, **kwargs):
                return kwargs

        schema = object()
        errors = {"base": "cannot_connect"}
        for step_id, existing in (
            ("user", {}), ("repeater_test", {"host": "repeater.example", "count": "3"}),
            ("repeater_test_failed", {"host": "repeater.example"}),
            ("snmp_test", {"device": "Switch"}),
            ("snmp_test_failed", {"device": "Switch"}),
        ):
            with self.subTest(step=step_id):
                before = dict(existing)
                result = HELP["show_help_form"](
                    FakeFlow(), step_id=step_id, data_schema=schema,
                    errors=errors, description_placeholders=existing,
                )
                self.assertIs(result["data_schema"], schema)
                self.assertIs(result["errors"], errors)
                self.assertEqual(result["step_id"], step_id)
                self.assertEqual(existing, before)
                self.assertEqual(result["description_placeholders"],
                                 {**before, **HELP["help_placeholders"]()})

    def test_every_configuration_form_uses_help_wrapper(self):
        tree = ast.parse((ROOT / "config_flow.py").read_text(encoding="utf-8"))
        calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
        self.assertFalse(any(isinstance(node.func, ast.Attribute)
                             and node.func.attr == "async_show_form" for node in calls))
        steps = set()
        for call in calls:
            if isinstance(call.func, ast.Name) and call.func.id == "show_help_form":
                arg = next(kw.value for kw in call.keywords if kw.arg == "step_id")
                values = (arg.body, arg.orelse) if isinstance(arg, ast.IfExp) else (arg,)
                for value in values:
                    self.assertIsInstance(value, ast.Constant)
                    steps.add(value.value)
        self.assertEqual(steps, set(self.en["config"]["step"]) | set(self.en["options"]["step"]))


if __name__ == "__main__":
    unittest.main()
