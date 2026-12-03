"""Ensure Marketplace packages retain the entire tested component."""

import importlib.util
import json
from pathlib import Path
import subprocess
import struct
import zlib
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
            if "-dev." in manifest["version"]:
                version = release.build_package(ROOT, output, 1509)
                self.assertEqual(version, release.development_version(manifest["version"], 1509))
                with self.assertRaises(ValueError):
                    release.build_package(ROOT, output, stable=True)
            else:
                version = release.build_package(ROOT, output, stable=True)
                self.assertEqual(version, manifest["version"])
                with self.assertRaises(ValueError):
                    release.build_package(ROOT, output, 1509)
            with ZipFile(output / release.ASSET) as archive:
                self.assertIsNone(archive.testzip())
                self.assertEqual(set(archive.namelist()), expected)
                self.assertTrue(release.REQUIRED.issubset(archive.namelist()))
                packaged = json.loads(archive.read("manifest.json"))
                self.assertEqual(packaged, {**manifest, "version": version})
                for name in expected - {"manifest.json"}:
                    self.assertEqual(archive.read(name), (component / name).read_bytes(), name)
        self.assertEqual(manifest_path.read_bytes(), original)

    def test_stable_version_is_exact_and_canonical(self):
        for version in ("0.2.0", "1.0.0", "10.20.30"):
            self.assertEqual(release.stable_version(version), version)
        for version in ("0.2.0-dev.1627", "0.2.0-rc.1", "v0.2.0", "00.2.0",
                        "0.02.0", "0.2.00", "0.2", "0.2.0+build", ""):
            with self.subTest(version=version), self.assertRaises(ValueError):
                release.stable_version(version)

    def test_release_modes_cannot_mix_version_suffixes(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            for args in ({"stable": True, "run_number": 10},
                         {"stable": True, "run_attempt": 2}, {}):
                with self.subTest(args=args), self.assertRaises(ValueError):
                    release.build_package(ROOT, output, **args)

    def test_brand_icons_are_valid_png_at_required_resolutions(self):
        for name, size in (("icon.png", 256), ("icon@2x.png", 512)):
            with self.subTest(name=name):
                data = (ROOT / release.COMPONENT / "brand" / name).read_bytes()
                self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
                pos, payload, dimensions = 8, [], None
                while pos < len(data):
                    length = struct.unpack_from(">I", data, pos)[0]
                    kind = data[pos+4:pos+8]
                    body = data[pos+8:pos+8+length]
                    crc = struct.unpack_from(">I", data, pos+8+length)[0]
                    self.assertEqual(zlib.crc32(kind + body), crc)
                    if kind == b"IHDR":
                        dimensions = struct.unpack(">IIBBBBB", body)
                    if kind == b"IDAT":
                        payload.append(body)
                    pos += 12 + length
                self.assertEqual(pos, len(data))
                self.assertEqual(dimensions, (size, size, 8, 3, 0, 0, 0))
                pixels = zlib.decompress(b"".join(payload))
                self.assertEqual(len(pixels), size * (size + 1))
                self.assertTrue(all(pixels[i] == 0 for i in range(0, len(pixels), size + 1)))

    def test_marketplace_metadata_matches_asset(self):
        metadata = json.loads((ROOT / "hacs.json").read_text(encoding="utf-8"))
        self.assertIs(metadata["zip_release"], True)
        self.assertEqual(metadata["filename"], release.ASSET)
        self.assertIs(metadata["hide_default_branch"], True)


if __name__ == "__main__":
    unittest.main()
