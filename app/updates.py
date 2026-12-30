# SPDX-License-Identifier: AGPL-3.0-or-later
"""Releases on GitHub: where they are, and whether one is newer.

GitHub is asked only when an admin presses Check for updates in
Settings > About, never in the background.
"""

import re

import requests

from .version import EDITION

_REPO = "hyprlab/trusted-servants-pro"
SOURCE_URL = f"https://github.com/{_REPO}"
# The list rather than one version's page: a superseded patch's page is
# deleted when the next one ships, and an unreleased version has none.
RELEASES_URL = f"{SOURCE_URL}/releases"
ISSUES_URL = f"{SOURCE_URL}/issues"
RELEASE_NOTES_URL = f"{SOURCE_URL}/blob/" + (
    f"{EDITION}/app/edition/RELEASE_NOTES.md" if EDITION else "main/RELEASE_NOTES.md"
)

_VERSION = re.compile(r"v?(\d+)\.(\d+)\.(\d+)(?:-([a-z]+)\.(\d+))?")


def _read(version):
    """``(edition, sort key)``, or None for a tag that isn't a release. The
    edition is "" for TS Pro itself."""
    m = _VERSION.fullmatch(version)
    if not m:
        return None
    *core, edition, build = m.groups()
    return edition or "", (*map(int, core), int(build or 0))


def newer_than(current, tags):
    """The newest of ``tags`` when it is newer than ``current``, else None.
    Only releases of the same edition count."""
    mine = _read(current)
    if not mine:
        return None
    found = {tag: _read(tag) for tag in tags}
    newer = {tag: r[1] for tag, r in found.items() if r and r[0] == mine[0] and r[1] > mine[1]}
    return max(newer, key=newer.get).removeprefix("v") if newer else None


def check(current):
    """Ask GitHub for a release newer than ``current``. Raises
    ``requests.RequestException`` or ``ValueError`` when it can't say."""
    resp = requests.get(f"https://api.github.com/repos/{_REPO}/releases", timeout=10)
    resp.raise_for_status()
    return newer_than(current, [r["tag_name"] for r in resp.json()])
