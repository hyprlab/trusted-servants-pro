# SPDX-License-Identifier: AGPL-3.0-or-later
"""Logs and metrics: the activity log, visitor and not-found events, and
dismissed notifications."""

from datetime import datetime

from .base import db


class NotificationDismissal(db.Model):
    """Per-user record that a derived notification has been cleared.

    The Notifications Center derives its items from live attention state
    (unread contact messages, submissions awaiting review) rather than from stored notification
    rows — so there's no event plumbing to maintain and items can never
    go stale. The only thing we persist is each user's *dismissals*,
    keyed by a stable string like ``contact_msg:42`` or
    ``pending_post:17``. "Uncleared" = current attention items the
    user hasn't dismissed; clearing one inserts a row here. A dismissal
    whose underlying item later resolves is pruned, so if the same key
    recurs (e.g. disk space runs low again) it surfaces fresh."""

    __tablename__ = "notification_dismissal"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    key = db.Column(db.String(128), nullable=False)
    dismissed_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    __table_args__ = (db.UniqueConstraint("user_id", "key", name="uq_notif_dismissal_user_key"),)


class ActivityLog(db.Model):
    """Append-only feed of user-driven write actions across the portal.

    Drives the User Log admin page. Each row captures who did what,
    against which entity, with a short human-readable summary and the
    request's source IP for audit. Reads are NOT logged — only saves
    / deletes / role-mutating actions and the auth events that bracket
    them. ``entity_type`` + ``entity_id`` are nullable for actions that
    don't bind to a specific record (e.g. login, settings save).

    Rows are never edited; they're inserted once and read by the user
    log UI. A small periodic cleanup (out of scope for the first cut)
    can prune rows older than the retention window if storage becomes
    a concern."""

    __tablename__ = "activity_log"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"), index=True)
    # Short snake_case verb identifying the action (``login``,
    # ``meeting.update``, ``library.delete``, …). Free-form on
    # purpose — formatting / icon lookup is done on the rendering
    # side from a small mapping table, with sensible fallbacks for
    # unknown verbs so adding new instrumentation never breaks the UI.
    action = db.Column(db.String(64), nullable=False, index=True)
    entity_type = db.Column(db.String(32))  # 'meeting', 'library', 'user', etc.
    entity_id = db.Column(db.Integer)
    # One-line human-readable summary surfaced in the timeline. Avoid
    # leaking secrets here — admin-visible only, but still public to
    # every admin so credentials, tokens, etc. should not appear.
    summary = db.Column(db.String(500))
    ip = db.Column(db.String(64))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)

    user = db.relationship("User", foreign_keys=[user_id])


class VisitorEvent(db.Model):
    """One row per anonymous page view on the public frontend.

    Logged-in users (anyone authenticated through the admin portal) are
    excluded from this table — these are visitor metrics, not staff
    metrics. The recording hook also skips asset requests, prefetches,
    obvious bot traffic, and HEAD/OPTIONS pings, so the row count tracks
    real human navigations on the public site.

    `visitor_hash` is a daily-rotating one-way hash of (IP, UA, salt) used
    to approximate "unique visitors" without storing the IP itself. The
    salt rotates each UTC day so the same hash can't be linked back to a
    person across days — the column is a privacy-preserving cardinality
    estimator, not a stable identifier.
    """

    __tablename__ = "visitor_event"
    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    # The path the visitor landed on (e.g. "/meetings", "/blog/foo"). Capped
    # at 500 chars to match the rest of the codebase's path columns.
    path = db.Column(db.String(500), nullable=False, index=True)
    # Flask endpoint name when resolvable (e.g. "frontend.meeting_detail").
    # Lets the metrics page bucket views by section without re-parsing the
    # path. Nullable for catch-all routes the router couldn't resolve.
    endpoint = db.Column(db.String(128), index=True)
    # The Referer header trimmed to its origin (scheme + host). Full URLs
    # would carry referral search terms / query strings we don't want to
    # store; the origin is enough for "where did this visitor come from"
    # reporting. None = direct / no referer.
    referrer_host = db.Column(db.String(255))
    # Parsed device class — one of "mobile" | "tablet" | "desktop" | "bot"
    # | "other". The bot bucket is mostly a backstop; the recording hook
    # already drops obvious crawlers before insert.
    device = db.Column(db.String(16), index=True)
    # Parsed browser family (e.g. "Chrome", "Safari", "Firefox", "Edge").
    browser = db.Column(db.String(32), index=True)
    # Parsed OS family (e.g. "macOS", "Windows", "iOS", "Android", "Linux").
    os = db.Column(db.String(32), index=True)
    # Daily-rotating one-way hash for unique-visitor approximation. Same
    # visitor on the same UTC day → same hash; same visitor the next day
    # → different hash. See VisitorEvent docstring above.
    visitor_hash = db.Column(db.String(32), index=True)
    # Stored separately from `created_at`'s indexed timestamp so the
    # metrics query can compute "today" / "yesterday" / "7d" buckets in
    # SQLite without a Python-side date conversion per row. Date-only,
    # UTC, format YYYY-MM-DD.
    day = db.Column(db.String(10), nullable=False, index=True)

    __table_args__ = (
        db.Index("ix_visitor_event_day_path", "day", "path"),
        db.Index("ix_visitor_event_day_visitor", "day", "visitor_hash"),
    )


