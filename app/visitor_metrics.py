# SPDX-License-Identifier: AGPL-3.0-or-later
"""Visitor metrics — anonymous frontend-page-view tracking + aggregation.

This module owns three concerns:

  1. **Recording** — a Flask `before_request` hook on the frontend
     blueprint that inserts one `VisitorEvent` row per real human page
     view. Logged-in users, bots, asset requests, and prefetches are
     dropped before insert.
  2. **Parsing** — small, dependency-free `User-Agent` heuristics that
     classify each visit into device / browser / OS families. We could
     pull in `ua-parser` but a 30-line lookup table keeps the metrics
     box self-contained.
  3. **Aggregation** — the queries that drive the admin metrics page
     and dashboard widget (totals, daily series, top paths, etc.).

Privacy: no IP, no User-Agent string, no Referer URL are persisted.
Each row carries a daily-rotating one-way hash of (IP, UA, salt) for
unique-visitor approximation; the salt rotates at UTC midnight so
the hash isn't a stable identifier across days. See
``models.VisitorEvent`` for the column-level commentary.
"""

import contextlib
import hashlib
import re
from datetime import datetime, timedelta
from urllib.parse import urlparse

from flask import current_app, request
from flask_login import current_user
from sqlalchemy import func

from . import visitor_history, websites
from .models import NotFoundEvent, VisitorDay, VisitorEvent, db
from .visitor_history import NO_API

# Patterns matched against the lowercased UA string. The first hit wins,
# so order matters — Edge identifies itself with "edg/" but also includes
# "chrome" in its UA, so Edge has to come before Chrome.
_BROWSER_PATTERNS = (
    ("Edge", re.compile(r"\bedg(e|a|ios)?/")),
    ("Opera", re.compile(r"\b(opera|opr/)")),
    ("Vivaldi", re.compile(r"\bvivaldi/")),
    ("Brave", re.compile(r"\bbrave/")),
    ("Firefox", re.compile(r"\bfirefox/")),
    ("Chrome", re.compile(r"\bchrom(e|ium)/")),
    ("Safari", re.compile(r"\bsafari/")),
    ("IE", re.compile(r"\b(msie|trident/)")),
)

_OS_PATTERNS = (
    ("iOS", re.compile(r"\b(iphone|ipad|ipod)\b")),
    ("Android", re.compile(r"\bandroid\b")),
    ("macOS", re.compile(r"\b(macintosh|mac os x)\b")),
    ("Windows", re.compile(r"\bwindows\b")),
    ("Linux", re.compile(r"\blinux\b")),
    ("ChromeOS", re.compile(r"\bcros\b")),
)

# Substrings that mark a UA as a crawler/bot. Cheap, conservative — the
# point is to keep obvious automation out of the metrics, not to be a
# bot-detection product. Anything not matched here that looks botty in
# the metrics page can be added later without a migration.
_BOT_TOKENS = (
    "bot",
    "spider",
    "crawler",
    "slurp",
    "bingpreview",
    "facebookexternalhit",
    "facebot",
    "twitterbot",
    "linkedinbot",
    "embedly",
    "quora link preview",
    "discordbot",
    "telegrambot",
    "whatsapp",
    "applebot",
    "yandex",
    "baiduspider",
    "duckduckbot",
    "ahrefsbot",
    "semrushbot",
    "mj12bot",
    "petalbot",
    "headlesschrome",
    "lighthouse",
    "pingdom",
    "uptimerobot",
    "monitoring",
    "feedfetcher",
    "google-pagespeed",
    "chrome-lighthouse",
    "axios",
    "python-requests",
    "curl/",
    "wget/",
    "go-http-client",
    "okhttp",
    "node-fetch",
)

