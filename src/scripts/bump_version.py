"""Check or bump the complydoc version across every file that carries it.

`src/complydoc/__init__.py` is the single source of truth for the package version,
but several manifests, docs, and extension files repeat it for external registries
and copy-paste examples. Run with `--check` in `make release-check` to verify all
of them agree, or pass a new `X.Y.Z` version to update every file together.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INIT_FILE = ROOT / "src/complydoc/__init__.py"
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")


@dataclass(frozen=True)
class VersionTarget:
    """One file and regex pattern whose capture group 2 holds the version."""

    relpath: str
    pattern: str
    expected_matches: int


TARGETS: tuple[VersionTarget, ...] = (
    VersionTarget(
        "src/complydoc/__init__.py",
        r'(__version__\s*=\s*")(\d+\.\d+\.\d+)(")',
        1,
    ),
    VersionTarget(
        "server.json",
        r'("version":\s*")(\d+\.\d+\.\d+)(")',
        2,
    ),
    VersionTarget(
        "server.json",
        r'(ghcr\.io/complydoc/complydoc:)(\d+\.\d+\.\d+)(")',
        1,
    ),
    VersionTarget(
        "mcpb/manifest.json",
        r'("version":\s*")(\d+\.\d+\.\d+)(")',
        1,
    ),
    VersionTarget(
        "mcpb/pyproject.toml",
        r'(version\s*=\s*")(\d+\.\d+\.\d+)(")',
        1,
    ),
    VersionTarget(
        "mcpb/pyproject.toml",
        r'(complydoc==)(\d+\.\d+\.\d+)(")',
        1,
    ),
    VersionTarget(
        "plugin/.claude-plugin/plugin.json",
        r'("version":\s*")(\d+\.\d+\.\d+)(")',
        1,
    ),
    VersionTarget(
        "plugin/.mcp.json",
        r'(complydoc\[ocr\]==)(\d+\.\d+\.\d+)(")',
        1,
    ),
    VersionTarget(
        "landing/src/links.ts",
        r'(export const VERSION = ")(\d+\.\d+\.\d+)(")',
        1,
    ),
    VersionTarget(
        "action.yml",
        r"(complydoc/complydoc@v|@v)(\d+\.\d+\.\d+)(\b)",
        2,
    ),
    VersionTarget(
        "README.md",
        r"(complydoc/complydoc@v)(\d+\.\d+\.\d+)(\b)",
        1,
    ),
    VersionTarget(
        "docs/guides/container.md",
        r"(ghcr\.io/complydoc/complydoc:|:)(\d+\.\d+\.\d+)(-names|`)",
        2,
    ),
    VersionTarget(
        "docs/guides/github-action.md",
        r"(complydoc/complydoc@v|`@v|installs )(\d+\.\d+\.\d+)(\b)",
        4,
    ),
)


def current_version() -> str:
    text = INIT_FILE.read_text(encoding="utf-8")
    match = re.search(r'__version__\s*=\s*"(\d+\.\d+\.\d+)"', text)
    if match is None:
        raise RuntimeError(f"could not read __version__ from {INIT_FILE}")
    return match.group(1)


def check_versions(expected: str) -> list[str]:
    problems: list[str] = []
    for target in TARGETS:
        path = ROOT / target.relpath
        if not path.is_file():
            problems.append(f"{target.relpath}: file not found")
            continue
        text = path.read_text(encoding="utf-8")
        matches = list(re.finditer(target.pattern, text))
        if len(matches) != target.expected_matches:
            problems.append(
                f"{target.relpath}: expected {target.expected_matches} version match(es), "
                f"found {len(matches)} for pattern {target.pattern!r}"
            )
            continue
        for match in matches:
            found = match.group(2)
            if found != expected:
                problems.append(f"{target.relpath}: has {found}, expected {expected}")
    return problems


def bump_versions(new_version: str) -> list[str]:
    updated: list[str] = []
    by_file: dict[str, list[VersionTarget]] = {}
    for target in TARGETS:
        by_file.setdefault(target.relpath, []).append(target)

    for relpath, targets in by_file.items():
        path = ROOT / relpath
        original = path.read_text(encoding="utf-8")
        text = original
        for target in targets:
            matches = list(re.finditer(target.pattern, text))
            if len(matches) != target.expected_matches:
                raise RuntimeError(
                    f"{relpath}: expected {target.expected_matches} match(es), found {len(matches)}"
                )
            text = re.sub(
                target.pattern,
                lambda m, ver=new_version: f"{m.group(1)}{ver}{m.group(3)}",
                text,
            )
        if text != original:
            path.write_text(text, encoding="utf-8")
            updated.append(relpath)
    return updated


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--check",
        action="store_true",
        help="Verify every versioned file matches src/complydoc/__init__.py.",
    )
    group.add_argument(
        "version",
        nargs="?",
        help="New X.Y.Z version to write across all versioned files.",
    )
    args = parser.parse_args(argv)

    if args.check:
        expected = current_version()
        problems = check_versions(expected)
        if problems:
            for item in problems:
                print(f"version mismatch: {item}", file=sys.stderr)
            return 1
        print(f"all versioned files agree on {expected}")
        return 0

    new_version = args.version
    if not SEMVER_RE.match(new_version):
        print(f"expected X.Y.Z version, got {new_version!r}", file=sys.stderr)
        return 2

    updated = bump_versions(new_version)
    problems = check_versions(new_version)
    if problems:
        for item in problems:
            print(f"post-bump mismatch: {item}", file=sys.stderr)
        return 1

    print(f"bumped {len(updated)} file(s) to {new_version}: {', '.join(updated)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
