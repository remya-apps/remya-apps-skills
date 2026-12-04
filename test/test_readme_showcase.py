import base64
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/remya-readme/scripts"))

import showcase_check

PNG = base64.b64encode(b"\x89PNG\r\n\x1a\nfake").decode()


def adaptive(light: str = PNG, dark: str = PNG, media: bool = True) -> str:
    style = "<style>.d{display:none}@media (prefers-color-scheme:dark){.l{display:none}}</style>" if media else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="2" height="2">{style}'
        f'<image class="l" width="2" height="2" href="data:image/png;base64,{light}"/>'
        f'<image class="d" width="2" height="2" href="data:image/png;base64,{dark}"/></svg>'
    )


class ShowcaseCheckTest(unittest.TestCase):
    def app(self, readme: str, images: dict[str, str]) -> Path:
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (root / "README.md").write_text(readme)
        (root / "showcase/images").mkdir(parents=True)
        for name, svg in images.items():
            (root / "showcase/images" / name).write_text(svg)
        return root

    def test_accepts_referenced_adaptive_images(self):
        root = self.app('<img src="showcase/images/bar.svg">', {"bar.svg": adaptive()})
        self.assertEqual(showcase_check.check(root, root / "README.md"), [])

    def test_reports_missing_unused_and_malformed_images(self):
        root = self.app(
            '<img src="showcase/images/bar.svg"> ![x](showcase/images/gone.svg)',
            {"bar.svg": adaptive(media=False), "extra.svg": adaptive()},
        )
        problems = showcase_check.check(root, root / "README.md")
        self.assertEqual(
            problems,
            [
                "README.md: missing showcase/images/gone.svg",
                "showcase/images/bar.svg: missing the prefers-color-scheme switch",
                "showcase/images/extra.svg: not referenced by README.md",
            ],
        )

    def test_extract_writes_both_themes(self):
        root = self.app("", {"bar.svg": adaptive()})
        out = root / "view"
        showcase_check.extract([root / "showcase/images/bar.svg"], out)
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["bar-dark.png", "bar-light.png"])

    def test_rejects_a_single_theme(self):
        with self.assertRaisesRegex(ValueError, "one light and one dark"):
            showcase_check.embedded_pngs(adaptive().split('<image class="d"')[0] + "</svg>")


if __name__ == "__main__":
    unittest.main()