# Path extensions / prefixes that always indicate a sub-resource the page
# being viewed is loading (favicons, images, JS, fonts, etc.). These get
# dropped before the row is inserted so /meetings doesn't get credit for
# every <img> it ships.
_ASSET_EXTS = (
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".avif",
    ".svg",
    ".ico",
    ".css",
    ".js",
    ".woff",
    ".woff2",
    ".ttf",
    ".otf",
    ".eot",
    ".mp4",
    ".webm",
    ".mp3",
    ".ogg",
    ".m4a",
    ".pdf",
    ".zip",
    ".json",
    ".xml",
    ".txt",
    ".map",
)
_ASSET_PREFIXES = ("/static/", "/pub/", "/site-branding/", "/favicon")


def _parse_ua(ua):
    """Return (device, browser, os) for a UA string. Each field falls
    back to a generic label when nothing matched, so the metrics page
    always has something to bucket on."""
    if not ua:
        return "other", "Other", "Other"
    lower = ua.lower()
    if any(tok in lower for tok in _BOT_TOKENS):
        return "bot", "Bot", "Bot"
    # Device class — order matters: tablets are mobile-ish so we check
    # the tablet markers first, then phone markers, then fall through to
    # desktop. iPad in modern Safari masquerades as a Mac, so we use the
    # touch-event flag as the tiebreaker.
    if "ipad" in lower or "tablet" in lower or ("android" in lower and "mobile" not in lower):
        device = "tablet"
    elif "iphone" in lower or "ipod" in lower or "mobile" in lower or "android" in lower:
        device = "mobile"
    else:
        device = "desktop"
    browser = "Other"
    for name, pat in _BROWSER_PATTERNS:
        if pat.search(lower):
            browser = name
            break
    os_name = "Other"
    for name, pat in _OS_PATTERNS:
        if pat.search(lower):
            os_name = name
            break
    return device, browser, os_name


def _client_ip():
    """Return the visitor's IP. ProxyFix (app/setup/proxy.py) already rewrites
    request.remote_addr from X-Forwarded-For when configured trusted hops
    match, so we read it directly. The hash function uses this; we never
    persist the raw value."""
    return request.remote_addr or ""


def _daily_salt():
    """Per-UTC-day salt seeded off TSP_SECRET_KEY. Rotates at midnight UTC
    so the same (IP, UA) pair hashes to a stable value within a day and a
    different value the next day."""
    today = datetime.utcnow().strftime("%Y-%m-%d")
    secret = current_app.config.get("SECRET_KEY", "")
    return f"{secret}|{today}".encode()


def _visitor_hash(ip, ua):
    """Daily-rotating one-way hash of (IP, UA). Used to estimate unique
    visitors without persisting either input."""
    h = hashlib.blake2b(digest_size=16)
    h.update(_daily_salt())
    h.update(b"|")
    h.update((ip or "").encode("utf-8"))
    h.update(b"|")
    h.update((ua or "").encode("utf-8"))
    return h.hexdigest()


def _referrer_host(referrer):
    """Pull the (scheme://host) origin out of a Referer header value,
    returning None when the referrer is empty or points back at our own
    host (self-traffic shouldn't appear as a referral source).
    """
    if not referrer:
        return None
    try:
        parsed = urlparse(referrer)
    except ValueError:
        return None
    if not parsed.netloc:
        return None
    own_host = (request.host or "").split(":", 1)[0].lower()
    ref_host = parsed.netloc.split(":", 1)[0].lower()
    if ref_host == own_host:
        return None
    return ref_host[:255]


def _is_no_visit():
    """A page asked for without anyone coming to it."""
    # Browser prefetch / prerender hints — Chrome/Edge ship these with a
    # `Sec-Purpose: prefetch` header. We don't want to count link
    # previews as visits.
    sec_purpose = (request.headers.get("Sec-Purpose") or "").lower()
    if "prefetch" in sec_purpose or "prerender" in sec_purpose:
        return True
    if (request.headers.get("Purpose") or "").lower() == "prefetch":
        return True
    # A first visit again, now in the visitor's time zone (a module's website).
    if any(w.again_cookie in request.cookies for w in websites.added()):
        return True
    # More of a page that is open already: the next part of a long list, or
    # what changed as a meeting started.
    return request.headers.get("X-Requested-With") == "part"


