#!/usr/bin/env python3
"""Check README showcase images, or extract their light and dark PNGs for review.

check:   every showcase image the README references exists, every committed
         image is referenced, and each SVG holds one light and one dark PNG
         switched by prefers-color-scheme.
extract: writes <name>-light.png and <name>-dark.png for viewing.
"""
from __future__ import annotations

import argparse
import base64
from pathlib import Path
import re
import sys

IMAGE_DIR = "showcase/images"
_REFERENCE = re.compile(r"(?<![\w/.-])" + re.escape(IMAGE_DIR) + r"/[\w./-]+\.svg")
_EMBEDDED = re.compile(r'<image class="([ld])"[^>]*href="data:image/png;base64,([^"]+)"')
_MEDIA = "@media (prefers-color-scheme:dark)"


def embedded_pngs(svg: str) -> dict[str, bytes]:
    """The light ("l") and dark ("d") PNGs of an adaptive SVG."""
    found: dict[str, bytes] = {}
    for theme, data in _EMBEDDED.findall(svg):
        if theme in found:
            raise ValueError(f"more than one {theme!r} image")
        found[theme] = base64.b64decode(data, validate=True)
    if set(found) != {"l", "d"}:
        raise ValueError("expected one light and one dark image")
    if _MEDIA not in svg:
        raise ValueError("missing the prefers-color-scheme switch")
    for png in found.values():
        if not png.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("embedded image is not a PNG")
    return found


def check(root: Path, readme: Path) -> list[str]:
    problems = []
    text = readme.read_text(encoding="utf-8")
    referenced = set(_REFERENCE.findall(text))
    for reference in sorted(referenced):
        if not (root / reference).is_file():
            problems.append(f"{readme.name}: missing {reference}")
    images = sorted((root / IMAGE_DIR).glob("*.svg"))
    for image in images:
        relative = image.relative_to(root).as_posix()
        if relative not in referenced:
            problems.append(f"{relative}: not referenced by {readme.name}")
        try:
            embedded_pngs(image.read_text(encoding="utf-8"))
        except ValueError as error:
            problems.append(f"{relative}: {error}")
    if not images:
        problems.append(f"{IMAGE_DIR}: no images")
    return problems


def extract(svgs: list[Path], out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for svg in svgs:
        pngs = embedded_pngs(svg.read_text(encoding="utf-8"))
        for theme, name in (("l", "light"), ("d", "dark")):
            (out / f"{svg.stem}-{name}.png").write_bytes(pngs[theme])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    check_parser = commands.add_parser("check", help="validate README references and SVGs")
    check_parser.add_argument("--root", type=Path, default=Path.cwd(), help="application checkout")
    check_parser.add_argument("--readme", default="README.md", help="README path relative to the root")
    extract_parser = commands.add_parser("extract", help="write the embedded PNGs")
    extract_parser.add_argument("svgs", type=Path, nargs="+")
    extract_parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    if args.command == "extract":
        try:
            extract(args.svgs, args.out)
        except ValueError as error:
            parser.error(str(error))
        return 0
    problems = check(args.root, args.root / args.readme)
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