class VisitorDay(db.Model):
    """The totals of a day whose visits are no longer kept one by one
    (app/visitor_history.py)."""

    __tablename__ = "visitor_day"
    day = db.Column(db.String(10), primary_key=True)  # YYYY-MM-DD, UTC
    views = db.Column(db.Integer, nullable=False, default=0)
    uniques = db.Column(db.Integer, nullable=False, default=0)


class NotFoundEvent(db.Model):
    """One row per public-frontend 404 — a URL a visitor requested that
    resolved to nothing (an unmatched route or a handler that aborted
    404). Powers Watchtower's "404s" tab so admins can spot broken
    inbound links, mistyped URLs, and pages that were renamed/removed
    without a redirect.

    Recorded from the global 404 errorhandler, but only for public-site
    paths (admin ``/tspro`` 404s are excluded) and only while the public
    frontend is enabled. Asset fetches and obvious bots are dropped
    before insert, mirroring ``VisitorEvent``.

    Unlike VisitorEvent, this table keeps the *full* referrer URL: the
    whole point of the tab is "which page links to this dead URL", and
    for internal broken links the referrer is our own site (which
    VisitorEvent deliberately discards). It's operational data, not
    cross-site tracking.
    """

    __tablename__ = "not_found_event"
    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    # The 404'd path (e.g. "/old-page", "/blog/deleted-post"). Capped at
    # 500 chars to match the rest of the codebase's path columns.
    path = db.Column(db.String(500), nullable=False, index=True)
    # Full Referer header (the page that linked here), truncated to 500.
    # None = direct hit / no referer.
    referrer = db.Column(db.String(500))
    # Referrer origin (scheme+host) for grouping external sources; None
    # for direct hits and same-host (internal) referrers.
    referrer_host = db.Column(db.String(255))
    # Parsed UA classification — same buckets as VisitorEvent.
    device = db.Column(db.String(16), index=True)
    browser = db.Column(db.String(32))
    os = db.Column(db.String(32))
    # Daily-rotating one-way hash for unique-visitor approximation. Same
    # privacy properties as VisitorEvent.visitor_hash.
    visitor_hash = db.Column(db.String(32), index=True)
    # Source IP. Unlike VisitorEvent we DO persist the IP for 404s —
    # 404 logs are an abuse-investigation surface (scanner traffic,
    # vulnerability probes, link-rot from a specific source). Same
    # justification as LoginFailure.ip and ActivityLog.ip. Admin-only
    # surface; index keeps the "all 404s from this IP" lookup cheap.
    ip = db.Column(db.String(45), index=True)
    # Date-only UTC bucket (YYYY-MM-DD) so the tab's today/7d/window
    # rollups run in SQLite without a per-row date conversion.
    day = db.Column(db.String(10), nullable=False, index=True)

    __table_args__ = (
        db.Index("ix_not_found_event_day_path", "day", "path"),
        db.Index("ix_not_found_event_path_ip", "path", "ip"),
    )
