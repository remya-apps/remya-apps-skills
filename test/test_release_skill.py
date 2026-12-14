from pathlib import Path
import json
import shutil
from contextlib import redirect_stdout
from io import StringIO
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
RELEASE_SCRIPTS = Path(__file__).resolve().parents[1] / "skills/remya-release/scripts"
README_SCRIPTS = Path(__file__).resolve().parents[1] / "skills/remya-readme/scripts"
sys.path.insert(0, str(RELEASE_SCRIPTS))
sys.path.insert(0, str(README_SCRIPTS))
import prepare_release
import publish_release
import publish_aur
import batch_release
from prepare_release import read_current_versions, render_pkgbuild, resolve_target_version
from release_checks import app_id, aur_package_names, is_dev_version, repo_root, sibling_core_sha256, bundle_sha256, release_bundle
import update_readme
from update_readme import LOCALIZED_READMES, apply_replacements


class ReleaseSkillTest(unittest.TestCase):
    def make_checkout(self, workspace, project, version="0.1.0-dev.20261109.0"):
        checkout = workspace / project
        checkout.mkdir()
        (checkout / ".gitignore").write_text("build/\ntarget/\n")
        subprocess.run(["git", "init", "-q", checkout], check=True)
        if project == "remya-core":
            for relative in ("packages/remya_client", "packages/remya_ui", "packages/remya_file_icons"):
                package = checkout / relative
                package.mkdir(parents=True)
                (package / "pubspec.yaml").write_text(f"name: {package.name}\nversion: {version}\n")
            (checkout / "tool").mkdir()
            (checkout / "tool/remya_cli.dart").write_text("void main() {}\n")
        else:
            (checkout / "pubspec.yaml").write_text(f"name: {project.replace('-', '_')}\nversion: {version}\n")
        (checkout / "Cargo.toml").write_text(f'[workspace.package]\nversion = "{version}"\n')
        self.write_recipes(checkout)
        return checkout

    def write_recipes(self, checkout):
        project = checkout.name
        name = project.replace("-", "_")
        core = project == "remya-core"
        recipes = checkout / "packaging/aur"
        recipes.mkdir(parents=True)
        (recipes / "common.PKGBUILD.in").write_text(
            f"_app_id={name}\n_upstream_ver=@UPSTREAM_VER@\npkgver=@PKGVER@\npkgrel=1\narch=('x86_64')\n"
            f'url="https://example.org/{project}"\noptions=(\'!strip\')\n'
            + (f"install={project}.install\n" if core else "depends=('remya-core>=@CORE_PKGVER@')\n")
            + 'package() {\n  cd "${srcdir}/${_srcdir}"\n'
            '  install -Dm644 LICENSE "${pkgdir}/usr/share/licenses/${pkgname}/LICENSE"\n}\n')
        if core:
            (recipes / f"{project}.install").write_text("post_install() {\n  true\n}\n")
        for variant, pkgname, source, checksum, srcdir in (
            ("source", project, "source.tar.gz::${url}/v${_upstream_ver}.tar.gz", "SKIP", f"{project}-${{_upstream_ver}}"),
            ("bin", f"{project}-bin", "${_app_id}-${_upstream_ver}-linux-x86_64.tar.zst", "@SHA256@",
             "${_app_id}-${_upstream_ver}-linux-x86_64"),
            ("git", f"{project}-git", "git+${url}.git", "SKIP", project),
        ):
            (recipes / f"{variant}.PKGBUILD.in").write_text(
                f"pkgname={pkgname}\n@COMMON@\n"
                + ("" if core or variant == "bin" else "_core_ver=@CORE_VER@\n")
                + f'source=("{source}")\nsha256sums=(\'{checksum}\')\n_srcdir="{srcdir}"\n')

    def test_projects_resolve_from_checkout_instead_of_skill_location(self):
        version = "0.1.0-dev.20261109.0"
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            core_pkgver = version.replace("-", "_")
            for project in ("remya-core", "remya-settings", "remya-bar", "remya-launcher", "remya-screen-capture"):
                checkout = self.make_checkout(workspace, project, version)
                with patch("release_checks.Path.cwd", return_value=checkout):
                    self.assertEqual(repo_root(), checkout)
                self.assertEqual(app_id(checkout), project.replace("-", "_"))
                self.assertEqual(read_current_versions(checkout), (version,) * (4 if project == "remya-core" else 2))
                prepare_release.check_recipes(checkout)
                for suffix in ("", "-bin", "-git"):
                    pkgname = project + suffix
                    pkgbuild = render_pkgbuild(checkout, pkgname, version, "a" * 64, core_version=version)
                    self.assertIn(f"pkgname={pkgname}\n_app_id={project.replace('-', '_')}\n", pkgbuild)
                    self.assertIn(f"_upstream_ver={version}\npkgver={core_pkgver}\n", pkgbuild)
                    self.assertEqual(suffix == "-bin", "a" * 64 in pkgbuild)
                    if project != "remya-core":
                        self.assertIn(f"'remya-core>={core_pkgver}'", pkgbuild)
                        if suffix != "-bin":
                            self.assertIn(f"_core_ver={version}", pkgbuild)
                        with self.assertRaises(ValueError):
                            render_pkgbuild(checkout, pkgname, version, "a" * 64)

    def test_recipe_check_rejects_leftover_placeholders_and_bad_syntax(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self.make_checkout(Path(temporary), "remya-bar")
            common = root / "packaging/aur/common.PKGBUILD.in"
            valid = common.read_text()
            common.write_text(valid + "# @COMMON@\n")
            with self.assertRaisesRegex(RuntimeError, "Unrendered placeholder"):
                prepare_release.check_recipes(root)
            common.write_text(valid + "broken() {\n")
            with self.assertRaises(subprocess.CalledProcessError):
                prepare_release.check_recipes(root)

    def test_core_hash_covers_both_packages_for_every_dependent(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            core = self.make_checkout(workspace, "remya-core")
            for project in ("remya-settings", "remya-bar", "remya-launcher", "remya-screen-capture"):
                checkout = self.make_checkout(workspace, project)
                previous = sibling_core_sha256(checkout)
                for package in ("remya_client", "remya_ui", "remya_file_icons"):
                    source = core / f"packages/{package}/source.dart"
                    source.write_text(project)
                    current = sibling_core_sha256(checkout)
                    self.assertNotEqual(previous, current)
                    previous = current
                (core / "README.md").write_text(project)
                self.assertEqual(previous, sibling_core_sha256(checkout))
            (core / "packages/remya_ui/pubspec.yaml").unlink()
            with self.assertRaisesRegex(RuntimeError, "Remya Core"):
                sibling_core_sha256(checkout)

    def test_core_build_and_version_sync_use_rust_and_dart(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self.make_checkout(Path(temporary), "remya-core")
            bundle = release_bundle(root)
            bundle.mkdir(parents=True)
            for binary in ("remyad", "remya-core-update", "remya"):
                (bundle / binary).write_text(binary)
            with patch.object(prepare_release, "run") as run:
                prepare_release.sync_version_files(root, "0.2.0")
                self.assertEqual(set(read_current_versions(root)), {"0.2.0"})
                self.assertEqual(prepare_release.build_release(root), bundle_sha256(bundle, "remya_core"))
                commands = [call.args[0] for call in run.call_args_list]
                self.assertIn(["cargo", "build", "--locked", "--release", "-p", "remya_service", "-p", "remya_updates"], commands)
                self.assertIn(["fvm", "dart", "compile", "exe", "tool/remya_cli.dart", "-o", "target/release/remya"], commands)
                self.assertFalse(any(command[:3] == ["fvm", "flutter", "build"] for command in commands))
            before = bundle_sha256(bundle, "remya_core")
            (bundle / "unrelated-build-file").write_text("ignored")
            self.assertEqual(before, bundle_sha256(bundle, "remya_core"))
            (bundle / "remya-core-update").unlink()
            with self.assertRaisesRegex(RuntimeError, "Incomplete"):
                bundle_sha256(bundle, "remya_core")

    def populate_bundle(self, root):
        project = root.name
        name = project.replace("-", "_")
        files = ["tool/install.py", "LICENSE", "README.md", "assets/licenses/rust-dependencies.txt"]
        bundle = release_bundle(root)
        bundle.mkdir(parents=True)
        if project == "remya-core":
            files += ["packaging/top.remya.Core1.service", "packaging/50-top.remya.core.update.rules"]
            for binary in ("remyad", "remya-core-update", "remya"):
                (bundle / binary).write_text(binary)
            (bundle / "unrelated-build-file").write_text("must not be archived")
        else:
            files += [f"linux/packaging/top.remya.{name.removeprefix('remya_')}.desktop", "assets/icons/app_icon.svg"]
            for relative in (name, "lib/libapp.so", "data/flutter_assets/AssetManifest.bin"):
                target = bundle / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(relative)
            (bundle / "data/flutter_assets/version.json").write_text(
                json.dumps({"version": read_current_versions(root)[0]}))
            if project == "remya-settings":
                files += ["linux/packaging/top.remya.settings.appimage.desktop"]
            else:
                files += [f"linux/packaging/{project}.json"]
            if project == "remya-launcher":
                files += ["build/linux/x64/release/bundle/remya-launcher-clipboard"]
            if project == "remya-screen-capture":
                files += ["assets/licenses/material-symbols.txt", "lib/src/rust/capture/THIRD_PARTY_NOTICES.txt"]
        for relative in files:
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("fixture\n")

    def test_stale_about_version_blocks_packaging(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self.make_checkout(Path(temporary), "remya-bar", "0.2.0")
            self.populate_bundle(root)
            path = release_bundle(root) / "data/flutter_assets/version.json"
            path.write_text('{"version":"0.1.0"}')
            with self.assertRaisesRegex(RuntimeError, "Bundled app version '0.1.0' does not match '0.2.0'"):
                prepare_release.stage_release_artifacts(root, "0.2.0", {})

    @unittest.skipUnless(shutil.which("makepkg") and shutil.which("zstd"), "Arch packaging tools required")
    def test_fixture_archives_packages_and_candidate_guards(self):
        version = "0.2.0"
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            core = self.make_checkout(workspace, "remya-core", version)
            for project in ("remya-core", "remya-settings", "remya-bar", "remya-launcher", "remya-screen-capture"):
                with self.subTest(project=project):
                    root = core if project == "remya-core" else self.make_checkout(workspace, project, version)
                    self.populate_bundle(root)
                    name = app_id(root)
                    manifest = dict(app_id=name, version=version, bundle_sha256=bundle_sha256(release_bundle(root), name),
                                    source_sha256=prepare_release.source_sha256(root),
                                    candidate_source_sha256=prepare_release.candidate_source_sha256(root),
                                    skill_sha256=prepare_release.skill_sha256())
                    if project != "remya-core":
                        manifest.update(core_version=version, core_packages_sha256=sibling_core_sha256(root))
                    # Stage fixture bytes only; never build, install, or publish an application.
                    with patch.object(prepare_release, "install_staged_release") as install:
                        release = prepare_release.stage_release_artifacts(root, version, manifest)
                        install.assert_not_called()
                    installed = workspace / "installed" / project
                    installed.parent.mkdir(exist_ok=True)
                    if project == "remya-core":
                        installed.mkdir()
                        for binary in ("remyad", "remya-core-update", "remya"):
                            shutil.copy2(release_bundle(root) / binary, installed / binary)
                    else:
                        shutil.copytree(release_bundle(root), installed)
                    with patch.object(publish_release, "installed_bundle", return_value=installed):
                        publish_release.verify_prepared_state(root, version)
                    if project == "remya-bar":
                        self.check_benchmark_gate(root, version, installed)
                    if project == "remya-core":
                        # Exercise both reusing the archive and replacing a populated AUR staging tree.
                        with patch.object(prepare_release, "installed_bundle", return_value=installed):
                            archive = release / f"{name}-{version}-linux-x86_64.tar.zst"
                            old_hash = prepare_release.sha256_file(archive)
                            prepare_release.refresh_readme(root, version)
                            self.assertEqual(prepare_release.sha256_file(archive), old_hash)
                            (root / "README.md").write_text("Refreshed README\n")
                            prepare_release.refresh_readme(root, version)
                            self.assertNotEqual(prepare_release.sha256_file(archive), old_hash)
                            self.assertTrue(json.loads((release / "manifest.json").read_text())["readme_refreshed"])
                    self.assertEqual((release / "remya-core.install").is_file(), project == "remya-core")
                    self.assertIn(f"usr/share/licenses/{project}-bin/LICENSE", (release / "package-files.txt").read_text())
                    listing = subprocess.check_output(
                        ["tar", "--zstd", "-tf", str(release / f"{name}-{version}-linux-x86_64.tar.zst")], text=True)
                    self.assertNotIn("unrelated-build-file", listing)
                    if project != "remya-core":
                        changed = core / "packages/remya_file_icons/changed.dart"
                        changed.write_text(project)
                        with patch.object(publish_release, "installed_bundle", return_value=installed):
                            with self.assertRaisesRegex(RuntimeError, "Core packages changed"):
                                publish_release.verify_prepared_state(root, version)
                        with self.assertRaisesRegex(RuntimeError, "Core packages changed"):
                            prepare_release.refresh_readme(root, version)
                        changed.unlink()

    def check_benchmark_gate(self, root, version, installed):
        (root / "benchmark").mkdir()
        (root / "README.md").write_text("# Bar\n\n## ⌨️ Development\n\nBuild.\n")
        script = ("import json, pathlib, sys\npath = pathlib.Path(sys.argv[2])\n"
                  "path.parent.mkdir(parents=True, exist_ok=True)\n"
                  "path.write_text(json.dumps(dict(version='0.2.0', summary='Uses {0} MiB.', passed={1})))\n"
                  "sys.exit({2})\n")
        with (patch.object(prepare_release, "installed_bundle", return_value=installed),
              patch.object(publish_release, "installed_bundle", return_value=installed)):
            (root / "benchmark/run.py").write_text(script.format(900, False, 1))
            for step in (prepare_release.refresh_readme, prepare_release.run_benchmark):
                with self.assertRaisesRegex(RuntimeError, "benchmark"):
                    step(root, version)
            self.assertNotIn("Performance", (root / "README.md").read_text())
            for value in (200, 210):
                (root / "benchmark/run.py").write_text(script.format(value, True, 0))
                prepare_release.run_benchmark(root, version)
            self.assertEqual((root / "README.md").read_text(),
                             "# Bar\n\n## ⚡ Performance\n\n**v0.2.0**: Uses 210 MiB.\n\n"
                             "## ⌨️ Development\n\nBuild.\n")
            publish_release.verify_prepared_state(root, version)
            with self.assertRaisesRegex(RuntimeError, "benchmark phase"):
                publish_release.verify_benchmark(root, version, "another bundle")

    def test_aur_package_names_by_release_channel(self):
        self.assertTrue(is_dev_version("0.1.0-dev.20261109.0"))
        self.assertEqual(aur_package_names("remya-bar", "0.1.0-dev.20261109.0"), ("remya-bar-git",))
        self.assertFalse(is_dev_version("0.1.0"))
        self.assertEqual(aur_package_names("remya-bar", "0.1.0"), ("remya-bar", "remya-bar-bin"))
        self.assertEqual(aur_package_names("remya-settings", "0.1.0"), ("remya-settings", "remya-settings-bin"))

    def test_resolve_target_version_rejects_non_dev_suffixes(self):
        with tempfile.TemporaryDirectory() as temporary:
            checkout = Path(temporary)
            (checkout / "pubspec.yaml").write_text("name: remya_bar\nversion: 0.1.0-dev.20261109.0\n")
            (checkout / "Cargo.toml").write_text('[workspace.package]\nversion = "0.1.0-dev.20261109.0"\n')
            for invalid in ("0.1.0-alpha.0", "0.1.0-beta.2"):
                with self.assertRaises(ValueError):
                    resolve_target_version(checkout, invalid, bump=False, allow_stable=True)
            with self.assertRaises(ValueError):
                resolve_target_version(checkout, "0.1.0", bump=False, allow_stable=False)
            self.assertEqual(resolve_target_version(checkout, "0.1.0", bump=False, allow_stable=True), "0.1.0")

    def test_only_dev_builds_are_github_prereleases(self):
        for version, prerelease in (("0.1.0", False), ("0.1.0-dev.20261113.0", True)):
            with self.subTest(version=version), tempfile.TemporaryDirectory() as temporary:
                checkout = Path(temporary)
                (checkout / "pubspec.yaml").write_text("name: remya_settings\n")
                output = StringIO()
                with (
                    patch.object(sys, "argv", ["publish_release.py", "--version", version, "--dry-run"]),
                    patch.object(publish_release, "repo_root", return_value=checkout),
                    patch.object(publish_release, "verify_prepared_state",
                                 return_value=(checkout / "archive.tar.zst", {"base_commit": "HEAD"})),
                    patch.object(publish_release, "git", return_value=""),
                    patch.object(publish_release.subprocess, "run") as run,
                    redirect_stdout(output),
                ):
                    self.assertEqual(publish_release.main(), 0)
                    self.assertEqual(run.call_count, 1)
                command = next(line for line in output.getvalue().splitlines() if "gh release create" in line)
                self.assertEqual("--prerelease" in command.split(), prerelease)

    def test_capture_dev_waiver(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            root = self.make_checkout(workspace, "remya-screen-capture")
            plan = workspace / "plan.json"
            plan.write_text(json.dumps([dict(checkout=root.name, version="0.6.0-dev.20261214.0",
                                             skip_readme=True, skip_benchmark=True)]))
            entries = batch_release.load_plan(plan)
            with (patch.object(batch_release, "load_plan", return_value=entries),
                  patch.object(sys, "argv", ["batch_release.py", "check", str(plan)]),
                  patch.object(batch_release.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run):
                self.assertEqual(batch_release.main(), 0)
                self.assertIn("--skip-benchmark", run.call_args.args[0])

    def test_batch_orders_core_first_and_stops_on_failure(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            core = self.make_checkout(workspace, "remya-core")
            bar = self.make_checkout(workspace, "remya-bar")
            settings = self.make_checkout(workspace, "remya-settings")
            plan = workspace / "plan.json"
            plan.write_text(json.dumps([
                {"checkout": bar.name, "version": "0.2.0"},
                {"checkout": settings.name, "version": "0.1.0-dev.20261118.0"},
                {"checkout": core.name, "version": "0.2.0"},
            ]))
            # Patch the child runner without intercepting the git checks that load the plan.
            entries = batch_release.load_plan(plan)
            with (
                patch.object(batch_release, "load_plan", return_value=entries),
                patch.object(sys, "argv", ["batch_release.py", "prepare", str(plan)]),
                patch.object(batch_release.subprocess, "run", side_effect=[
                    subprocess.CompletedProcess([], 0), subprocess.CompletedProcess([], 12),
                ]) as run,
            ):
                self.assertEqual(batch_release.main(), 12)
            self.assertEqual([call.kwargs["cwd"] for call in run.call_args_list], [core, settings])
            self.assertIn("--allow-stable", run.call_args_list[0].args[0])
            self.assertNotIn("--allow-stable", run.call_args_list[1].args[0])

    def test_existing_release_is_verified_without_republishing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self.make_checkout(Path(temporary), "remya-bar")
            archive = root / "candidate.tar.zst"
            archive.write_bytes(b"reviewed archive")
            sums = root / "SHA256SUMS"
            sums.write_text("reviewed checksum file\n")
            destination = root / "download"
            destination.mkdir()
            release = {"tagName": "v0.2.0", "isDraft": False, "isPrerelease": False, "url": "release URL"}
            for path in (archive, sums):
                shutil.copyfile(path, destination / path.name)
            with (
                patch.object(publish_release, "release_info", return_value=release),
                patch.object(publish_release, "network") as network,
                patch.object(publish_release.subprocess, "run") as run,
            ):
                publish_release.publish_github(root, "v0.2.0", archive, ["create"], destination, None)
                run.assert_not_called()
                self.assertIn("download", network.call_args.args[0])
                (destination / archive.name).write_bytes(b"different archive")
                with self.assertRaisesRegex(RuntimeError, "Downloaded GitHub asset differs"):
                    publish_release.publish_github(root, "v0.2.0", archive, ["create"], destination, None)
                run.assert_not_called()

    def test_aur_version_comes_from_recipe_metadata_without_adding_epoch(self):
        old = "pkgbase = remya-bar-bin\n\tpkgver = 0.1.0\n\tpkgrel = 1\n\tepoch = 1\n"
        new = "pkgbase = remya-bar-bin\n\tpkgver = 0.2.0\n\tpkgrel = 1\n"
        self.assertEqual(publish_aur.package_version(old), "1:0.1.0-1")
        self.assertEqual(publish_aur.package_version(new), "0.2.0-1")

    def test_readme_multilang_configuration(self):
        self.assertEqual(
            [code for code, _ in LOCALIZED_READMES],
            ["zh-CN", "zh-TW", "ru", "de", "es", "ja"],
        )

    def test_readme_proposes_only_localized_corrections(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            subprocess.run(["git", "init", "-q", root], check=True)
            english = root / "README.md"
            english.write_text("# Application\n\nInstall version 0.1.0.\n")
            localized = root / "docs/README.de.md"
            localized.parent.mkdir()
            original = "# Anwendung\n\nVersion 0.1.0 installieren."
            localized.write_text(original)
            subprocess.run(["git", "add", "README.md", "docs"], cwd=root, check=True)
            subprocess.run(
                ["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                 "commit", "-qm", "README baseline"],
                cwd=root, check=True,
            )
            with (
                patch(
                    "update_readme.subprocess.check_output",
                    side_effect=lambda args, **_: subprocess.run(
                        args, cwd=root, text=True, capture_output=True, check=True
                    ).stdout,
                ),
                patch("update_readme.run_agy", return_value='[{"old":"0.1.0","new":"0.2.0"}]') as gemini,
                patch.object(sys, "argv", ["update_readme.py"]),
                redirect_stdout(StringIO()) as output,
            ):
                self.assertEqual(update_readme.main(), 0)
                gemini.assert_not_called()
                english.write_text(english.read_text().replace("0.1.0", "0.2.0"))
                self.assertEqual(update_readme.main(), 0)
                gemini.assert_called_once()

            self.assertEqual(localized.read_text(), original)
            self.assertEqual(list(localized.parent.iterdir()), [localized])
            subprocess.run(["git", "apply", "-"], cwd=root, input=output.getvalue(), text=True, check=True)
            self.assertEqual(localized.read_text(), original.replace("0.1.0", "0.2.0"))
            self.assertEqual(english.read_text(), "# Application\n\nInstall version 0.2.0.\n")

    def test_readme_rejects_ambiguous_and_overlapping_edits(self):
        with self.assertRaisesRegex(ValueError, "exactly once"):
            apply_replacements("v1 and v1", '[{"old":"v1","new":"v2"}]')
        with self.assertRaisesRegex(ValueError, "overlap"):
            apply_replacements("old file", '[{"old":"old file","new":"new"},{"old":"file","new":"archive"}]')

    def test_other_app_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            checkout = Path(temporary)
            (checkout / "pubspec.yaml").write_text("name: another_app\n")
            with self.assertRaisesRegex(RuntimeError, "Remya application checkout"):
                app_id(checkout)


if __name__ == "__main__":
    unittest.main()
