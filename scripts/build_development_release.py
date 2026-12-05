"""Package the exact validated integration tree for a Marketplace release."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
DOMAIN = "fritzbox_network_insight"
COMPONENT = Path("custom_components") / DOMAIN
ASSET = f"{DOMAIN}.zip"
REQUIRED = {
    "__init__.py", "manifest.json", "strings.json", "services.yaml",
    "mac_vendors.csv", "translations/de.json", "translations/en.json",
    "brand/icon.png", "brand/icon@2x.png",
    "www/fritz-network-insight-map-card.js",
    "www/fritz-network-insight-switch-card.js",
    "www/fritz-network-insight-health-card.js",
    "www/fritz-network-insight-topology-dialog.js",
    "www/translations/de.js", "www/translations/en.js",
}


def development_version(source_version: str, run_number: int, run_attempt: int = 1) -> str:
    """Derive a monotonic CI version from the checked-out development base."""
    match = re.fullmatch(r"(\d+\.\d+\.\d+)-dev\.\d+(?:\.\d+)?", source_version)
    if not match or run_number < 1 or run_attempt < 1:
        raise ValueError("A development manifest version and positive CI run numbers are required")
    version = f"{match.group(1)}-dev.{run_number}"
    return version if run_attempt == 1 else f"{version}.{run_attempt}"


def stable_version(source_version: str) -> str:
    """Accept only a canonical final semantic version, never a pre-release."""
    if not re.fullmatch(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)", source_version):
        raise ValueError("A stable manifest version is required")
    return source_version


def build_package(root: Path, output: Path, run_number: int | None = None,
                  run_attempt: int = 1, *, stable: bool = False) -> str:
    """Archive tracked component files only; rewrite the manifest inside the ZIP."""
    if stable and (run_number is not None or run_attempt != 1):
        raise ValueError("Stable releases must not use a CI version suffix")
    if not stable and run_number is None:
        raise ValueError("Development releases require a CI run number")
    component = root / COMPONENT
    metadata = json.loads((root / "hacs.json").read_text(encoding="utf-8"))
    if metadata.get("zip_release") is not True or metadata.get("filename") != ASSET:
        raise ValueError("Marketplace ZIP metadata does not match the release asset")
    manifest = json.loads((component / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("domain") != DOMAIN:
        raise ValueError("Integration domain mismatch")
    version = (stable_version(manifest["version"]) if stable
               else development_version(manifest["version"], run_number, run_attempt))
    manifest["version"] = version

    tracked = subprocess.check_output(
        ["git", "ls-files", "-z", "--", COMPONENT.as_posix()], cwd=root
    ).decode("utf-8").split("\0")
    files = {}
    for entry in filter(None, tracked):
        relative = Path(entry).relative_to(COMPONENT)
        source = root / entry
        if (
            source.is_symlink() or not source.is_file()
            or "__pycache__" in relative.parts or relative.suffix in {".pyc", ".pyo"}
        ):
            raise ValueError(f"Unexpected tracked component file: {entry}")
        files[relative.as_posix()] = source
    if not REQUIRED.issubset(files):
        raise ValueError(f"Missing integration files: {sorted(REQUIRED - files.keys())}")

    output.mkdir(parents=True, exist_ok=True)
    asset = output / ASSET
    # The Marketplace extracts directly into custom_components/<domain>.
    # All archive paths are relative to the component, not the repository.
    with ZipFile(asset, "w", compression=ZIP_DEFLATED) as archive:
        for name, source in sorted(files.items()):
            if name == "manifest.json":
                archive.writestr(name, json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
            else:
                archive.write(source, name)
    with ZipFile(asset) as archive:
        if archive.testzip() is not None or set(archive.namelist()) != set(files):
            raise ValueError("Release ZIP verification failed")
        if json.loads(archive.read("manifest.json"))["version"] != version:
            raise ValueError("Release manifest version mismatch")
    return version


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-number", type=int)
    parser.add_argument("--stable", action="store_true")
    parser.add_argument("--run-attempt", type=int, default=1)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(build_package(ROOT, args.output, args.run_number, args.run_attempt, stable=args.stable))


if __name__ == "__main__":
    main()
