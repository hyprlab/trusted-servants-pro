# SPDX-License-Identifier: AGPL-3.0-or-later
"""Long lists that grow as the visitor scrolls (static/marathons/js/grow.js).
``?show=48`` is a list down to its 48th entry, so that coming back to the
page finds as much as was left; ``&after=24`` leaves out what the visitor's
page has already."""

from flask import request

STEP = 24
MOST = 2400  # in one answer; the rest follows on scrolling


def _number(name, default):
    raw = request.args.get(name, "")
    return min(int(raw), 1_000_000) if raw.isdecimal() and len(raw) < 9 else default


def part():
    """The part of a list to send: ``(after, how many)``."""
    after = _number("after", 0)
    return after, max(1, min(MOST, _number("show", STEP) - after))


def following(after, sent, total):
    """What comes after a part, for the ``grow`` macro; None at the end."""
    done = after + sent
    return {"after": done, "show": done + STEP, "total": total} if sent and done < total else None
