# SPDX-License-Identifier: AGPL-3.0-or-later
"""How to join the whole marathon, from the lines of a list that belong to no
meeting: "Zoom ID: 812 3456 7890  Passcode: hope"."""

import re

from .. import links, platforms
from . import words

FIELDS = ("online_url", "online_id", "online_passcode")
CHATTY = 3  # a line with more words than this beside its link says something else too
_NAMED = re.compile(r"\b(zoom|teams)\b", re.I)


def read(line):
    """What a line says of joining online, or {}. A link counts only when it
    leads to a platform known here: the rest are web pages."""
    said = {k: v for k, v in words.read(line).items() if k in FIELDS}
    link = links.tidy(said.pop("online_url", ""))
    if link and platforms.of(link) is not platforms.OTHER:
        said["online_url"] = link
    if named := _NAMED.search(line):
        said["platform"] = named[1].lower()
    return said if said.keys() & set(FIELDS) else {}


def says_more(line):
    """Whether there is something in the line besides how to join."""
    return len(words.read(line).get("title", "").split()) > CHATTY


def together(said):
    """``(details or None, the lines not used)`` of ``[(line, what it says)]``.
    The first link and ID count, with what follows until another begins. A
    passcode with neither is no way to join."""
    out, others = {}, []
    for line, fields in said:
        if others or any(out.get(k, v) != v for k, v in fields.items() if k in FIELDS):
            others.append(line)
        else:
            out = {**fields, **out}
    if not out.get("online_url") and not out.get("online_id"):
        return None, [line for line, _fields in said]
    key = platforms.of(out.get("online_url"), out.get("platform")).key
    return {**{k: out.get(k, "") for k in FIELDS}, "platform": key}, others
