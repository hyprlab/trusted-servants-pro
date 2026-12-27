# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the content of a bundle refers to: uploaded files by their stored
name, fonts, icons and fellowship types by their id, and pages by their
address."""

import json
import re

from .. import websites

# Uploads are stored as 32 hex digits and an extension; those of a module's
# website may have its name in front.
_FRONT = "|".join(w.file_prefix for w in websites.added() if w.file_prefix)
_STORED = re.compile(rf"(?:{_FRONT})?[0-9a-f]{{32}}(?:\.[A-Za-z0-9]{{1,8}})?", re.IGNORECASE)
_CUSTOM = re.compile(r"custom:(\d+)")
_ADDRESS = re.compile(r"/[\w-]+/?")  # a page of the site
_SERVED = re.compile(r"/pub/(icon|font)/(\d+)")
# What a key says about the ids under it. "custom:<id>" is also how a form
# made by an admin is named, and those don't travel.
_KINDS = (("icon", "icon"), ("form", ""), ("font", "font"), ("typo", "font"), ("family", "font"))


def files(*values):
    """The stored names anywhere in ``values`` (text, JSON text or data). A
    match that is no file is left out when the zip is written."""
    found = set()
    for value in values:
        if value:
            found.update(_STORED.findall(value if isinstance(value, str) else json.dumps(value)))
    return found


def _kind(key, inherited):
    name = str(key).lower()
    return next((kind for part, kind in _KINDS if part in name), inherited)


def _text(value, change, kind):
    if value[:1] in ("{", "["):
        try:
            data = json.loads(value)
        except ValueError:
            return value
        new = visit(data, change, kind)
        return value if new == data else json.dumps(new)
    if _ADDRESS.fullmatch(value):
        return change("address", value)
    match = _CUSTOM.fullmatch(value)
    if match and kind:
        return f"custom:{change(kind, int(match[1]))}"
    return _SERVED.sub(lambda m: f"/pub/{m[1]}/{change(m[1], int(m[2]))}", value)


def _program(value, change):
    new = change("program", int(value)) if str(value or "").isdigit() else value
    return str(new) if isinstance(value, str) else new


def visit(value, change, kind=""):
    """A copy of ``value`` with each id or address it refers to replaced by
    ``change(kind, id)``; JSON kept as text is read and written back."""
    if isinstance(value, dict):
        return {
            k: _program(v, change) if k == "program_id" else visit(v, change, _kind(k, kind))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [visit(v, change, kind) for v in value]
    return _text(value, change, kind) if isinstance(value, str) else value


def moved(value, ids):
    """``value`` with the ids and addresses of this install. ``ids`` is, for
    each kind, the one a row has here by the one it had where the bundle was
    made."""
    return visit(value, lambda kind, old: ids.get(kind, {}).get(old, old))


def used(*values):
    """The ids of the fonts and icons that ``values`` refer to."""
    found = {"font": set(), "icon": set()}

    def note(kind, ref):
        found.setdefault(kind, set()).add(ref)
        return ref

    for value in values:
        visit(value, note)
    return found
