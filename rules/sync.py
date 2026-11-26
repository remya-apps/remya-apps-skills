#!/usr/bin/env python3
"""Sync shared AGENTS.md rule blocks across Remya repositories."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

BEGIN_RE = re.compile(r"^<!--\s*BEGIN:remya-shared\s+profiles=([^\s>]+)\s*-->$")
BEGIN_PREFIX = "<!-- BEGIN:remya-shared"
END_MARKER = "<!-- END:remya-shared -->"
GENERATED_NOTICE = (
    "<!-- Generated from remya-apps-skills/rules/. "
    "Do not edit manually; run remya-apps-skills/rules/sync.py. -->"
)


class SyncError(ValueError):
    """Raised when a managed block or profile reference is invalid."""


def default_rules_dir() -> Path:
    return Path(__file__).resolve().parent


def discover_targets(rules_dir: Path) -> list[Path]:
    workspace_parent = rules_dir.resolve().parent.parent
    targets: list[Path] = []
    for candidate in sorted(workspace_parent.glob("remya-*")):
        agents_file = candidate / "AGENTS.md"
        if not agents_file.is_file():
            continue
        text = agents_file.read_text(encoding="utf-8")
        if BEGIN_PREFIX in text:
            targets.append(agents_file)
    return targets


def resolve_targets(raw_targets: list[str], rules_dir: Path) -> list[Path]:
    if not raw_targets:
        targets = discover_targets(rules_dir)
        if not targets:
            raise SyncError(
                f"No sibling remya-*/AGENTS.md files with '{BEGIN_PREFIX}' found."
            )
        return targets

    resolved: list[Path] = []
    for raw in raw_targets:
        path = Path(raw)
        if path.is_dir():
            path = path / "AGENTS.md"
        if not path.is_file():
            raise SyncError(f"Target AGENTS.md not found: {path}")
        resolved.append(path)
    return resolved


def load_profile(rules_dir: Path, name: str) -> str:
    if not name or "/" in name or "\\" in name or name in {".", ".."}:
        raise SyncError(f"Invalid profile name: '{name}'")
    profile_path = rules_dir / f"{name}.md"
    if not profile_path.is_file():
        raise SyncError(f"Unknown profile '{name}': {profile_path} does not exist")
    return profile_path.read_text(encoding="utf-8").strip()


def render_managed_block(profiles: list[str], rules_dir: Path) -> str:
    if not profiles:
        raise SyncError("Managed block must specify at least one profile")
    seen: set[str] = set()
    sections: list[str] = []
    for name in profiles:
        if name in seen:
            raise SyncError(f"Duplicate profile '{name}' in managed block")
        seen.add(name)
        sections.append(load_profile(rules_dir, name))

    body = "\n\n".join(sections)
    profile_list = ",".join(profiles)
    return (
        f"<!-- BEGIN:remya-shared profiles={profile_list} -->\n"
        f"{GENERATED_NOTICE}\n\n"
        f"{body}\n"
        f"{END_MARKER}"
    )


def render_agents_text(text: str, rules_dir: Path, source: Path) -> str:
    lines = text.splitlines(keepends=True)
    begin_idx: int | None = None
    end_idx: int | None = None
    profiles: list[str] = []

    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith(BEGIN_PREFIX):
            if begin_idx is not None:
                raise SyncError(f"{source}: multiple '{BEGIN_PREFIX}' markers found")
            match = BEGIN_RE.match(stripped)
            if not match:
                raise SyncError(
                    f"{source}:{idx + 1}: malformed BEGIN marker '{stripped}'"
                )
            raw_profiles = match.group(1)
            profiles = [p for p in raw_profiles.split(",") if p]
            if not profiles or any(p == "" for p in raw_profiles.split(",")):
                raise SyncError(
                    f"{source}:{idx + 1}: empty profile in '{stripped}'"
                )
            begin_idx = idx
        elif stripped == END_MARKER:
            if begin_idx is None:
                raise SyncError(
                    f"{source}:{idx + 1}: '{END_MARKER}' found before BEGIN marker"
                )
            if end_idx is not None:
                raise SyncError(f"{source}:{idx + 1}: multiple '{END_MARKER}' markers")
            end_idx = idx

    if begin_idx is None:
        raise SyncError(f"{source}: missing '{BEGIN_PREFIX} ... -->' marker")
    if end_idx is None:
        raise SyncError(f"{source}: missing '{END_MARKER}' marker")

    try:
        rendered_block = render_managed_block(profiles, rules_dir)
    except SyncError as exc:
        raise SyncError(f"{source}: {exc}") from exc

    trailing_newline = "\n" if lines[end_idx].endswith("\n") else ""
    before = "".join(lines[:begin_idx])
    after = "".join(lines[end_idx + 1 :])
    return f"{before}{rendered_block}{trailing_newline}{after}"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Sync shared AGENTS.md rule blocks from remya-apps-skills/rules/."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check whether targets are up to date without modifying files.",
    )
    parser.add_argument(
        "--rules-dir",
        type=Path,
        default=default_rules_dir(),
        help="Path to the directory containing shared rule markdown files.",
    )
    parser.add_argument(
        "targets",
        nargs="*",
        help="Target repositories or AGENTS.md files (defaults to sibling remya-* repos).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    rules_dir = args.rules_dir.resolve()
    if not rules_dir.is_dir():
        print(f"error: rules directory not found: {rules_dir}", file=sys.stderr)
        return 2

    try:
        targets = resolve_targets(args.targets, rules_dir)
    except SyncError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    drifted: list[Path] = []
    updated: list[Path] = []
    unchanged: list[Path] = []

    for target in targets:
        original = target.read_text(encoding="utf-8")
        try:
            rendered = render_agents_text(original, rules_dir, target)
        except SyncError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2

        if rendered != original:
            if args.check:
                drifted.append(target)
            else:
                target.write_text(rendered, encoding="utf-8")
                updated.append(target)
        else:
            unchanged.append(target)

    if args.check:
        if drifted:
            print("Drifted AGENTS.md files (run rules/sync.py to update):")
            for path in drifted:
                print(f"  - {path}")
            return 1
        print(f"All {len(unchanged)} AGENTS.md file(s) are up to date.")
        return 0

    for path in updated:
        print(f"updated: {path}")
    for path in unchanged:
        print(f"unchanged: {path}")
    print(f"Done ({len(updated)} updated, {len(unchanged)} unchanged).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
