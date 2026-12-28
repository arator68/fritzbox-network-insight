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
