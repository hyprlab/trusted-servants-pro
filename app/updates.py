# SPDX-License-Identifier: AGPL-3.0-or-later
"""Releases on GitHub: where they are, and whether one is newer.

GitHub is asked only when an admin presses Check for updates in
Settings > About, never in the background.
"""

import re

import requests

_REPO = "hyprlab/trusted-servants-pro"
SOURCE_URL = f"https://github.com/{_REPO}"
# The list rather than one version's page: a superseded patch's page is
# deleted when the next one ships, and an unreleased version has none.
RELEASES_URL = f"{SOURCE_URL}/releases"
ISSUES_URL = f"{SOURCE_URL}/issues"
RELEASE_NOTES_URL = f"{SOURCE_URL}/blob/main/RELEASE_NOTES.md"

_VERSION = re.compile(r"v?(\d+)\.(\d+)\.(\d+)")


def _rank(version):
    """A sort key, or None for a tag that isn't a stable version."""
    m = _VERSION.fullmatch(version)
    return tuple(map(int, m.groups())) if m else None


def newer_than(current, tags):
    """The newest of ``tags`` when it is newer than ``current``, else None."""
    newest = max((r for r in map(_rank, tags) if r), default=None)
    mine = _rank(current)
    if not newest or not mine or newest <= mine:
        return None
    return ".".join(map(str, newest))


def check(current):
    """Ask GitHub for a release newer than ``current``. Raises
    ``requests.RequestException`` or ``ValueError`` when it can't say."""
    resp = requests.get(f"https://api.github.com/repos/{_REPO}/releases", timeout=10)
    resp.raise_for_status()
    return newer_than(current, [r["tag_name"] for r in resp.json()])
