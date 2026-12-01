"""Ensure Marketplace packages retain the entire tested component."""

import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "development_release", ROOT / "scripts" / "build_development_release.py"
)
release = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(release)


class DevelopmentReleaseTests(unittest.TestCase):
    def test_version_uses_manifest_base_and_run_number(self):
        self.assertEqual(release.development_version("0.2.0-dev.2", 1509), "0.2.0-dev.1509")
        self.assertEqual(release.development_version("1.3.4-dev.2", 1510), "1.3.4-dev.1510")
        self.assertEqual(release.development_version("0.2.0-dev.2", 1509, 2), "0.2.0-dev.1509.2")

    def test_stable_or_invalid_version_cannot_be_published_as_development(self):
        for version, number, attempt in (
            ("0.2.0", 10, 1), ("invalid", 10, 1),
            ("0.2.0-dev.2", 0, 1), ("0.2.0-dev.2", 10, 0)
        ):
            with self.subTest(version=version, number=number, attempt=attempt):
                with self.assertRaises(ValueError):
                    release.development_version(version, number, attempt)

    def test_marketplace_package_matches_tracked_component_and_version(self):
        component = ROOT / release.COMPONENT
        manifest_path = component / "manifest.json"
        original = manifest_path.read_bytes()
        manifest = json.loads(original)
        expected = {
            Path(path).relative_to(release.COMPONENT).as_posix()
            for path in subprocess.check_output(
                ["git", "ls-files", "-z", "--", release.COMPONENT.as_posix()], cwd=ROOT
            ).decode("utf-8").split("\0") if path
        }
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            version = release.build_package(ROOT, output, 1509)
            self.assertEqual(version, release.development_version(manifest["version"], 1509))
            with ZipFile(output / release.ASSET) as archive:
                self.assertIsNone(archive.testzip())
                self.assertEqual(set(archive.namelist()), expected)
                self.assertTrue(release.REQUIRED.issubset(archive.namelist()))
                packaged = json.loads(archive.read("manifest.json"))
                self.assertEqual(packaged, {**manifest, "version": version})
                for name in expected - {"manifest.json"}:
                    self.assertEqual(archive.read(name), (component / name).read_bytes(), name)
        self.assertEqual(manifest_path.read_bytes(), original)

    def test_marketplace_metadata_matches_asset(self):
        metadata = json.loads((ROOT / "hacs.json").read_text(encoding="utf-8"))
        self.assertIs(metadata["zip_release"], True)
        self.assertEqual(metadata["filename"], release.ASSET)
        self.assertIs(metadata["hide_default_branch"], True)


if __name__ == "__main__":
    unittest.main()
