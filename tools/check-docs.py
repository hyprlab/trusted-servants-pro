#!/usr/bin/env python3
"""Check the documentation's shape and every link in it.

Run it after touching any .md. It is fast, has no dependencies, and a release
does not go out while it fails (docs/RELEASING.md).

  1. Every relative link and #anchor in the repository resolves.
  2. Every docs/*.md is listed in docs/README.md, so nothing becomes a file
     nobody will find.
  3. docs/ holds Markdown only; images belong under app/static/.
  4. The README stays a front door: at most README_MAX_LINES lines.
  5. CHANGELOG.md keeps an "## [Unreleased]" section, its version headings
     are valid SemVer, newest first, and none repeats.
  6. RELEASE_NOTES.md keeps an "## Unreleased" section, its newest version
     heading is the only one marked "(latest)", and versions never count up
     as you read down. Headings before 2.19.10 are older than these rules
     (ranges, "1.2", one repeat) and are only checked for order.
  7. The newest version in both files equals __version__ in app/version.py.
  8. On an edition's branch, 5 to 7 hold for the files in app/edition/ too.

Markdown that git ignores or excludes (CLAUDE.md is local only) is skipped.
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README_MAX_LINES = 200
SEMVER = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$"
)
LINK = re.compile(
    r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)|!\[[^\]]*\]\(([^)\s]+)\)|(?:src|href)=\"([^\"]+)\""
)
HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*#*$", re.M)
FENCE = re.compile(r"^```.*?^```", re.M | re.S)
INLINE_CODE = re.compile(r"(`+)[^`\n].*?\1")
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", ".claude", ".pytest_cache", "data", "temp"}
VERSION_FILE = ROOT / "app" / "version.py"
EDITION = ROOT / "app" / "edition"  # only on an edition's branch

problems: list[str] = []


def fail(message: str) -> None:
    problems.append(message)


def markdown_files() -> list[Path]:
    try:
        out = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "*.md"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.split()
        files = [ROOT / name for name in out]
    except (OSError, subprocess.CalledProcessError):
        files = list(ROOT.rglob("*.md"))  # not a git repository yet
    return sorted(
        p
        for p in files
        if p.exists() and p.name != "CLAUDE.md" and not SKIP_DIRS & set(p.relative_to(ROOT).parts)
    )


def slugify(heading: str) -> str:
    """GitHub's anchor rule: lower case, punctuation dropped, spaces to dashes."""
    text = re.sub(r"<[^>]+>|`", "", heading).strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


_anchor_cache: dict[Path, set[str]] = {}


def anchors(path: Path) -> set[str]:
    if path not in _anchor_cache:
        text = FENCE.sub("", path.read_text(encoding="utf-8"))
        seen: dict[str, int] = {}
        found = set()
        for heading in HEADING.findall(text):
            slug = slugify(heading)
            n = seen.get(slug, 0)
            found.add(slug if n == 0 else f"{slug}-{n}")
            seen[slug] = n + 1
        found |= set(re.findall(r'<a\s+(?:name|id)="([^"]+)"', text))
        _anchor_cache[path] = found
    return _anchor_cache[path]


def check_links(files: list[Path]) -> None:
    for path in files:
        rel = path.relative_to(ROOT)
        text = INLINE_CODE.sub("", FENCE.sub("", path.read_text(encoding="utf-8")))
        for groups in LINK.findall(text):
            target = next(g for g in groups if g)
            if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I):
                continue  # http:, https:, mailto: and friends
            head, _, fragment = target.partition("#")
            dest = path if not head else (path.parent / head).resolve()
            if not dest.exists():
                fail(f"{rel}: link to {head}, which does not exist")
                continue
            if fragment and dest.suffix == ".md" and fragment.lower() not in anchors(dest):
                fail(f"{rel}: #{fragment} is not a heading in {dest.relative_to(ROOT)}")


def check_docs_dir(files: list[Path]) -> None:
    docs = ROOT / "docs"
    if not docs.is_dir():
        return
    index = docs / "README.md"
    if not index.exists():
        fail("docs/README.md is missing; it is the index of docs/")
        return
    listed = index.read_text(encoding="utf-8")
    for path in sorted(p for p in files if p.parent == docs):
        if path.name != "README.md" and f"({path.name})" not in listed:
            fail(f"docs/{path.name} is not linked from docs/README.md")
    for path in docs.rglob("*"):
        if path.is_file() and path.suffix != ".md":
            fail(f"{path.relative_to(ROOT)}: docs/ holds Markdown only; images go under app/static/")


