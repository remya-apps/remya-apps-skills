import hashlib
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/remya-release/scripts"))
import nix_release


class NixReleaseTest(unittest.TestCase):
    def candidate(self, root, app_id, version, core_version=None):
        directory = root / app_id
        directory.mkdir()
        archive = directory / f"{app_id}-{version}-linux-x86_64.tar.zst"
        archive.write_bytes(app_id.encode())
        checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
        (directory / "SHA256SUMS").write_text(f"{checksum}  {archive.name}\n")
        (directory / "manifest.json").write_text(json.dumps({
            "app_id": app_id, "version": version, "archive_name": archive.name,
            "archive_sha256": checksum, "core_version": core_version,
        }))
        return directory, archive

    def test_pack_pins_reviewed_archives_and_rejects_tampering(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            core, _ = self.candidate(root, "remya_core", "0.3.0")
            app, app_archive = self.candidate(root, "remya_settings", "0.1.0-dev.20261126.0", "0.3.0")
            flake = root / "flake"
            nix_release.stage(app, core, flake)
            release = json.loads((flake / "release.json").read_text())
            self.assertEqual(release["core"]["version"], "0.3.0")
            self.assertEqual(release["app"]["archive"], app_archive.name)
            asset = nix_release.pack(flake, root)
            self.assertEqual(asset.name, "remya-settings-0.1.0-dev.20261126.0-nix-x86_64.tar.gz")
            with tarfile.open(asset) as verified:
                self.assertEqual({Path(name).name for name in verified.getnames()}, set(nix_release.FILES))
            original = asset.read_bytes()
            self.assertEqual(nix_release.pack(flake, root).read_bytes(), original)
            app_archive.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "Archive differs"):
                nix_release.stage(app, core, flake)

    def test_rejects_another_core_version(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            core, _ = self.candidate(root, "remya_core", "0.2.0")
            app, _ = self.candidate(root, "remya_bar", "0.3.0", "0.3.0")
            with self.assertRaisesRegex(ValueError, "pinned Core"):
                nix_release.stage(app, core, root / "flake")