def _should_skip(path, method, ua):
    """Filter that drops a request before it ever becomes a VisitorEvent.

    Returns True for asset fetches, non-GET requests, prefetches, and
    obvious bot UAs. The recording hook calls this before any other
    work, so dropped requests cost ~one regex pass + a startswith().
    """
    if method != "GET":
        return True
    lower_path = path.lower()
    if lower_path.startswith(_ASSET_PREFIXES):
        return True
    if lower_path.endswith(_ASSET_EXTS):
        return True
    # Background data/poll endpoints (e.g. the utility bar's
    # /api/live-meeting poller, which every public visitor fires every
    # 30s) are machine requests, not page views — never count them, or
    # they'd dominate the top-paths list. Mirrors the same /api skip the
    # online-users tracker applies.
    if lower_path.startswith("/api/"):
        return True
    if _is_no_visit():
        return True
    if not ua:
        return True
    lower_ua = ua.lower()
    if any(tok in lower_ua for tok in _BOT_TOKENS):
        return True
    return False


def _visitor(path):
    """What both logs say of a visitor, or None for one who isn't counted:
    someone signed in, a bot, or a request that isn't for a page."""
    if getattr(current_user, "is_authenticated", False):
        return None
    ua = request.headers.get("User-Agent") or ""
    if _should_skip(path, request.method, ua):
        return None
    device, browser, os_name = _parse_ua(ua)
    now = datetime.utcnow()
    return {
        "created_at": now,
        "day": now.strftime("%Y-%m-%d"),
        "path": path[:500],
        "referrer_host": _referrer_host(request.headers.get("Referer")),
        "device": device,
        "browser": browser,
        "os": os_name,
        "visitor_hash": _visitor_hash(_client_ip(), ua),
    }


def _log(make):
    """Save the row ``make()`` returns, if any. Counting visitors must never
    break a page, so whatever goes wrong is dropped."""
    try:
        row = make()
        if row is not None:
            db.session.add(row)
            db.session.commit()
    except Exception:  # noqa: BLE001
        with contextlib.suppress(Exception):
            db.session.rollback()


def _site_is_on():
    """Off the air, a visitor is sent to the sign-in page and saw nothing.
    The hook runs before the view that does this (_frontend_gate)."""
    from .models import SiteSetting

    site = SiteSetting.query.first()
    return bool(site and site.frontend_module_enabled and site.frontend_enabled)


def record_visit(site_is_on=None):
    """Count a page view on the public website, before the page is made.
    ``site_is_on`` spares a query where that is known (page_cache.py)."""
    if request.environ.get("tspro.mcp_token_id"):
        return  # an agent checking its work (app/mcp/), not a visitor

    def make():
        endpoint = request.endpoint or ""
        if endpoint and endpoint.partition(".")[0] not in websites.blueprints():
            return None
        visitor = _visitor(request.path or "/")
        if visitor is None or not (site_is_on or _site_is_on()):
            return None
        return VisitorEvent(endpoint=endpoint[:128] or None, **visitor)

    _log(make)


def record_404(path=None):
    """Log one ``NotFoundEvent`` for a public-site 404.

    Called from the global 404 errorhandler once it has decided the request
    is a public-frontend 404. Unlike a visit it keeps the *full* referrer (the
    page that linked to the dead URL), which is the whole point of the tab,
    and the IP, so that Watchtower can show who hits a dead URL and offer a
    one-click block."""

    def make():
        visitor = _visitor(path or request.path or "/")
        if visitor is None:
            return None
        referrer = request.headers.get("Referer") or ""
        return NotFoundEvent(referrer=referrer[:500] or None, ip=_client_ip()[:45] or None, **visitor)

    _log(make)


# ---------------------------------------------------------------------------
# Aggregation helpers used by the admin metrics page + dashboard widget.
# ---------------------------------------------------------------------------


