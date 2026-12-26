# SPDX-License-Identifier: AGPL-3.0-or-later
"""Watchtower pages: overview, visitors, 404s, access, deletes and
requests."""

from datetime import datetime, timedelta

from flask import flash, jsonify, redirect, render_template, request, url_for

from ..models import AccessRequest, Library, Meeting, PasswordResetToken, SiteSetting, UrlRedirect, User, db
from .core import admin_required, bp
from .form_submissions import _csv_cell
from .redirects import _normalize_redirect_pair

USER_LOG_PAGE_SIZE = 100


def _user_log_event_dict(ev, label_for):
    label, icon_name = label_for(ev.action)
    return {
        "id": ev.id,
        "action": ev.action,
        "label": label,
        "icon": icon_name,
        "summary": ev.summary or "",
        "ip": ev.ip or "",
        "entity_type": ev.entity_type or "",
        "entity_id": ev.entity_id,
        "created_at": ev.created_at,
        "user_id": ev.user_id,
        "username": (ev.user.username if ev.user else None),
    }


# ---- Watchtower: unified admin security + observability console ----------
#
# Five-tab dashboard that consolidates User Log, Delete Log, Access
# Requests, and Visitor Metrics into one admin-only surface and layers
# new security tools (anomaly detection, IP blocklist, failed-login
# leaderboard) on top. The legacy routes below still resolve so old
# bookmarks and inbound links don't 404; the sidebar surfaces only
# Watchtower.


def _visits_chart(daily):
    """Hits is the filled headline series; uniques rides as a dashed line
    on the SAME axis — never a second y-scale, which would let the two
    series be scaled into any relationship you like."""
    from .. import charts

    return charts.time_chart(
        daily,
        [
            {"key": "views", "name": "Hits", "color": "rgb(59,130,246)", "fill": True},
            {"key": "uniques", "name": "Unique visitors", "color": "rgb(16,185,129)", "dashed": True},
        ],
        label_key="day",
        label_fmt=_chart_day_label,
        width=900,
        height=240,
    )


def _fail_color(v):
    """Severity colouring lives with the chart, not the template: grey is
    ordinary noise, amber a cluster, red a run worth acting on."""
    if v > 10:
        return "rgb(220,38,38)"
    if v > 3:
        return "rgb(245,158,11)"
    return "rgb(148,163,184)"


def _failures_chart(hourly_fail):
    from .. import charts

    return charts.bar_chart(
        hourly_fail,
        value_key="count",
        label_key="hour",
        label_fmt=lambda h: (str(h)[-2:] + ":00") if h else "",
        color_fn=_fail_color,
        series_name="Attempts",
        width=900,
        height=200,
    )


@bp.route("/watchtower")
@admin_required
def watchtower():
    """Overview tab — KPI tiles, system metrics, anomaly callouts, the
    last 30 days of visitor traffic, the last 24 hours of failed-login
    attempts, top suspicious IPs, and recent admin activity. Polls
    nothing — every panel renders from a fresh DB read so a refresh
    always shows current state."""
    from .. import visitor_metrics
    from .. import watchtower as wt
    from ..timezone import site_tz_label

    site = SiteSetting.query.first()
    daily = visitor_metrics.daily_series(days=30)
    hourly_fail = wt.hourly_failed_logins(hours=24, site=site)
    return render_template(
        "watchtower/overview.html",
        active_tab="overview",
        kpis=wt.overview_kpis(),
        daily=daily,
        visits_chart=_visits_chart(daily),
        visits_peak=max([d["views"] for d in daily], default=0),
        fail_chart=_failures_chart(hourly_fail),
        total_fail_24h=sum(h["count"] for h in hourly_fail),
        tz_label=site_tz_label(site),
        hourly_fail=hourly_fail,
        anomalies=wt.anomaly_signals(),
        top_ips=wt.top_failed_login_ips(days=7, limit=10),
        recent=wt.recent_admin_activity(limit=12),
        active_sess=wt.active_sessions(minutes=60),
        system=wt.system_snapshot(),
        blocked=wt.blocked_ips(active_only=True),
        rc_abuse=wt.recovery_contact_abuse(active_only=True, limit=50),
    )


