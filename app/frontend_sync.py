# SPDX-License-Identifier: AGPL-3.0-or-later
"""The staging sync, calling side: moves a website between this install and
the one it is paired with. The side that answers is
app/routes/frontend_sync_api.py.

What moves is the website that is on here: its design, menu, pages and files
(app/bundle/), never stories, users, meetings, libraries or the accounts of
groups. What groups post comes along with a pull, never with a push. The other
website of the install it lands on stays as it is, and so does which of the
two is on.

Two installs are paired by one secret kept on ``FrontendSyncPeer``
(app/models/backups.py), sent in the ``X-Frontend-Sync-Token`` header. Every
failure is a :class:`FrontendSyncError` whose message an admin can read."""

import contextlib
import time
from datetime import datetime

import requests
from flask import current_app

from . import websites
from .models import SiteSetting, db

# Network timeouts: (connect, read). The read leg is generous because a
# bundle with fonts / hero images can take a moment to build and stream.
_TIMEOUT = (10, 180)
_TOKEN_HEADER = "X-Frontend-Sync-Token"
# One retry for failures that happened before the request reached the peer
# (see ``_request``), after a short pause to let a cold resolver settle.
_RETRIES = 1
_RETRY_DELAY = 1.0


class FrontendSyncError(Exception):
    """A sync attempt failed; the message is safe to show an admin."""


def _endpoint(peer, path):
    """Absolute URL for one of the peer's frontend-sync endpoints."""
    base = (peer.base_url or "").strip().rstrip("/")
    if not base:
        raise FrontendSyncError("No peer base URL configured.")
    if not (base.startswith("http://") or base.startswith("https://")):
        raise FrontendSyncError("Peer base URL must start with http:// or https://")
    return f"{base}/api/v1/frontend-sync/{path}"


def _headers(peer):
    from .version import __version__

    token = peer.token
    if not token:
        raise FrontendSyncError("No shared sync token configured.")
    # Identify ourselves properly: a peer behind a CDN/WAF is far more
    # likely to challenge a bare ``python-requests`` user agent.
    return {_TOKEN_HEADER: token, "User-Agent": f"trusted-servants-pro/{__version__} (frontend-sync)"}


def _never_delivered(exc):
    """True when the request never made it onto the wire — a DNS lookup that
    failed or a connection that was never established. Retrying those is safe
    even for a POST, because the peer has not seen (let alone applied)
    anything. A TLS error is excluded: a bad certificate won't fix itself."""
    if isinstance(exc, requests.exceptions.ConnectTimeout):
        return True
    if isinstance(exc, requests.exceptions.SSLError):
        return False
    if not isinstance(exc, requests.exceptions.ConnectionError):
        return False
    try:
        from urllib3.exceptions import MaxRetryError, NewConnectionError
    except ImportError:  # pragma: no cover - urllib3 always ships with requests
        return False
    inner = exc.args[0] if exc.args else None
    if isinstance(inner, MaxRetryError):
        inner = inner.reason
    # NewConnectionError covers both "connection refused" and (via its
    # NameResolutionError subclass) a failed DNS lookup.
    if not isinstance(inner, NewConnectionError):
        return False
    # EAI_NONAME — the name definitively does not exist. That's a typo in the
    # peer URL, not a blip, so retrying only doubles the admin's wait. The
    # blip we *do* want to retry is EAI_AGAIN ("Temporary failure in name
    # resolution"), which is what a dropped resolver query looks like.
    text = str(inner)
    return not ("[Errno -2]" in text or "Name or service not known" in text)


def _request(method, url, **kw):
    """Issue one sync request, retrying once if the first attempt never
    reached the peer.

    Containerised installs resolve names through Docker's embedded DNS,
    which forwards to the host resolver over UDP; a cold cache plus one
    dropped packet is enough for a single lookup to time out. The dashboard
    widget pings on every page load, so that blip used to paint a perfectly
    healthy pairing as "Unreachable" until the admin re-tested by hand."""
    attempt = 0
    while True:
        try:
            return requests.request(method, url, **kw)
        except requests.exceptions.RequestException as exc:
            attempt += 1
            if attempt > _RETRIES or not _never_delivered(exc):
                raise
            current_app.logger.info("frontend-sync: retrying %s %s after %r", method, url, exc)
            # A retried upload must re-read its body from the start.
            for value in (kw.get("files") or {}).values():
                stream = value[1] if isinstance(value, tuple) else value
                if hasattr(stream, "seek"):
                    stream.seek(0)
            time.sleep(_RETRY_DELAY)


def _friendly_request_error(exc):
    # Log the raw exception: the admin-facing strings below are deliberately
    # vague, and a transient network fault is impossible to diagnose without
    # the underlying urllib3 detail.
    current_app.logger.warning("frontend-sync request failed: %r", exc)
    if isinstance(exc, requests.exceptions.SSLError):
        return "TLS/SSL error reaching the peer (check the certificate or use http:// for a trusted LAN)."
    if isinstance(exc, requests.exceptions.ConnectTimeout):
        return "Timed out connecting to the peer."
    if isinstance(exc, requests.exceptions.ReadTimeout):
        return "The peer took too long to respond."
    if isinstance(exc, requests.exceptions.ConnectionError):
        if "NameResolutionError" in repr(exc) or "Failed to resolve" in str(exc):
            return "Could not look up the peer's address (DNS lookup failed) — check the URL, or retry."
        return "Could not reach the peer (connection refused or host unreachable)."
    return f"Request to the peer failed: {exc}"


