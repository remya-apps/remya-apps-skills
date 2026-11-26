#!/usr/bin/env python3
"""Stage and pack a Nix flake from verified Remya Linux candidate archives."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import shutil
import tarfile

TEMPLATE = Path(__file__).resolve().parents[1] / "references/nix"
FILES = ("flake.nix", "flake.lock", "package.nix", "units.py", "dart_runtime.py", "release.json")
PROJECTS = ("core", "settings", "bar", "launcher", "screen_capture")
VERSION = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-dev\.[0-9]{8}\.(?:0|[1-9][0-9]*))?")


def candidate(directory):
    manifest = json.loads((directory / "manifest.json").read_text())
    app_id = manifest["app_id"]
    version = manifest["version"]
    if app_id not in {f"remya_{project}" for project in PROJECTS} or not VERSION.fullmatch(version):
        raise ValueError(f"Invalid Remya app or version in {directory}")
    archive = f"{app_id}-{version}-linux-x86_64.tar.zst"
    with (directory / archive).open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    if manifest["archive_name"] != archive or manifest["archive_sha256"] != checksum:
        raise ValueError(f"Archive differs from {directory / 'manifest.json'}")
    if (directory / "SHA256SUMS").read_text() != f"{checksum}  {archive}\n":
        raise ValueError(f"Archive differs from {directory / 'SHA256SUMS'}")
    return {
        "project": app_id.replace("_", "-"), "appId": app_id, "version": version,
        "archive": archive, "sha256": checksum,
    }, manifest.get("core_version")


def stage(directory, core_directory, destination):
    app, core_version = candidate(directory)
    core, _ = candidate(core_directory)
    if core["appId"] != "remya_core" or (app != core and core_version != core["version"]):
        raise ValueError("The Core candidate must match the application's pinned Core version")
    destination.mkdir(parents=True, exist_ok=True)
    for name in FILES[:-1]:
        shutil.copyfile(TEMPLATE / name, destination / name)
    (destination / "release.json").write_text(json.dumps({"app": app, "core": core}, indent=2) + "\n")


def pack(source, destination):
    app = json.loads((source / "release.json").read_text())["app"]
    asset = destination / f"{app['project']}-{app['version']}-nix-x86_64.tar.gz"
    with asset.open("wb") as archive, gzip.GzipFile(fileobj=archive, filename="", mode="wb", mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w") as tar:
            for filename in FILES:
                with (source / filename).open("rb") as stream:
                    entry = tarfile.TarInfo(f"{asset.name.removesuffix('.tar.gz')}/{filename}")
                    entry.size = (source / filename).stat().st_size
                    entry.mode = 0o644
                    tar.addfile(entry, stream)
    return asset


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    staging = commands.add_parser("stage")
    staging.add_argument("candidate", type=Path)
    staging.add_argument("core_candidate", type=Path)
    staging.add_argument("destination", type=Path)
    packing = commands.add_parser("pack")
    packing.add_argument("source", type=Path)
    packing.add_argument("destination", type=Path)
    args = parser.parse_args()
    if args.action == "stage":
        stage(args.candidate, args.core_candidate, args.destination)
    else:
        print(pack(args.source, args.destination))


if __name__ == "__main__":
    main()