@bp.route("/watchtower/visitors")
@admin_required
def watchtower_visitors():
    """Frontend visitor analytics tab. Same data as the standalone
    /visitor-metrics page but rendered inside the Watchtower shell."""
    from .. import visitor_metrics as vm

    try:
        window = max(7, min(365, int(request.args.get("window", 30))))
    except (TypeError, ValueError):
        window = 30
    # We pre-compute both views + uniques sets so the client-side
    # metric toggle (Unique visitors ⇄ Hits) can flip instantly
    # without a round-trip. Rendering both sides server-side is cheap
    # — these are small lists. Browser + OS breakdowns were folded in
    # when /tspro/frontend/metrics was retired and its donuts moved
    # here.
    hourly_days = min(30, window)
    from ..timezone import site_tz_label

    site = SiteSetting.query.first()
    return render_template(
        "watchtower/visitors.html",
        active_tab="visitors",
        window=window,
        hr_days=hourly_days,
        tz_label=site_tz_label(site),
        windows=(7, 14, 30, 60, 90, 180, 365),
        summary=vm.summary(days=window),
        daily=vm.daily_series(days=window),
        hourly_views=vm.hourly_distribution(days=hourly_days, metric="views", site=site),
        hourly_uniques=vm.hourly_distribution(days=hourly_days, metric="uniques", site=site),
        # Big enough pool that the client-side "Show 30 more" expand
        # rarely runs out without paying for another round-trip.
        top_paths_views=vm.top_paths(days=window, limit=300, metric="views"),
        top_paths_uniques=vm.top_paths(days=window, limit=300, metric="uniques"),
        top_referrers_views=vm.top_referrers(days=window, limit=300, metric="views"),
        top_referrers_uniques=vm.top_referrers(days=window, limit=300, metric="uniques"),
        devices_views=vm.device_breakdown(days=window, metric="views"),
        devices_uniques=vm.device_breakdown(days=window, metric="uniques"),
        browsers_views=vm.browser_breakdown(days=window, metric="views"),
        browsers_uniques=vm.browser_breakdown(days=window, metric="uniques"),
        os_views=vm.os_breakdown(days=window, metric="views"),
        os_uniques=vm.os_breakdown(days=window, metric="uniques"),
    )


