from pathlib import Path
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "rules"))

import sync  # noqa: E402


def _make_rules_dir(tmp_path: Path) -> Path:
    rules_dir = tmp_path / "remya-apps-skills" / "rules"
    rules_dir.mkdir(parents=True)
    (rules_dir / "base.md").write_text("## Base\n\n- Rule A\n", encoding="utf-8")
    (rules_dir / "rust.md").write_text("### Rust\n\n- Rule B\n", encoding="utf-8")
    return rules_dir


class SyncAgentsTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.tmp_path = Path(directory.name)

    def test_render_multiple_profiles_preserves_surrounding_text(self) -> None:
        rules_dir = _make_rules_dir(self.tmp_path)
        agents = self.tmp_path / "AGENTS.md"
        agents.write_text(
            "# App Rules\n\nCustom header.\n\n"
            "<!-- BEGIN:remya-shared profiles=base,rust -->\n"
            "old content\n"
            "<!-- END:remya-shared -->\n\n"
            "Custom footer.\n",
            encoding="utf-8",
        )

        rc = sync.main(["--rules-dir", str(rules_dir), str(agents)])
        assert rc == 0

        rendered = agents.read_text(encoding="utf-8")
        assert rendered.startswith("# App Rules\n\nCustom header.\n\n")
        assert rendered.endswith("\n\nCustom footer.\n")
        assert "## Base\n\n- Rule A\n\n### Rust\n\n- Rule B\n" in rendered
        assert "old content" not in rendered


    def test_check_mode_reports_drift_and_clean(self) -> None:
        rules_dir = _make_rules_dir(self.tmp_path)
        agents = self.tmp_path / "AGENTS.md"
        original = (
            "# App\n\n"
            "<!-- BEGIN:remya-shared profiles=base -->\n"
            "stale\n"
            "<!-- END:remya-shared -->\n"
        )
        agents.write_text(original, encoding="utf-8")

        assert sync.main(["--check", "--rules-dir", str(rules_dir), str(agents)]) == 1
        assert agents.read_text(encoding="utf-8") == original

        assert sync.main(["--rules-dir", str(rules_dir), str(agents)]) == 0
        assert sync.main(["--check", "--rules-dir", str(rules_dir), str(agents)]) == 0


    def test_invalid_markers_and_profiles_fail(self) -> None:
        rules_dir = _make_rules_dir(self.tmp_path)
        agents = self.tmp_path / "AGENTS.md"
        for content in (
            "<!-- BEGIN:remya-shared profiles=unknown -->\n<!-- END:remya-shared -->\n",
            "<!-- BEGIN:remya-shared profiles=base,base -->\n<!-- END:remya-shared -->\n",
            "<!-- BEGIN:remya-shared profiles=base -->\nmissing end\n",
            "<!-- BEGIN:remya-shared profiles= -->\n<!-- END:remya-shared -->\n",
        ):
            with self.subTest(content=content):
                agents.write_text(content, encoding="utf-8")
                self.assertEqual(sync.main(["--rules-dir", str(rules_dir), str(agents)]), 2)


    def test_sibling_autodiscovery(self) -> None:
        rules_dir = _make_rules_dir(self.tmp_path)

        managed_repo = self.tmp_path / "remya-alpha"
        managed_repo.mkdir()
        managed_agents = managed_repo / "AGENTS.md"
        managed_agents.write_text(
            "# Alpha\n\n<!-- BEGIN:remya-shared profiles=base -->\n<!-- END:remya-shared -->\n",
            encoding="utf-8",
        )

        unmanaged_repo = self.tmp_path / "remya-beta"
        unmanaged_repo.mkdir()
        unmanaged_agents = unmanaged_repo / "AGENTS.md"
        unmanaged_agents.write_text("# Beta\n\nStandalone.\n", encoding="utf-8")

        assert sync.main(["--rules-dir", str(rules_dir)]) == 0
        assert "## Base" in managed_agents.read_text(encoding="utf-8")
        assert unmanaged_agents.read_text(encoding="utf-8") == "# Beta\n\nStandalone.\n"
