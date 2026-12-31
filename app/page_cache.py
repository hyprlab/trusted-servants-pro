# SPDX-License-Identifier: AGPL-3.0-or-later
"""Finished pages of a public website that lets them be kept
(``Website.keeps_pages``), for up to half a minute.

Most visitors ask for the same few pages, so a worker keeps each one it
renders and sends it again. Only visitors who aren't signed in get a kept
page, and a page that says anything about its visitor is never kept.

A kept page is over at the next full minute, as meetings start and end on
one, and at once when something is saved: every worker sees the time of the
last save on a small file they share."""

import os
import threading
import time
from collections import OrderedDict

from flask import Response, current_app, g, request, session
from sqlalchemy import event

from . import cookie_compliance, visitor_metrics, websites
from .models import SiteSetting, db

KEEP = 30  # seconds
MOST = 16 * 1024 * 1024  # bytes a worker keeps
NEVER = ("/account", "/api/")
# Tables whose rows no page of the website shows; admins and visitors change
# them all the time.
UNSEEN = {
    "activity_log",
    "alert_group",
    "alert_group_user",
    "backup_run",
    "backup_target",
    "ip_block",
    "login_failure",
    "login_session",
    "not_found_event",
    "notification_dismissal",
    "password_reset_token",
    "runbook_account",
    "runbook_account_people",
    "runbook_change_news",
    "runbook_change_people",
    "runbook_page",
    "runbook_password_change",
    "runbook_payment",
    "runbook_people",
    "runbook_renewal",
    "runbook_version",
    "user",
    "visitor_day",
    "visitor_event",
}.union(*(website.unseen_tables for website in websites.added()))

_pages = OrderedDict()  # key -> (over at, last save, body)
_lock = threading.Lock()


# ———— The last save ————


def _stamp_file():
    return os.path.join(current_app.config["DATA_DIR"], ".last-save")


def last_save():
    """When something a page shows was last saved."""
    try:
        return os.stat(_stamp_file()).st_mtime_ns
    except OSError:
        return 0


def _note(session, tables):
    if not UNSEEN.issuperset(tables):
        session.info["pages_changed"] = True


@event.listens_for(db.session, "before_flush")
def _rows_change(session, *_):
    _note(session, {row.__tablename__ for row in (*session.new, *session.dirty, *session.deleted)})


@event.listens_for(db.session, "do_orm_execute")
def _many_rows_change(state):
    if not state.is_select and state.bind_mapper is not None:
        _note(state.session, {state.bind_mapper.local_table.name})


@event.listens_for(db.session, "after_commit")
def _saved(session):
    if session.info.pop("pages_changed", False):
        path, now = _stamp_file(), time.time_ns()
        with open(path, "a"):
            os.utime(path, ns=(now, now))


@event.listens_for(db.session, "after_soft_rollback")
def _not_saved(session, _previous):
    session.info.pop("pages_changed", None)


# ———— Pages ————


def personal():
    """This page depends on who asks for it: don't keep it."""
    g.page_key, g.page_is_personal = None, True


def _key():
    """What a page depends on besides the data, or None for a request that
    always gets a page of its own."""
    here = request.path
    if request.method != "GET" or request.blueprint not in websites.blueprints() or here.startswith(NEVER):
        return None
    if "Authorization" in request.headers or request.environ.get("tspro.mcp_token_id"):
        return None
    signed_in = current_app.config["REMEMBER_COOKIE_NAME"] in request.cookies
    if signed_in or not {"csrf_token"}.issuperset(session):
        return None
    modes = cookie_compliance.modes_for(request.headers)
    return request.url, *websites.page_cookies(), modes


def answer():
    """Before a request: the page as it was kept, or None."""
    g.page_key = key = _key()
    if key is None:
        return None
    g.page_start, g.page_save = time.time(), last_save()
    with _lock:
        until, save, body = _pages.get(key, (0, 0, b""))
    if save != g.page_save or g.page_start >= until:
        return None
    g.page_key, g.page_is_kept = None, True
    visitor_metrics.record_visit(site_is_on=True)
    return Response(body, mimetype="text/html")


def _is_for_all(response):
    if response.status_code != 200 or response.mimetype != "text/html" or response.is_streamed:
        return False
    if session.modified or "csrf_token" in g or "Set-Cookie" in response.headers:
        return False
    site = SiteSetting.query.first()
    return site is not None and site.website.keeps_pages


def may_come_back(response):
    """Let the browser show this page again when the visitor goes back to it.
    static/js/site/back.js checks then whether it is still right."""
    response.headers["Cache-Control"] = "private, no-cache"
    for name in ("Pragma", "Expires"):
        response.headers.pop(name, None)
    return response


def keep(response):
    """After a request: keep the page when it is the same for everyone."""
    if g.get("page_is_kept"):
        return may_come_back(response)
    key = g.get("page_key")
    if key is None or not _is_for_all(response):
        return response
    body, start = response.get_data(), g.page_start
    until = min(start + KEEP, (start // 60 + 1) * 60)
    with _lock:
        _pages.pop(key, None)
        _pages[key] = (until, g.page_save, body)
        size = sum(len(page[2]) for page in _pages.values())
        while size > MOST:
            size -= len(_pages.popitem(last=False)[1][2])
    return may_come_back(response)