@bp.route("/watchtower/visitors.csv")
@admin_required
def watchtower_visitors_csv():
    """Comprehensive visitor-metrics export. Returns a single CSV
    grouped into labelled sections (Summary / Daily series / Hour of
    day / Top paths / Top referrers / Devices / Browsers / Operating
    systems) so an admin can drop it into Excel or Sheets and have
    every chart's underlying data without screen-scraping.

    Each breakdown carries BOTH `views` and `unique_visitors` columns
    so the spreadsheet user can sort/filter on whichever metric they
    prefer. Rows are unioned across the two rankings — a path that
    only appears in the hits-by-views top list still gets a row with
    its (smaller) unique-visitor count and vice versa.

    Window honors the standard `?window=N` param the visitors page
    uses; pool size for the top lists is capped at 300 to match the
    inline expandable lists' depth."""
    import csv as _csv
    from io import StringIO

    from flask import make_response

    from .. import visitor_metrics as vm

    try:
        window = max(7, min(365, int(request.args.get("window", 30))))
    except (TypeError, ValueError):
        window = 30
    hr_days = min(30, window)

    from ..timezone import site_tz_label

    site = SiteSetting.query.first()
    tz_label = site_tz_label(site)
    s = vm.summary(days=window)
    daily = vm.daily_series(days=window)
    hourly_v = vm.hourly_distribution(days=hr_days, metric="views", site=site)
    hourly_u = vm.hourly_distribution(days=hr_days, metric="uniques", site=site)

    def _merge(views_rows, uniques_rows):
        """Union two ranked breakdowns into one label -> {views, uniques}
        mapping, sorted by views desc with uniques as the tiebreaker.
        Preserves every label that appeared in either ranking."""
        m = {}
        for r in views_rows:
            m.setdefault(r["label"], {"views": 0, "uniques": 0})["views"] = r["count"]
        for r in uniques_rows:
            m.setdefault(r["label"], {"views": 0, "uniques": 0})["uniques"] = r["count"]
        return sorted(m.items(), key=lambda kv: (-kv[1]["views"], -kv[1]["uniques"], kv[0]))

    paths = _merge(
        vm.top_paths(days=window, limit=300, metric="views"),
        vm.top_paths(days=window, limit=300, metric="uniques"),
    )
    referrers = _merge(
        vm.top_referrers(days=window, limit=300, metric="views"),
        vm.top_referrers(days=window, limit=300, metric="uniques"),
    )
    devices = _merge(
        vm.device_breakdown(days=window, metric="views"), vm.device_breakdown(days=window, metric="uniques")
    )
    browsers = _merge(
        vm.browser_breakdown(days=window, metric="views"), vm.browser_breakdown(days=window, metric="uniques")
    )
    oses = _merge(
        vm.os_breakdown(days=window, metric="views"), vm.os_breakdown(days=window, metric="uniques")
    )

    buf = StringIO()
    w = _csv.writer(buf)
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")

    # File-level preamble. Comment-style first row keeps the file
    # human-readable; spreadsheet importers treat it as a single cell
    # in column A which is fine for context.
    w.writerow([f"# Visitor metrics — last {window} days — exported {now_str}"])
    w.writerow([])

    # ── Summary ────────────────────────────────────────────────────
    w.writerow(["## Summary"])
    w.writerow(["metric", "value"])
    for key, label in (
        ("views_today", "Views today"),
        ("views_yesterday", "Views yesterday"),
        ("views_7d", "Views (last 7d)"),
        ("views_30d", "Views (last 30d)"),
        ("views_window", f"Views (last {window}d)"),
        ("uniques_today", "Unique visitors today"),
        ("uniques_7d", "Unique visitors (last 7d)"),
        ("uniques_30d", "Unique visitors (last 30d)"),
        ("uniques_window", f"Unique visitors (last {window}d)"),
        ("total_views", "Total views (lifetime)"),
    ):
        w.writerow([label, s.get(key, 0)])
    if s.get("first_seen_at"):
        w.writerow(["First seen at", s["first_seen_at"].strftime("%Y-%m-%d %H:%M UTC")])
    w.writerow([])

    # ── Daily series ───────────────────────────────────────────────
    w.writerow(["## Daily series"])
    w.writerow(["day", "views", "unique_visitors"])
    for d in daily:
        w.writerow([d["day"], d["views"], d["uniques"]])
    w.writerow([])

    # ── Hour of day ────────────────────────────────────────────────
    w.writerow([f"## Hour of day ({tz_label}, last {hr_days}d)"])
    w.writerow(["hour", "views", "unique_visitors"])
    uniques_by_hour = {r["hour"]: r["count"] for r in hourly_u}
    for r in hourly_v:
        w.writerow([f"{r['hour']:02d}", r["count"], uniques_by_hour.get(r["hour"], 0)])
    w.writerow([])

    def _write_breakdown(section_label, label_col, rows):
        w.writerow([section_label])
        w.writerow([label_col, "views", "unique_visitors"])
        for label, counts in rows:
            # Labels here are visitor-controlled (request paths, Referer
            # headers, UA strings) — formula-neutralise them.
            w.writerow([_csv_cell(label), counts["views"], counts["uniques"]])
        w.writerow([])

    _write_breakdown("## Top paths", "path", paths)
    _write_breakdown("## Top referrers", "referrer", referrers)
    _write_breakdown("## Devices", "device", devices)
    _write_breakdown("## Browsers", "browser", browsers)
    _write_breakdown("## Operating systems", "os", oses)

    filename = f"visitor-metrics-{window}d-{datetime.utcnow().strftime('%Y%m%d')}.csv"
    resp = make_response(buf.getvalue())
    resp.headers["Content-Type"] = "text/csv; charset=utf-8"
    resp.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    # Don't cache — the underlying data changes every page view.
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.route("/watchtower/not-found")
@admin_required
def watchtower_not_found():
    """404 tracker tab — the public-site URLs visitors hit that resolved
    to nothing (unmatched routes + handlers that aborted 404). Surfaces
    broken inbound links and dead pages so an admin can redirect or fix
    them. Admin (/tspro) 404s are never logged here."""
    from .. import watchtower as wt

    try:
        window = max(7, min(365, int(request.args.get("window", 30))))
    except (TypeError, ValueError):
        window = 30
    # Resolve which of the 404'd paths shown on this page are *already*
    # covered by an existing redirect (exact OR wildcard) so the row
    # can render an "already redirected" chip instead of the create
    # button. Same priority as the runtime handler: exact wins, then
    # longest-prefix wildcard.
    all_redirects = UrlRedirect.query.with_entities(UrlRedirect.source_path, UrlRedirect.target_path).all()
    exact_map = {r.source_path: r.target_path for r in all_redirects if not r.source_path.endswith("/*")}
    wild_rules = sorted(
        [
            (r.source_path[:-1], r.target_path)  # keep trailing "/"
            for r in all_redirects
            if r.source_path.endswith("/*")
        ],
        key=lambda x: -len(x[0]),
    )

    def _resolve(path):
        if path in exact_map:
            return exact_map[path]
        for prefix, target in wild_rules:
            if path == prefix[:-1] or path.startswith(prefix):
                return target
        return None

    # Fetch a generous pool so the admin can keep clicking "Show 30
    # more" client-side without paying another round-trip. 300 covers
    # any realistic 404 backlog while staying cheap to render.
    top_paths = wt.top_missing_paths(days=window, limit=300)
    recent = wt.recent_404s(limit=100)
    paths_on_page = {r["label"] for r in top_paths} | {e.path for e in recent}
    existing_redirects = {p: _resolve(p) for p in paths_on_page if _resolve(p)}

    # Active block set for the IPs that appear in `recent`, so the
    # table can render "Blocked" instead of a Block button for already-
    # banned IPs. One indexed query against IPBlock per page load.
    recent_ips = {e.ip for e in recent if e.ip}
    blocked_ips = set()
    trusted_ips = {}
    if recent_ips:
        from ..models import IPBlock as _IPBlock

        now_ = datetime.utcnow()
        blocked_ips = {
            b.ip
            for b in _IPBlock.query.filter(_IPBlock.ip.in_(recent_ips))
            .filter((_IPBlock.expires_at.is_(None)) | (_IPBlock.expires_at > now_))
            .all()
        }
        # IPs a real user signed in from within the last 30 days, mapped
        # to the username — the table greys out their Block button.
        trusted_ips = wt.recent_login_user_ips(recent_ips)

    # Chart geometry is built server-side (app/charts.py) so the template
    # renders numbers rather than doing arithmetic, and every Watchtower
    # chart lands on the same axis + hover behaviour.
    from .. import charts

    daily = wt.not_found_daily(days=window)
    nf_chart = charts.time_chart(
        daily,
        [{"key": "count", "name": "404s", "color": "rgb(245,158,11)", "fill": True}],
        label_key="day",
        label_fmt=_chart_day_label,
        width=900,
        height=260,
    )

    return render_template(
        "watchtower/not_found.html",
        active_tab="not-found",
        window=window,
        windows=(7, 14, 30, 60, 90, 180, 365),
        summary=wt.not_found_summary(days=window),
        daily=daily,
        nf_chart=nf_chart,
        chart_peak=max([d["count"] for d in daily], default=0),
        top_paths=top_paths,
        top_referrers=wt.top_404_referrers(days=window, limit=300),
        top_ips=wt.top_404_ips(days=window, limit=300),
        recent=recent,
        existing_redirects=existing_redirects,
        blocked_ips=blocked_ips,
        trusted_ips=trusted_ips,
        # Lets the lists flag the admin's own address before they click,
        # and feeds the self-block confirmation modal.
        self_ip=_requester_ip(),
    )