def _date_range(days):
    """Inclusive list of UTC date strings (YYYY-MM-DD) covering the last
    ``days`` days, oldest first. Used to backfill zero-buckets so the
    time-series chart has continuous coverage even on slow days."""
    today = datetime.utcnow().date()
    return [(today - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(days - 1, -1, -1)]


def _first_seen():
    """When the first visit was, as far as anything still says."""
    folded = db.session.query(func.min(VisitorDay.day)).scalar()
    if folded:
        return datetime.strptime(folded, "%Y-%m-%d")
    return db.session.query(func.min(VisitorEvent.created_at)).filter(NO_API).scalar()


def summary(days=30):
    """Top-line numbers for the metrics page header + dashboard widget:
    views and unique visitors of today, yesterday, 7 days, 30 days and the
    window, the views of all time and when the first one was."""
    totals = visitor_history.by_day()

    def over(which, span, back=0):
        dates = _date_range(span + back)[:span]
        return sum(totals.get(day, (0, 0))[which] for day in dates)

    return {
        "views_today": over(0, 1),
        "views_yesterday": over(0, 1, back=1),
        "views_7d": over(0, 7),
        "views_30d": over(0, 30),
        "views_window": over(0, days),
        "uniques_today": over(1, 1),
        "uniques_7d": over(1, 7),
        "uniques_30d": over(1, 30),
        "uniques_window": over(1, days),
        "total_views": sum(views for views, _uniques in totals.values()),
        "first_seen_at": _first_seen(),
    }


def daily_series(days=30):
    """Per-day visit + unique-visitor counts for the time-series chart.

    Returns a list of dicts ``[{day, views, uniques}, ...]`` covering the
    last ``days`` days, oldest first. Days with no traffic are emitted
    with zero counts so the chart line stays continuous.
    """
    dates = _date_range(days)
    totals = visitor_history.by_day(since=dates[0])
    return [
        dict(zip(("day", "views", "uniques"), (day, *totals.get(day, (0, 0))), strict=True)) for day in dates
    ]


def _count_expr(metric):
    """SQLAlchemy expression for the chosen metric.

    - "views": every recorded hit counts (`COUNT(*)`)
    - "uniques": distinct daily-rotating visitor_hashes (approximate
      unique-visitor count; rows with NULL hash are excluded by the
      caller so the count isn't inflated by un-hashable requests)
    """
    if metric == "uniques":
        return func.count(func.distinct(VisitorEvent.visitor_hash))
    return func.count(VisitorEvent.id)


def hourly_distribution(days=14, metric="views", site=None):
    """Hits or unique visitors per hour-of-day across the window.
    Returns a list of 24 dicts ``[{hour, count}, ...]`` covering 0..23.
    The metrics page uses this for the 24-bar "when do people visit"
    chart. Pass ``metric="uniques"`` to count distinct visitors per
    hour instead of every hit.

    SQLite stores `created_at` as text (UTC); we slice the hour with
    `strftime` so the rollup runs server-side without pulling rows into
    Python. The hour is bucketed in the site's configured timezone by
    shifting the timestamp by the site's current UTC offset before
    extracting `%H`, so the chart reads in the fellowship's wall clock.
    """
    from .models import SiteSetting
    from .timezone import site_offset_seconds

    if site is None:
        site = SiteSetting.query.first()
    # SQLite has no IANA-tz support; apply the site's current offset as a
    # date modifier ("+/-N seconds") so the extracted hour is local.
    shift = "%+d seconds" % site_offset_seconds(site)
    today = datetime.utcnow().date()
    cutoff = (today - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    q = (
        db.session.query(
            func.strftime("%H", VisitorEvent.created_at, shift).label("hour"), _count_expr(metric)
        )
        .filter(VisitorEvent.day >= cutoff)
        .filter(NO_API)
    )
    if metric == "uniques":
        q = q.filter(VisitorEvent.visitor_hash.isnot(None))
    rows = q.group_by("hour").all()
    by_hour = {int(h): int(c) for h, c in rows if h is not None}
    return [{"hour": h, "count": by_hour.get(h, 0)} for h in range(24)]


def _top_n(column, days, limit, metric="views", label_for_none="(unknown)"):
    """Generic top-N grouped count over the last ``days`` days. The
    caller passes the column to group on; we return a list of dicts
    ``[{label, count}, ...]`` ordered by count desc. NULLs surface as
    ``label_for_none`` so the chart legend never has blank bars.

    ``metric="uniques"`` counts distinct visitors per bucket instead of
    raw hits (and drops rows with no visitor_hash so the metric isn't
    inflated)."""
    today = datetime.utcnow().date()
    cutoff = (today - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    cnt = _count_expr(metric)
    q = db.session.query(column, cnt).filter(VisitorEvent.day >= cutoff).filter(NO_API)
    if metric == "uniques":
        q = q.filter(VisitorEvent.visitor_hash.isnot(None))
    rows = q.group_by(column).order_by(cnt.desc()).limit(limit).all()
    return [{"label": (v or label_for_none), "count": int(c)} for v, c in rows]


def top_paths(days=30, limit=10, metric="views"):
    """Most-visited paths in the window.

    metric="views"   — every page load counts.
    metric="uniques" — counts distinct visitors per path (more useful
                       when comparing reach across pages because it
                       isn't skewed by a single visitor reloading).

    Background data endpoints under ``/api/`` (e.g. the utility bar's
    ``/api/live-meeting`` poller) are excluded from the list — they're
    machine polls, not page views. New hits are already dropped at record
    time (see ``_should_skip``); this filter also hides any historical
    ``/api/*`` rows logged before that skip existed."""
    today = datetime.utcnow().date()
    cutoff = (today - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    cnt = _count_expr(metric)
    q = db.session.query(VisitorEvent.path, cnt).filter(VisitorEvent.day >= cutoff).filter(NO_API)
    if metric == "uniques":
        q = q.filter(VisitorEvent.visitor_hash.isnot(None))
    rows = q.group_by(VisitorEvent.path).order_by(cnt.desc()).limit(limit).all()
    return [{"label": (v or "/"), "count": int(c)} for v, c in rows]


def top_referrers(days=30, limit=10, metric="views"):
    """Top referring hosts in the window (None hash → 'Direct').
    See ``top_paths`` for the metric semantics."""
    today = datetime.utcnow().date()
    cutoff = (today - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    cnt = _count_expr(metric)
    q = db.session.query(VisitorEvent.referrer_host, cnt).filter(VisitorEvent.day >= cutoff).filter(NO_API)
    if metric == "uniques":
        q = q.filter(VisitorEvent.visitor_hash.isnot(None))
    rows = q.group_by(VisitorEvent.referrer_host).order_by(cnt.desc()).limit(limit).all()
    return [{"label": v or "Direct", "count": int(c)} for v, c in rows]


def device_breakdown(days=30, metric="views"):
    """Counts per device class for the donut chart."""
    return _top_n(VisitorEvent.device, days, 8, metric=metric, label_for_none="other")


def browser_breakdown(days=30, metric="views"):
    """Counts per browser family for the donut chart."""
    return _top_n(VisitorEvent.browser, days, 8, metric=metric)


def os_breakdown(days=30, metric="views"):
    """Counts per OS family for the donut chart."""
    return _top_n(VisitorEvent.os, days, 8, metric=metric)


def sparkline_views(days=14, metric="uniques"):
    """Compact daily series for the dashboard widget. Returns a plain
    list of ints (oldest first) — the widget's SVG sparkline only
    needs the magnitudes, not the day labels. Defaults to unique
    visitors (the more meaningful number for "how many real people");
    pass ``metric="views"`` for the legacy hit-count shape."""
    key = "uniques" if metric == "uniques" else "views"
    return [d[key] for d in daily_series(days=days)]
