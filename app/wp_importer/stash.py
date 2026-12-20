# SPDX-License-Identifier: AGPL-3.0-or-later
"""The stash: short-lived JSON files, keyed by an opaque token, that carry
the parsed posts and the admin's mapping between wizard steps."""

import json
import os
import re
import time
import uuid

from flask import current_app

# ---------------------------------------------------------------------------
# Stash — short-lived JSON files keyed by an opaque token. Used to ferry
# parsed posts + admin mapping selections between wizard steps without
# pushing the whole payload through the form on every POST.
# ---------------------------------------------------------------------------


def _stash_dir():
    upload = current_app.config["UPLOAD_FOLDER"].rstrip("/")
    data_dir = os.path.dirname(upload)
    path = os.path.join(data_dir, "wp_import")
    os.makedirs(path, exist_ok=True)
    return path


def stash_save(token, payload):
    p = os.path.join(_stash_dir(), f"{token}.json")
    with open(p, "w") as f:
        json.dump(payload, f)
    return p


def stash_load(token):
    if not _valid_token(token):
        return None
    p = os.path.join(_stash_dir(), f"{token}.json")
    if not os.path.isfile(p):
        return None
    try:
        with open(p) as f:
            return json.load(f)
    except (ValueError, OSError):
        return None


def stash_delete(token):
    if not _valid_token(token):
        return
    p = os.path.join(_stash_dir(), f"{token}.json")
    if os.path.isfile(p):
        try:
            os.unlink(p)
        except OSError:
            pass


def stash_purge_old(max_age_seconds=86400):
    """Drop stash files older than 24h. Called opportunistically on
    every wizard entry so abandoned wizards don't accumulate."""
    d = _stash_dir()
    cutoff = time.time() - max_age_seconds
    try:
        for name in os.listdir(d):
            if not name.endswith(".json"):
                continue
            full = os.path.join(d, name)
            try:
                if os.path.getmtime(full) < cutoff:
                    os.unlink(full)
            except OSError:
                pass
    except OSError:
        pass


def new_token():
    return uuid.uuid4().hex


def _valid_token(token):
    return bool(token) and re.fullmatch(r"[a-f0-9]{16,64}", str(token)) is not None
