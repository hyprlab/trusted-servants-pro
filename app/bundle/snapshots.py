# SPDX-License-Identifier: AGPL-3.0-or-later
"""The rollback snapshots: bundles of what the websites were before a staging
sync replaced one, in the data folder. An admin can import one again."""

import os
from datetime import datetime

from . import archive

KEPT = 10
_START, _END, _STAMP = "frontend-pre-sync-", ".zip", "%Y%m%d-%H%M%S"


def folder():
    return os.path.join(archive.data_dir(), "frontend-sync-snapshots")


def is_one(name):
    return name.startswith(_START) and name.endswith(_END)


def names():
    """Newest first."""
    if not os.path.isdir(folder()):
        return []
    return sorted((n for n in os.listdir(folder()) if is_one(n)), reverse=True)


def taken(name):
    """When it was taken, None when its name doesn't say."""
    try:
        return datetime.strptime(name[len(_START) : -len(_END)], _STAMP)
    except ValueError:
        return None


def take(listings=False):
    """Keep both websites as they are now, stories included, and before a pull
    that replaces them the listings too. Returns the snapshot's name; only the
    newest few stay."""
    os.makedirs(folder(), exist_ok=True)
    name = f"{_START}{datetime.utcnow():{_STAMP}}{_END}"
    archive.write(os.path.join(folder(), name), listings=listings)
    for old in names()[KEPT:]:
        archive.remove(os.path.join(folder(), old))
    return name