@bp.route("/watchtower/not-found/clear", methods=["POST"])
@admin_required
def watchtower_not_found_clear():
    """Wipe the entire 404 log."""
    from .. import watchtower as wt

    n = wt.clear_404s()
    flash(f"Cleared {n} logged 404{'' if n == 1 else 's'}.", "success")
    return redirect(url_for("main.watchtower_not_found"))


@bp.route("/watchtower/not-found/redirect", methods=["POST"])
@admin_required
def watchtower_not_found_create_redirect():
    """Inline create-redirect endpoint for the 404s tab. Accepts JSON
    `{source_path, target_path}` and returns JSON so the modal can save
    without taking the admin off the page. Mirrors the validation in
    `frontend_redirects_save` (normalize leading slash, length cap,
    loop check, uniqueness)."""
    payload = request.get_json(silent=True) or request.form
    src, tgt, err = _normalize_redirect_pair(payload.get("source_path"), payload.get("target_path"))
    if err:
        return jsonify(ok=False, error=err), 400
    existing = UrlRedirect.query.filter_by(source_path=src).first()
    if existing:
        return jsonify(
            ok=False,
            error=f"A redirect already exists for {src} → {existing.target_path}.",
            existing_target=existing.target_path,
        ), 409
    row = UrlRedirect(source_path=src, target_path=tgt)
    db.session.add(row)
    db.session.commit()
    return jsonify(ok=True, id=row.id, source_path=src, target_path=tgt, is_wildcard=src.endswith("/*"))