def check_readme() -> None:
    readme = ROOT / "README.md"
    if not readme.exists():
        fail("README.md is missing")
        return
    n = len(readme.read_text(encoding="utf-8").splitlines())
    if n > README_MAX_LINES:
        fail(f"README.md is {n} lines; the limit is {README_MAX_LINES}. Move the detail into docs/")


def sort_key(version: str):
    m = SEMVER.match(version)
    core = tuple(int(m.group(i)) for i in (1, 2, 3))
    if m.group(4) is None:
        return core + (1,)  # a release outranks its prereleases
    ids = tuple((0, int(x), "") if x.isdigit() else (1, 0, x) for x in m.group(4).split("."))
    return core + (0,) + ids


def check_changelog(folder: Path = ROOT) -> str | None:
    path = folder / "CHANGELOG.md"
    name = path.relative_to(ROOT)
    if not path.exists():
        fail(f"{name} is missing")
        return None
    text = path.read_text(encoding="utf-8")
    if not re.search(r"^## \[Unreleased\]\s*$", text, re.M):
        fail(f"{name} has no '## [Unreleased]' section")
    versions = []
    for heading in re.findall(r"^##\s+\[?([^\]\s]+)\]?", text, re.M):
        if heading == "Unreleased":
            continue
        if not SEMVER.match(heading):
            fail(f"{name}: '{heading}' is not a SemVer version")
        else:
            versions.append(heading)
    if len(set(versions)) != len(versions):
        fail(f"{name} has a version heading more than once")
    if versions != sorted(versions, key=sort_key, reverse=True):
        fail(f"{name} versions are not newest first")
    return versions[0] if versions else None


RN_HEADING = re.compile(r"^##\s+(\S+)(.*)$", re.M)
STRICT_FROM = (2, 19, 10)


def check_release_notes(folder: Path = ROOT) -> str | None:
    path = folder / "RELEASE_NOTES.md"
    name = path.relative_to(ROOT)
    if not path.exists():
        fail(f"{name} is missing")
        return None
    text = path.read_text(encoding="utf-8")
    if not re.search(r"^## Unreleased\s*$", text, re.M):
        fail(f"{name} has no '## Unreleased' section")
    headings = [(v, rest) for v, rest in RN_HEADING.findall(text) if v != "Unreleased"]
    if not headings:
        return None
    latest = [v for v, rest in headings if "(latest)" in rest]
    if latest != [headings[0][0]]:
        fail(
            f"{name}: only the newest heading ({headings[0][0]}) may say (latest); found it on {latest or 'none'}"
        )
    loose = lambda v: tuple(int(x) for x in re.findall(r"\d+", v)[:3])
    strict = []
    for v, rest in headings:
        if SEMVER.match(v) and sort_key(v)[:3] >= STRICT_FROM:
            strict.append(v)
        elif SEMVER.match(v) is None and loose(v) >= STRICT_FROM:
            fail(f"{name}: '{v}' is not a SemVer version")
    if len(set(strict)) != len(strict):
        fail(f"{name} has a version heading more than once")
    order = [loose(v) for v, _ in headings]
    if order != sorted(order, reverse=True):
        fail(f"{name} versions are not newest first")
    return headings[0][0]


def check_version(newest_changelog: str | None, newest_notes: str | None) -> None:
    m = re.search(r'^__version__\s*=\s*"([^"]+)"', VERSION_FILE.read_text(), re.M)
    if not m:
        fail("app/version.py has no __version__")
        return
    for name, newest in (("CHANGELOG.md", newest_changelog), ("RELEASE_NOTES.md", newest_notes)):
        if newest and m.group(1) != newest:
            fail(f"__version__ is {m.group(1)} but {name}'s newest section is {newest}")


def check_edition() -> None:
    if not EDITION.is_dir():
        return
    version = (EDITION / "VERSION").read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+-[a-z]+\.\d+", version):
        fail(f"app/edition/VERSION is '{version}', not X.Y.Z-name.N")
    for name, newest in (
        ("CHANGELOG.md", check_changelog(EDITION)),
        ("RELEASE_NOTES.md", check_release_notes(EDITION)),
    ):
        if newest and newest != version:
            fail(f"app/edition/VERSION is {version} but {name}'s newest section there is {newest}")


def main() -> int:
    files = markdown_files()
    check_links(files)
    check_docs_dir(files)
    check_readme()
    check_version(check_changelog(), check_release_notes())
    check_edition()
    if problems:
        for problem in problems:
            print(f"check-docs: {problem}", file=sys.stderr)
        print(f"check-docs: {len(problems)} problem(s)", file=sys.stderr)
        return 1
    print(f"check-docs: {len(files)} Markdown files, all good")
    return 0


if __name__ == "__main__":
    sys.exit(main())