def _error_from_response(resp):
    """The error the other install gave, or what its status means."""
    detail = ""
    with contextlib.suppress(ValueError):
        body = resp.json()
        detail = (body.get("error") or "") if isinstance(body, dict) else ""
    if resp.status_code == 429:
        # Its own words read as if this side were locked out.
        return "Peer is rate-limiting sync attempts; try again in a few minutes."
    usual = {
        401: "Peer rejected the token (check it matches, and that the peer has inbound sync enabled).",
        404: "Peer does not expose the frontend-sync API (is it running this version?).",
    }
    return detail or usual.get(resp.status_code) or f"Peer returned HTTP {resp.status_code}."


def _call(method, peer, path, **kw):
    """The answer to a request that went well."""
    url, headers = _endpoint(peer, path), _headers(peer)
    try:
        resp = _request(method, url, headers=headers, timeout=_TIMEOUT, **kw)
    except requests.exceptions.RequestException as exc:
        raise FrontendSyncError(_friendly_request_error(exc)) from exc
    if resp.status_code != 200:
        raise FrontendSyncError(_error_from_response(resp))
    return resp


def _data(resp, otherwise):
    try:
        return resp.json()
    except ValueError as exc:
        raise FrontendSyncError(otherwise) from exc


def ping(peer):
    """Who answers there: ``{ok, app, version, format_version, name, site}``."""
    data = _data(
        _call("GET", peer, "ping"), "Peer responded but not with JSON. Is the URL the site's own address?"
    )
    if data.get("app") != "trusted-servants-pro":
        raise FrontendSyncError("That URL does not look like a Trusted Servants Pro install.")
    return data


def _ready(peer):
    """The website that is on here, and what the other install says about
    itself, once it is sure to know that website."""
    website = SiteSetting.query.first().website
    there = ping(peer)
    if (there.get("format_version") or 0) < website.needs_format:
        raise FrontendSyncError(
            f"The other install runs TS Pro {there.get('version')}, which can't sync the {website.label}. "
            "Update it first."
        )
    return website.kind, there


def _result(applied, snapshot, kind, there):
    """What was applied, with the website that shows there if it isn't the
    one that moved."""
    shows = there.get("site") or "fellowship"
    return {**applied, "site": kind, "snapshot": snapshot, "shows": "" if shows == kind else shows}


def pull_from_peer(peer):
    """Put the other install's website in place of this one, after keeping a
    snapshot of it."""
    from .bundle import archive, snapshots

    kind, there = _ready(peer)
    with archive.spare_file() as path:
        asked = {"site": kind, "listings": "1"}
        with _call("GET", peer, "pull", params=asked, stream=True) as resp, open(path, "wb") as out:
            _save(resp, out)
        snapshot = snapshots.take(listings=True)
        ok, applied = archive.apply(path)
    if not ok:
        raise FrontendSyncError(applied)
    peer.last_pulled_at = datetime.utcnow()
    db.session.commit()
    return _result(applied, snapshot, kind, there)


def _save(resp, out):
    try:
        for block in resp.iter_content(chunk_size=1024 * 1024):
            out.write(block)
    except requests.exceptions.RequestException as exc:
        raise FrontendSyncError(_friendly_request_error(exc)) from exc


def push_to_peer(peer):
    """Put this website in place of the other install's, which keeps a
    snapshot of its own first."""
    from .bundle import archive

    kind, there = _ready(peer)
    with archive.spare_file() as path:
        archive.write(path, (kind,), stories=False)
        with open(path, "rb") as fh:
            sent = {"archive": ("frontend-sync.zip", fh, "application/zip")}
            resp = _call("POST", peer, "push", files=sent)
    data = _data(resp, "Peer applied the bundle but returned an unreadable response.")
    if not data.get("ok"):
        raise FrontendSyncError(data.get("error") or "Peer rejected the bundle.")
    peer.last_pushed_at = datetime.utcnow()
    db.session.commit()
    return _result(data.get("applied") or {}, data.get("snapshot"), kind, there)


# What an admin reads after a sync, in this order.
_COUNTED = (
    ("pages", "page"),
    ("nav_items", "menu item"),
    ("programs", "fellowship type"),
    ("custom_layouts", "layout"),
    ("custom_fonts", "font"),
    ("custom_icons", "icon"),
    ("assets", "file"),
)


def _label(kind):
    website = websites.by_kind(kind)
    return website.label if website else "other website"


def _left(done, applied, website):
    """What to say of the listings a sync didn't move."""
    if website is None or not website.listings or any(key in applied for key, _ in website.sync_counts):
        return ""
    if done == "Pushed":
        return f" The {website.listings} on the live site stay as they are."
    return (
        f" The {website.listings} here stay as they are. To pull those too, update TS Pro on the live site."
    )


def report(done, applied, peer):
    """A sentence or two about a sync that went well."""
    website = websites.by_kind(applied["site"])
    counted = (*(website.sync_counts if website else ()), *_COUNTED)
    counts = [(applied.get(key), word) for key, word in counted]
    parts = ", ".join(f"{n} {word}{'' if n == 1 else 's'}" for n, word in counts if n) or "settings only"
    text = f"{done} the {_label(applied['site'])} ({parts})." + _left(done, applied, website)
    if applied.get("snapshot"):
        text += f" Rollback snapshot: {applied['snapshot']}."
    if applied["shows"]:
        text += f" {peer.label or 'The other install'} still shows its {_label(applied['shows'])}."
    return text
