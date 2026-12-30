# SPDX-License-Identifier: AGPL-3.0-or-later
"""The random choices of a page: colors, places and patterns of its background.

They follow from one seed, which the page carries. Asked for again with that
seed (static/js/site/back.js), it makes the same choices, so a page that is
otherwise the same comes out the same."""

import random
import secrets

from flask import g, has_request_context, request


def seed():
    if "page_seed" not in g:
        asked = request.headers.get("X-Page-Seed", "")
        g.page_seed = (
            int(asked)
            if asked.isascii() and asked.isdigit() and len(asked) < 11
            else secrets.randbelow(10**10)
        )
    return g.page_seed


def chance():
    """Python's ``random``, or the one of the page being made."""
    if not has_request_context():
        return random
    if "page_chance" not in g:
        g.page_chance = random.Random(seed())
    return g.page_chance