@bp.route("/watchtower/not-found/path-ips")
@admin_required
def watchtower_not_found_path_ips():
    """Return an HTML fragment listing the distinct source IPs hitting
    a given 404 path in the current window, with per-IP hit counts +
    last-seen + a Block / Blocked button. The Watchtower 404s template
    fetches this fragment when the admin clicks an expand chevron on a
    Top missing URL row, and injects the response inline.

    Fragment (not full page) so it can drop straight into the parent
    `<li>` without iframes or JSON-to-DOM glue. CSRF protection isn't
    needed — this is a GET that reads only."""
    from .. import watchtower as wt

    path = (request.args.get("path") or "").strip()
    if not path:
        return ("", 400)
    try:
        window = max(7, min(365, int(request.args.get("window", 30))))
    except (TypeError, ValueError):
        window = 30
    ips = wt.not_found_ips_for_path(path, days=window, limit=25)
    return render_template(
        "watchtower/_not_found_ips.html", path=path, ips=ips, window=window, self_ip=_requester_ip()
    )


@bp.route("/watchtower/access")
@admin_required
def watchtower_access():
    """Admin activity log + login sessions + IP blocklist + suspicious
    IPs. The activity feed reuses the same per-user filter the legacy
    /user-log page supports (``?user_id=<id>|all``) so deep links from
    the old surface keep working."""
    from .. import activity
    from .. import watchtower as wt

    users = User.query.order_by(User.username).all()
    raw_uid = request.args.get("user_id")
    show_all = raw_uid is None or (raw_uid or "").lower() == "all"
    selected = None
    if not show_all and raw_uid:
        try:
            selected = db.session.get(User, int(raw_uid))
        except (TypeError, ValueError):
            selected = None
    if not show_all and selected is None:
        show_all = True
    scope_uid = None if show_all else selected.id
    try:
        days = max(1, min(365, int(request.args.get("days", 30))))
    except (TypeError, ValueError):
        days = 30
    try:
        sdays = max(1, min(365, int(request.args.get("sdays", 7))))
    except (TypeError, ValueError):
        sdays = 7
    sessions = activity.recent_sessions(scope_uid, since_days=sdays)
    raw_events = activity.recent_activity(scope_uid, since_days=days, limit=USER_LOG_PAGE_SIZE, offset=0)
    total_events = activity.recent_activity_count(scope_uid, since_days=days)
    events = [_user_log_event_dict(ev, activity.label_for) for ev in raw_events]
    return render_template(
        "watchtower/access.html",
        active_tab="access",
        users=users,
        selected=selected,
        show_all=show_all,
        sessions=sessions,
        events=events,
        days=days,
        sdays=sdays,
        total_events=total_events,
        page_size=USER_LOG_PAGE_SIZE,
        top_ips=wt.top_failed_login_ips(days=7, limit=20),
        blocked=wt.blocked_ips(active_only=True),
    )


