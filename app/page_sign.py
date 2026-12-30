# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which pages of the Fellowship website a browser may show again as it left
them, when a visitor goes back.

Each of these pages carries a sign of its own contents. static/js/site/back.js
asks for the page once more and keeps the old one only while both have the same
sign, so whatever changed, from a meeting that opened to a word an admin
corrected, loads the page again."""

import re
import time
from hashlib import sha256

from flask import g, request, session
from flask_login import current_user

from . import page_cache

# Pages to read. Those made around a form, and lists of members, always load.
ENDPOINTS = {
    f"frontend.{name}"
    for name in (
        "announcement_detail",
        "announcements_list",
        "archive",
        "archive_detail",
        "blog_category_view",
        "blog_list",
        "blog_post_detail",
        "blog_tag_view",
        "event_detail",
        "events_list",
        "fellowships_list",
        "index",
        "literature_library",
        "meeting_detail",
        "meetings_list",
        "page_detail",
        "site_index",
        "stories_list",
        "story_detail",
    )
}
EMPTY = b'data-page-sign=""'  # frontend/base.html
# Different on every request, and never in sight.
PASSING = re.compile(rb'name="csrf_token" value="[^"]*"|data-ub-turn="[\d.]+"')
QUARTER = 900  # seconds: in every time zone, a day begins on one


def _is_to_read(response):
    if request.endpoint not in ENDPOINTS or request.method != "GET":
        return False
    if response.status_code != 200 or response.mimetype != "text/html" or response.is_streamed:
        return False
    return not (g.get("page_is_personal") or current_user.is_authenticated)


def _sign(body):
    # The visitor's session is part of it: the forms on a page only work with
    # the one they were made for.
    parts = (session.get("csrf_token", ""), int(time.time()) // QUARTER)
    return sha256(repr(parts).encode() + PASSING.sub(b"", body)).hexdigest()[:20].encode()


def put(response):
    """After a request: sign the page and let the browser keep it."""
    if not _is_to_read(response):
        return response
    body = response.get_data()
    if EMPTY not in body:
        return response
    response.set_data(body.replace(EMPTY, b'data-page-sign="' + _sign(body) + b'"', 1))
    return page_cache.may_come_back(response)
