"""Guard the supported languages and translation placeholders against drift."""
import json
from pathlib import Path
import re
import subprocess
import unittest


COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
LANGUAGES = ("de", "en", "nl", "it", "fr", "pl", "es")


def flatten(data, prefix=""):
    result = {}
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            result.update(flatten(value, path))
        else:
            result[path] = value
    return result


def map_dictionary(path):
    source = path.read_text(encoding="utf-8").split("export default", 1)[1]
    return json.loads(re.sub(r",\s*}", "}", source.strip().rstrip(";")))


def placeholders(value):
    return sorted(re.findall(r"\{(\w+)\}", value))


class TestTranslationCompleteness(unittest.TestCase):
    def assert_dictionary(self, reference, translated):
        self.assertEqual(set(reference), set(translated))
        for key, value in translated.items():
            with self.subTest(key=key):
                self.assertIsInstance(value, str)
                self.assertTrue(value.strip())
                self.assertEqual(placeholders(reference[key]), placeholders(value))

    def test_backend(self):
        def read(locale):
            path = COMPONENT / "translations" / f"{locale}.json"
            return flatten(json.loads(path.read_text(encoding="utf-8")))

        reference = read("en")
        for locale in LANGUAGES:
            with self.subTest(locale=locale):
                self.assert_dictionary(reference, read(locale))

    def test_source_reference_resolution(self):
        # Hassfest's source catalog can use references, but custom integration
        # runtime translations must contain the actual localized text.
        source = flatten(json.loads((COMPONENT / "strings.json").read_text(encoding="utf-8")))
        english = flatten(json.loads((COMPONENT / "translations/en.json").read_text(encoding="utf-8")))
        prefix = "[%key:component::fritzbox_network_insight::"
        resolved = {}
        for key, value in source.items():
            with self.subTest(key=key):
                if value.startswith(prefix):
                    self.assertTrue(value.endswith("%]"))
                    target = value[len(prefix):-2].replace("::", ".")
                    self.assertIn(target, source)
                    value = source[target]
                    self.assertNotIn("[%key:", value, "References must not be chained")
                self.assertNotIn("[%key:", value)
                resolved[key] = value
        self.assertEqual(resolved, english)
        for locale in LANGUAGES:
            translations = flatten(json.loads(
                (COMPONENT / "translations" / f"{locale}.json").read_text(encoding="utf-8")
            ))
            for key, value in translations.items():
                with self.subTest(locale=locale, key=key):
                    self.assertNotIn("[%key:", value)

    def test_connection_state_translations(self):
        roles = {"router", "switch", "repeater", "access_point", "end_device"}
        evidence = {"lldp_last_observed", "fdb_reachable_via_port",
                    "avm_mesh", "avm_mesh_segment", "multiple_confirmed_sources"}
        for locale in LANGUAGES:
            path = COMPONENT / "translations" / f"{locale}.json"
            sensor = json.loads(path.read_text(encoding="utf-8"))["entity"]["sensor"]
            with self.subTest(locale=locale):
                self.assertEqual(set(sensor["connection_role"]["state"]), roles)
                self.assertEqual(set(sensor["connection_evidence"]["state"]), evidence)
                for key in roles | evidence:
                    self.assertRegex(key, r"^[a-z0-9]+(?:[_-][a-z0-9]+)*$")
        german = json.loads((COMPONENT / "translations/de.json").read_text(encoding="utf-8"))
        self.assertEqual(german["entity"]["sensor"]["connection_role"]["state"], {
            "router": "Router", "switch": "Switch", "repeater": "Repeater",
            "access_point": "Access Point", "end_device": "Endgerät",
        })

    def test_network_center(self):
        def read(locale):
            return map_dictionary(COMPONENT / "www" / "translations" / f"{locale}.js")

        reference = read("en")
        for locale in LANGUAGES:
            with self.subTest(locale=locale):
                self.assert_dictionary(reference, read(locale))

    def test_card_dictionaries_and_locale_selection(self):
        script = Path(__file__).with_name("check_card_translations.cjs")
        subprocess.run(["node", str(script), str(COMPONENT / "www")], check=True)


if __name__ == "__main__":
    unittest.main()
