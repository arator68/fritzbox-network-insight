"""Package the exact validated integration tree for a Marketplace release."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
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


def component_files(root: Path, tracked_files: bytes) -> dict[str, Path]:
    """Validate the NUL-delimited git ls-files output supplied by the caller."""
    if not tracked_files or not tracked_files.endswith(b"\0"):
        raise ValueError("A complete NUL-delimited tracked file list is required")
    root = root.resolve()
    files = {}
    for entry in tracked_files[:-1].decode("utf-8").split("\0"):
        if "\\" in entry or any(part in {"", ".", ".."} for part in entry.split("/")):
            raise ValueError(f"Invalid tracked path: {entry!r}")
        relative = Path(entry).relative_to(COMPONENT)
        source = root / entry
        name = relative.as_posix()
        if (
            name in files or source.is_symlink() or not source.is_file()
            or source.resolve() != source
            or "__pycache__" in relative.parts or relative.suffix in {".pyc", ".pyo"}
        ):
            raise ValueError(f"Unexpected tracked component file: {entry}")
        files[name] = source
    if not REQUIRED.issubset(files):
        raise ValueError(f"Missing integration files: {sorted(REQUIRED - files.keys())}")
    return files


def build_package(root: Path, output: Path, run_number: int | None = None,
                  run_attempt: int = 1, *, tracked_files: bytes, stable: bool = False) -> str:
    """Archive tracked component files only; rewrite the manifest inside the ZIP."""
    if stable and (run_number is not None or run_attempt != 1):
        raise ValueError("Stable releases must not use a CI version suffix")
    if not stable and run_number is None:
        raise ValueError("Development releases require a CI run number")
    files = component_files(root, tracked_files)
    metadata = json.loads((root / "hacs.json").read_text(encoding="utf-8"))
    if metadata.get("zip_release") is not True or metadata.get("filename") != ASSET:
        raise ValueError("Marketplace ZIP metadata does not match the release asset")
    manifest = json.loads(files["manifest.json"].read_text(encoding="utf-8"))
    if manifest.get("domain") != DOMAIN:
        raise ValueError("Integration domain mismatch")
    version = (stable_version(manifest["version"]) if stable
               else development_version(manifest["version"], run_number, run_attempt))
    manifest["version"] = version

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
    parser.add_argument("--tracked-files-stdin", action="store_true", required=True,
                        help="Read git ls-files -z output from standard input")
    args = parser.parse_args()
    print(build_package(ROOT, args.output, args.run_number, args.run_attempt,
                        tracked_files=sys.stdin.buffer.read(), stable=args.stable))


if __name__ == "__main__":
    main()