@bp.route("/watchtower/deletes")
@admin_required
def watchtower_deletes():
    """Recycle bin tab — same data and same restore/purge action URLs
    as the legacy /delete-log page so nothing in the form actions has
    to move."""
    from .. import trash
    from ..models import DeletedFile

    try:
        trash.expire_old()
    except Exception:
        db.session.rollback()
    rows = DeletedFile.query.order_by(DeletedFile.deleted_at.desc()).limit(500).all()
    items = []
    now = datetime.utcnow()
    for row in rows:
        seconds_left = max(0, (row.expires_at - now).total_seconds())
        days_left = int((seconds_left + 86399) // 86400) if seconds_left > 0 else 0
        parent_link = None
        if row.parent_type == "library" and row.parent_id:
            lib = db.session.get(Library, row.parent_id)
            if lib:
                parent_link = url_for("main.library_detail", slug=lib.public_slug)
        elif row.parent_type == "meeting" and row.parent_id:
            mt = db.session.get(Meeting, row.parent_id)
            if mt:
                parent_link = url_for("main.meeting_detail", slug=mt.public_slug)
        crumbs = []
        if row.source_type == "reading":
            crumbs.append(("Library", row.parent_label or "(deleted library)", parent_link))
            crumbs.append(("Item", row.title or "(untitled)", None))
        elif row.source_type == "meeting_file":
            import json as _json

            try:
                snap = _json.loads(row.snapshot_json or "{}")
            except (ValueError, TypeError):
                snap = {}
            crumbs.append(("Meeting", row.parent_label or "(deleted meeting)", parent_link))
            cat = snap.get("category") or "documents"
            crumbs.append(("Category", cat.replace("_", " ").title(), None))
            crumbs.append(("File", row.title or "(untitled)", None))
        else:
            crumbs.append(("File browser", row.original_filename or "(unknown file)", None))
        deleter = db.session.get(User, row.deleted_by) if row.deleted_by else None
        items.append(
            {
                "id": row.id,
                "source_type": row.source_type,
                "stored_filename": row.stored_filename,
                "original_filename": row.original_filename,
                "title": row.title,
                "deleted_at": row.deleted_at,
                "deleter": deleter.username if deleter else "(unknown)",
                "expires_at": row.expires_at,
                "days_left": days_left,
                "crumbs": crumbs,
            }
        )
    return render_template(
        "watchtower/deletes.html", active_tab="deletes", items=items, retention_days=trash.RETENTION_DAYS
    )


@bp.route("/watchtower/requests")
@admin_required
def watchtower_requests():
    """Access-request inbox + active password resets. Action URLs
    (mark handled, archive, delete) still post to the legacy
    /access-requests/<id>/* endpoints so back-compat is automatic."""
    view = (request.args.get("view") or "active").strip().lower()
    if view not in ("active", "archived"):
        view = "active"
    q = AccessRequest.query
    if view == "archived":
        q = q.filter(AccessRequest.is_archived.is_(True))
        items = q.order_by(
            AccessRequest.archived_at.desc().nullslast(), AccessRequest.created_at.desc()
        ).all()
    else:
        q = q.filter(AccessRequest.is_archived.is_(False))
        items = q.order_by(AccessRequest.status.asc(), AccessRequest.created_at.desc()).all()
    archived_count = AccessRequest.query.filter_by(is_archived=True).count()
    active_count = AccessRequest.query.filter_by(is_archived=False).count()
    pending_resets = []
    recent_resets = []
    if view == "active":
        now = datetime.utcnow()
        live_tokens = (
            PasswordResetToken.query.filter(
                PasswordResetToken.used_at.is_(None), PasswordResetToken.expires_at > now
            )
            .order_by(PasswordResetToken.created_at.desc())
            .all()
        )
        seen = {}
        for tok in live_tokens:
            if tok.user_id not in seen:
                seen[tok.user_id] = tok
        for tok in seen.values():
            u = db.session.get(User, tok.user_id)
            if u:
                mins = max(0, int((tok.expires_at - now).total_seconds() // 60))
                pending_resets.append((u, tok, mins))
        cutoff = now - timedelta(days=30)
        all_tokens = (
            PasswordResetToken.query.filter(PasswordResetToken.created_at >= cutoff)
            .order_by(PasswordResetToken.created_at.desc())
            .all()
        )
        for tok in all_tokens:
            u = db.session.get(User, tok.user_id)
            if not u:
                continue
            if tok.used_at is not None:
                status = "used"
                effective_at = tok.used_at
            elif tok.expires_at <= now:
                status = "expired"
                effective_at = tok.expires_at
            else:
                status = "pending"
                effective_at = tok.created_at
            recent_resets.append(
                {
                    "kind": "self_service",
                    "username": u.username,
                    "email": u.email or "",
                    "status": status,
                    "requested_at": tok.created_at,
                    "effective_at": effective_at,
                    "actor": u.username,
                }
            )
        from ..models import ActivityLog

        admin_resets = (
            ActivityLog.query.filter(
                ActivityLog.action == "password.reset.admin", ActivityLog.created_at >= cutoff
            )
            .order_by(ActivityLog.created_at.desc())
            .limit(200)
            .all()
        )
        for ev in admin_resets:
            target = db.session.get(User, ev.entity_id) if ev.entity_id else None
            actor = db.session.get(User, ev.user_id) if ev.user_id else None
            recent_resets.append(
                {
                    "kind": "admin",
                    "username": target.username if target else f"user #{ev.entity_id}",
                    "email": (target.email if target else "") or "",
                    "status": "admin_reset",
                    "requested_at": ev.created_at,
                    "effective_at": ev.created_at,
                    "actor": actor.username if actor else "(deleted user)",
                    "summary": ev.summary or "",
                }
            )
        recent_resets.sort(key=lambda r: r["requested_at"], reverse=True)
        recent_resets = recent_resets[:100]
    # Which of the displayed requests' IPs are currently blocked? Map
    # ip -> IPBlock row so each row can render Block vs Unblock.
    from ..models import IPBlock

    req_ips = {r.ip_address for r in items if r.ip_address}
    blocked_ips = {}
    if req_ips:
        now2 = datetime.utcnow()
        for b in (
            IPBlock.query.filter(IPBlock.ip.in_(req_ips))
            .filter(IPBlock.expires_at.is_(None) | (IPBlock.expires_at > now2))
            .all()
        ):
            blocked_ips[b.ip] = b
    # Accounts whose email matched a request's when it came in.
    from ..auth import ROLE_LABELS

    _uids = {r.existing_user_id for r in items if r.existing_user_id}
    existing_users = {u.id: u for u in User.query.filter(User.id.in_(_uids)).all()} if _uids else {}
    return render_template(
        "watchtower/requests.html",
        active_tab="requests",
        items=items,
        view=view,
        existing_users=existing_users,
        role_labels=ROLE_LABELS,
        archived_count=archived_count,
        active_count=active_count,
        pending_resets=pending_resets,
        recent_resets=recent_resets,
        blocked_ips=blocked_ips,
    )


def _chart_day_label(day):
    """'2026-09-16' -> 'Sep 16' for a chart's x-axis. Falls back to the
    raw value for anything that isn't an ISO day bucket."""
    try:
        return datetime.strptime(day, "%Y-%m-%d").strftime("%b %d")
    except (TypeError, ValueError):
        return str(day or "")


def _requester_ip():
    """The IP the current request came from, normalised the same way the
    block gate in ``app/setup/request_hooks.py`` reads it — ProxyFix has already
    rewritten ``remote_addr`` from X-Forwarded-For where trusted. Used to
    recognise an admin's own address so they can't ban themselves by
    accident."""
    return (request.remote_addr or "").strip()
