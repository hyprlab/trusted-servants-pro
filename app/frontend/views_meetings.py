# SPDX-License-Identifier: AGPL-3.0-or-later
"""The homepage, the meetings list and meeting pages (with their calendar
files and resources), the hyperlist, and the live-meeting API.
"""

from flask import abort, current_app, redirect, render_template, request, url_for

from ..models import Meeting
from ..widths import normalize_width_mode, resolve_width
from .blueprint import bp, public_section
from .context import _frontend_context, _frontend_gate, _page_og, _render_page, _site
from .layouts import (
    MEETING_TEMPLATES,
    MEETINGS_LIST_TEMPLATES,
    _template_meta,
    meetings_list_protips_resolved,
    meetings_list_sidebar_links_resolved,
)
from .template_settings import template_css_vars, template_settings


@bp.route("/")
@public_section("Home")
def index():
    """Public `/` — renders whichever Page the admin designated as the
    homepage (`SiteSetting.homepage_page_id`). The auto-seed in
    `app/setup/seed.py::_seed_homepage_page` guarantees this column is
    populated on every install, so the legacy fallback (placeholder
    page when no homepage is set) should never fire in practice — it
    exists only to keep `/` 200-OK during the brief window before the
    seed runs on a fresh install.

    Reuses the same render pipeline as `page_detail` so the homepage
    is just a Page like any other (toolbar, blocks_json, layout
    presets, design-token vars, dynamic-bg picker, etc.). The Pages
    admin's "Make Homepage" action repoints this column to any other
    Page row.
    """
    from ..models import Page

    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    page_id = site.current_homepage_id if site else None
    page = Page.query.get(page_id) if page_id else None
    if page is None:
        # No homepage configured (the seed hasn't run yet, the admin
        # cleared the column, or the page got hard-deleted before the
        # SET NULL FK could engage). Render a minimal placeholder so
        # the public root still serves something — the admin sees a
        # "no homepage" banner and is directed at the Pages admin.
        return render_template(
            "frontend/page.html",
            page=None,
            sections=[],
            page_view=None,
            toc_items=[],
            has_lottie=False,
            pp_meetings_groups_by_id={},
            pp_events_list_by_id={},
            homepage_missing=True,
            **_frontend_context(site),
        )
    return _render_page(page, site)


@bp.route("/meetings/<slug>")
def meeting_detail(slug):
    """Public meeting detail page — name, description, alert, full
    schedule, location, and Zoom credentials. The slug is the meeting's
    title with any non-alphanumeric run collapsed to a hyphen. If two
    active meetings share the same slug, the lower-id (first-created) one
    wins; admins can rename to disambiguate."""
    from ..routes import _apply_meeting_schedule_changes, _expire_meeting_alerts

    _expire_meeting_alerts()
    _apply_meeting_schedule_changes()
    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    candidates = Meeting.query.filter(Meeting.archived_at.is_(None)).order_by(Meeting.id).all()
    # First-pass match against the entity's *current* effective slug.
    m = next((mt for mt in candidates if mt.public_slug == slug), None)
    if m is None:
        # Stale URL — look up the slug-change history and 301-redirect to
        # the current canonical slug if we can match it. Pinned to active
        # (non-archived) meetings only.
        from ..models import EntitySlugHistory

        hist = (
            EntitySlugHistory.query.filter_by(entity_type="meeting", old_slug=slug)
            .order_by(EntitySlugHistory.changed_at.desc())
            .first()
        )
        if hist:
            target = next((mt for mt in candidates if mt.id == hist.entity_id), None)
            if target:
                return redirect(url_for("frontend.meeting_detail", slug=target.public_slug), code=301)
        abort(404)
    ctx = _frontend_context(site)
    tpl = _template_meta(MEETING_TEMPLATES, (site.frontend_meeting_template if site else None) or "classic")
    _tpl_settings = template_settings(site, "meeting", tpl["key"])
    tpl_style = template_css_vars(_tpl_settings)
    tpl_dynbg_key = _tpl_settings.get("bg_dynamic_key")
    tpl_dynbg_overlay = _tpl_settings.get("bg_dynbg_overlay")
    tpl_dynbg_colors = _tpl_settings.get("bg_dynbg_colors") or []
    # Full per-template dynbg config — carries the randomize
    # flags / scope / noise knobs / animate state alongside the
    # base key + overlay + palette so each entity-detail partial
    # has every dimension the apply-partial expects. Earlier
    # only key/overlay/colors were threaded through, so the
    # randomize / freeze-movement settings persisted in JSON
    # but never applied on the public render.
    tpl_dynbg_config = {
        "overlay": tpl_dynbg_overlay,
        "colors": tpl_dynbg_colors,
        "overlay_scope": _tpl_settings.get("bg_dynbg_overlay_scope"),
        "overlay_size": _tpl_settings.get("bg_dynbg_overlay_size"),
        "overlay_intensity": _tpl_settings.get("bg_dynbg_overlay_intensity"),
        "randomize_colors": _tpl_settings.get("bg_dynbg_randomize_colors", False),
        "randomize_positions": _tpl_settings.get("bg_dynbg_randomize_positions", False),
        "animate": _tpl_settings.get("bg_dynbg_animate", True),
        "tone": _tpl_settings.get("bg_dynbg_tone"),
        # `v` marks a config written since the light/dark rework and
        # `pastel_light` is the retired light-mode wash; both are read
        # only by the classic-recipe fallback (see dynbg.render_key).
        "v": _tpl_settings.get("bg_dynbg_v"),
        "pastel_light": _tpl_settings.get("bg_dynbg_pastel_light"),
        "modes": _tpl_settings.get("bg_dynbg_modes"),
        "knobs": _tpl_settings.get("bg_dynbg_knobs", {}),
    }
    # Resolve the meeting's free-text location to a saved Location row
    # so the public templates can render the full split address (name /
    # street / city/state/zip on separate lines) instead of a single
    # joined string. Custom locations that don't match any saved row
    # leave `meeting_location_record` as None and the templates fall
    # through to the legacy single-line render.
    location_record = None
    loc_norm = (m.location or "").strip().lower()
    if loc_norm:
        from ..models import Location

        for _l in Location.query.all():
            if _l.name and _l.name.strip().lower() == loc_norm:
                location_record = _l
                break
    og = _page_og(
        site,
        title=m.name,
        description=m.description,
        image_url=(
            url_for("public.public_meeting_logo", mid=m.id, _external=True) if m.logo_filename else None
        ),
    )
    return render_template(
        tpl["partial"],
        meeting=m,
        tpl_style=tpl_style,
        tpl_dynbg_key=tpl_dynbg_key,
        tpl_dynbg_overlay=tpl_dynbg_overlay,
        tpl_dynbg_colors=tpl_dynbg_colors,
        tpl_dynbg_config=tpl_dynbg_config,
        meeting_location_record=location_record,
        **og,
        **ctx,
    )


@bp.route("/meetings/<slug>/calendar.ics")
def meeting_calendar_ics(slug):
    """One-tap "Add to Calendar" download for a meeting. Serves an
    RFC-5545 VCALENDAR with one weekly-recurring VEVENT per
    ``MeetingSchedule`` row. Same slug-resolution logic as
    ``meeting_detail`` (current slug → history → 404)."""
    from ..calendar_export import meeting_to_ics
    from ..colors import slugify  # noqa: F401  — keeps parity w/ detail route

    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    candidates = Meeting.query.filter(Meeting.archived_at.is_(None)).order_by(Meeting.id).all()
    m = next((mt for mt in candidates if mt.public_slug == slug), None)
    if m is None:
        from ..models import EntitySlugHistory

        hist = (
            EntitySlugHistory.query.filter_by(entity_type="meeting", old_slug=slug)
            .order_by(EntitySlugHistory.changed_at.desc())
            .first()
        )
        if hist:
            target = next((mt for mt in candidates if mt.id == hist.entity_id), None)
            if target:
                return redirect(url_for("frontend.meeting_calendar_ics", slug=target.public_slug), code=301)
        abort(404)
    base = request.url_root or ""
    body = meeting_to_ics(m, site, base_url=base)
    # Filename derived from the slug so users see e.g. "tuesday-night.ics"
    # in their download tray instead of a generic "calendar.ics".
    fname = (m.public_slug or "meeting") + ".ics"
    # `mimetype="text/calendar"` lets Flask append a single `charset=utf-8`;
    # passing the charset in the mimetype string would double it.
    resp = current_app.response_class(body, mimetype="text/calendar")
    resp.headers["Content-Disposition"] = 'attachment; filename="' + fname + '"'
    # Don't cache — admins editing schedules expect the next download
    # to reflect the change immediately.
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.route("/meeting/<slug>", endpoint="meeting_detail_legacy")
def meeting_detail_legacy(slug):
    """Back-compat: 1.7.4 and earlier served meeting detail at
    ``/meeting/<slug>`` (singular). 301-redirect to the canonical
    plural-form URL so existing bookmarks keep working."""
    return redirect(url_for("frontend.meeting_detail", slug=slug), code=301)


@bp.route("/meeting/<slug>/<path:resource>", endpoint="meeting_resource_legacy")
def meeting_resource_legacy(slug, resource):
    """Back-compat alias for the singular pre-1.7.5 file URLs."""
    return redirect(url_for("frontend.meeting_resource", slug=slug, resource=resource), code=301)


@bp.route("/meetings/<slug>/<path:resource>")
def meeting_resource(slug, resource):
    """Resolve a public file or reading attached to a meeting via its
    pretty URL — e.g. ``/meetings/daily-zoom-round-up/opening-statement.pdf``.

    The route looks up the meeting by slug first (same logic as
    ``meeting_detail``), then matches ``resource`` against the meeting's
    public files (``MeetingFile.public_visible=True``) and any
    ``meeting.public_library_items`` by their respective ``url_slug`` properties.
    Files take precedence over readings on slug collision.

    The legacy singular-form ``/meeting/<slug>/<resource>`` URL is wired
    elsewhere as a 301-redirect alias so old bookmarks survive."""
    from flask import current_app, send_from_directory

    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    candidates = Meeting.query.filter(Meeting.archived_at.is_(None)).order_by(Meeting.id).all()
    m = next((mt for mt in candidates if mt.public_slug == slug), None)
    if m is None:
        # Old slug — redirect to the current /meetings/<new>/<resource> URL
        # so bookmarked file links keep working after a slug rename.
        from ..models import EntitySlugHistory

        hist = (
            EntitySlugHistory.query.filter_by(entity_type="meeting", old_slug=slug)
            .order_by(EntitySlugHistory.changed_at.desc())
            .first()
        )
        if hist:
            target = next((mt for mt in candidates if mt.id == hist.entity_id), None)
            if target:
                return redirect(
                    url_for("frontend.meeting_resource", slug=target.public_slug, resource=resource), code=301
                )
        abort(404)

    # Files first, then readings — first match by url_slug wins.
    for f in m.public_files():
        if f.url_slug == resource:
            if f.category in ("readings", "scripts") and f.body:
                return render_template(
                    "reading_view.html",
                    title=f.title,
                    body=f.body,
                    back_url=url_for("frontend.meeting_detail", slug=slug),
                )
            if f.url:
                return redirect(f.url)
            if f.stored_filename:
                return send_from_directory(
                    current_app.config["UPLOAD_FOLDER"],
                    f.stored_filename,
                    as_attachment=False,
                    download_name=f.original_filename or f.stored_filename,
                )
            abort(404)

    for r in m.public_library_items:
        if r.url_slug == resource:
            if r.body:
                return render_template(
                    "reading_view.html",
                    title=r.title,
                    body=r.body,
                    back_url=url_for("frontend.meeting_detail", slug=slug),
                )
            if r.url:
                return redirect(r.url)
            if r.stored_filename:
                return send_from_directory(
                    current_app.config["UPLOAD_FOLDER"],
                    r.stored_filename,
                    as_attachment=False,
                    download_name=r.original_filename or r.stored_filename,
                )
            abort(404)

    abort(404)


@bp.route("/meetings")
@public_section("Meetings")
def meetings_list():
    """Public list of every active meeting, all info inline. The chosen
    layout (sidebar / directory / weekboard, picked on the admin's
    Templates page and stored on SiteSetting.frontend_meetings_list_template)
    decides how the list is presented; each layout shares the same data —
    every active Meeting eagerly loaded with its schedules — so client-side
    filtering can run without follow-up requests."""
    from ..routes import _apply_meeting_schedule_changes, _expire_meeting_alerts

    _expire_meeting_alerts()
    _apply_meeting_schedule_changes()
    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    ctx = _frontend_context(site)
    # Fetch every active meeting, schedules included, in one round-trip.
    # `joinedload` materializes the schedule list with the parent so each
    # template can iterate `m.schedules` without triggering N+1 queries.
    # Sort by the earliest start time across all of a meeting's schedules
    # so the default (no filter) ordering is "morning meetings first" —
    # the templates re-sort by per-day start time when a day filter is
    # picked client-side. Meetings without any schedules sink to the end.
    from sqlalchemy.orm import joinedload

    meetings = (
        Meeting.query.options(joinedload(Meeting.schedules)).filter(Meeting.archived_at.is_(None)).all()
    )

    def _earliest_start(m):
        times = [s.start_time for s in m.schedules if s.start_time]
        return (min(times) if times else "99:99", (m.name or "").lower())

    meetings.sort(key=_earliest_start)

    # Build a Mon..Sun bucketed view: each (schedule, meeting) pair sorted
    # chronologically by start time within its day. A meeting that runs on
    # multiple days shows up in each of those buckets so the sidebar layout
    # can render day-grouped sections (Monday's meetings, Tuesday's, etc.).
    _day_labels = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    day_buckets = [{"day": i, "label": _day_labels[i], "items": []} for i in range(7)]
    for m in meetings:
        for s in m.schedules:
            if 0 <= s.day_of_week < 7:
                day_buckets[s.day_of_week]["items"].append({"schedule": s, "meeting": m})
    for bucket in day_buckets:
        bucket["items"].sort(
            key=lambda it: ((it["schedule"].start_time or "99:99"), (it["meeting"].name or "").lower())
        )

    # Build a per-meeting search blob attached to every bucket item.
    # Centralises the natural-language tokens (type aliases, full +
    # short day names, 12-hour time strings, bare-hour shortcuts like
    # "7pm", and morning/afternoon/evening/night period buckets) so
    # the client-side live search just splits the query on whitespace
    # and looks for each token as a substring.
    _DAY_FULL = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    _TYPE_ALIASES = {
        "in_person": ["in person", "in-person", "inperson"],
        "online": ["online", "zoom", "virtual"],
        "hybrid": ["hybrid", "online", "zoom", "in person"],
    }
    import re as _re_search

    # Strip set deliberately excludes `:` and `-` so time strings like
    # `7:00` and aliases like `in-person` survive intact. Anything in
    # this character class is replaced with an empty string.
    _PUNCT_STRIP_RE = _re_search.compile(r"[‘’'?!.,;\"“”()\[\]{}]")

    def _build_search_blob(m):
        parts = []
        if m.name:
            parts.append(m.name.lower())
        if m.location:
            parts.append(m.location.lower())
        parts.extend(_TYPE_ALIASES.get(m.meeting_type, []))
        for s in m.schedules:
            if 0 <= (s.day_of_week or 0) < 7:
                full = _DAY_FULL[s.day_of_week]
                parts.append(full)
                parts.append(full[:3])
            if s.start_time:
                try:
                    hh, mm = s.start_time.split(":")
                    h, mn = int(hh), int(mm)
                    h12 = h % 12 if h % 12 != 0 else 12
                    ampm = "am" if h < 12 else "pm"
                    parts.append("%d:%02d %s" % (h12, mn, ampm))
                    if mn == 0:
                        parts.append("%d%s" % (h12, ampm))
                    if h < 5 or h >= 22:
                        parts.append("late night")
                    elif h < 12:
                        parts.append("morning")
                    elif h == 12:
                        parts.append("noon")
                    elif h < 17:
                        parts.append("afternoon")
                    elif h < 21:
                        parts.append("evening")
                    else:
                        parts.append("night")
                except (ValueError, TypeError):
                    pass
        # Concatenate parts then strip text punctuation (apostrophes,
        # question marks, etc.) so a meeting called "What's the T?"
        # matches queries `what's` / `whats` / `what` interchangeably.
        # Time colons + the "in-person" hyphen are intentionally NOT
        # stripped — those are meaningful tokens. The matching strip
        # set in the client-side `tokens()` mirrors this list.
        joined = " ".join(parts)
        return _PUNCT_STRIP_RE.sub("", joined)

    _blobs = {m.id: _build_search_blob(m) for m in meetings}
    for bucket in day_buckets:
        for item in bucket["items"]:
            item["search_blob"] = _blobs.get(item["meeting"].id, "")

    # Resolve each meeting's free-text location string against the saved
    # Location rows so the card can render a full split address (name +
    # street + city/state/zip) in the actions column for in-person /
    # hybrid meetings — same case-insensitive trimmed match the public
    # meeting-detail route uses, just batched across the whole list to
    # stay one DB round-trip. Custom locations that don't match any
    # saved row are absent from the dict; the template falls back to
    # the bare `m.location` string in that case.
    from ..models import Location

    _loc_by_norm = {}
    for _l in Location.query.all():
        if _l.name:
            _loc_by_norm[_l.name.strip().lower()] = _l
    location_records = {}
    for m in meetings:
        if m.meeting_type in ("in_person", "hybrid") and m.location:
            rec = _loc_by_norm.get((m.location or "").strip().lower())
            if rec is not None:
                location_records[m.id] = rec
    # Display order is Sun → Sat (US calendar convention) even though the
    # underlying day_of_week enum stays 0=Mon..6=Sun. The `day` field on
    # each bucket carries the canonical number so JS day filters keep
    # working regardless of display sequence.
    day_buckets = [day_buckets[6]] + day_buckets[:6]

    # Today's day-of-week in the SITE's configured timezone (not the
    # visitor's browser locale) so the page lands on whatever the
    # fellowship considers "today". Falls back to the system clock when
    # no SiteSetting row exists yet.
    from ..timezone import now_in

    current_day = now_in(site).weekday()  # 0=Mon..6=Sun

    tpl = _template_meta(
        MEETINGS_LIST_TEMPLATES, (site.frontend_meetings_list_template if site else None) or "sidebar"
    )
    width_mode = (site.frontend_meetings_list_width_mode if site else None) or "boxed"
    width_mode = normalize_width_mode(width_mode, "boxed")
    try:
        pad_pct = int(site.frontend_meetings_list_padding_pct) if site else 5
    except (TypeError, ValueError):
        pad_pct = 5
    pad_pct = max(0, min(20, pad_pct))
    try:
        max_width = int(site.frontend_meetings_list_max_width) if site else 1160
    except (TypeError, ValueError):
        max_width = 1160
    max_width = max(640, min(2400, max_width))
    list_heading = (site.frontend_meetings_list_heading if site else None) or ""
    list_subheading = (site.frontend_meetings_list_subheading if site else None) or ""
    list_protips = meetings_list_protips_resolved(site)
    list_sidebar_links = meetings_list_sidebar_links_resolved(site)
    return render_template(
        "frontend/meetings_list.html",
        list_partial=tpl["partial"],
        list_template_key=tpl["key"],
        list_width_mode=resolve_width(site, width_mode, max_width)[0],
        list_max_width=resolve_width(site, width_mode, max_width)[1],
        list_padding_pct=pad_pct,
        list_current_day=current_day,
        list_heading=list_heading,
        list_subheading=list_subheading,
        list_protips=list_protips,
        list_sidebar_links=list_sidebar_links,
        all_meetings=meetings,
        meetings_by_day=day_buckets,
        meeting_locations=location_records,
        **ctx,
    )


@bp.route("/hyperlist")
@public_section("Hyperlist")
def hyperlist():
    """Accessibility-first plain-HTML index of every active meeting.

    Renders WITHOUT the site header, footer, utility bar, or any other
    chrome — visitors with screen readers or visual impairments land on
    a page whose entire content is meeting information, organised under
    one ``<h1>`` and a clean ``<h2>`` per day. The template ships its
    own minimal stylesheet (no frontend or admin stylesheet, no JS frameworks)
    so AT users get a single small payload with no animations, no sticky
    overlays, and no third-party fonts to wait on.

    Same data shape as ``meetings_list``: every active meeting, eagerly
    loaded with its schedules, then bucketed Monday → Sunday and sorted
    by start time within each day. The current live meeting (if any) is
    surfaced at the top via a ``role="status"`` region so AT users hear
    the "now meeting" announcement on page load.
    """
    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    from sqlalchemy.orm import joinedload

    from ..models import Location
    from ..timezone import now_in
    from ..utility_bar import current_live_meeting

    meetings = (
        Meeting.query.options(joinedload(Meeting.schedules)).filter(Meeting.archived_at.is_(None)).all()
    )
    # Preload every Location row keyed by normalised name (lowercased,
    # stripped) so the per-meeting address resolution is a single dict
    # lookup. Matches the case-insensitive trimmed-match contract the
    # meeting_detail route uses.
    location_by_name = {}
    for _l in Location.query.all():
        if _l.name:
            location_by_name[_l.name.strip().lower()] = _l
    _day_labels = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    day_buckets = [{"day": i, "label": _day_labels[i], "items": []} for i in range(7)]
    for m in meetings:
        loc_norm = (m.location or "").strip().lower()
        loc_rec = location_by_name.get(loc_norm) if loc_norm else None
        for s in m.schedules:
            if 0 <= s.day_of_week < 7:
                day_buckets[s.day_of_week]["items"].append(
                    {"schedule": s, "meeting": m, "location_record": loc_rec}
                )
    for bucket in day_buckets:
        bucket["items"].sort(
            key=lambda it: ((it["schedule"].start_time or "99:99"), (it["meeting"].name or "").lower())
        )
    # Rotate the bucket list so the week reads Sunday → Saturday.
    # `day_of_week` on the schedule rows stays the same 0=Mon..6=Sun
    # enum used everywhere else; we only reorder the rendered
    # sections. Matches the meetings_list ordering.
    day_buckets = [day_buckets[6]] + day_buckets[:6]
    today_dow = now_in(site).weekday()
    live = current_live_meeting(site)
    return render_template(
        "frontend/hyperlist.html",
        site=site,
        meetings_by_day=day_buckets,
        total_meetings=len(meetings),
        today_dow=today_dow,
        live_meeting=live,
        frontend_title=(site.frontend_title if site else None) or "Trusted Servants",
    )


@bp.route("/api/live-meeting")
def api_live_meeting():
    """Current live-meeting state for the utility bar's poller, so the
    LIVE badge appears / updates / clears without a page refresh.

    Public — meeting names already show on the public site. Gated on the
    admin's live-badge toggle (``show_live``): returns ``{"live": false}``
    when the badge is disabled or no online/hybrid meeting is live right
    now. ``turn`` is the number of seconds until that may change.
    The response is small and uncached (the global after-request hook
    already stamps non-asset paths ``no-store``)."""
    from flask import jsonify

    from ..utility_bar import current_live_meeting, live_turn, utility_bar_context

    site = _site()
    if not utility_bar_context(site).get("show_live"):
        return jsonify(live=False)
    live, turn = current_live_meeting(site), live_turn(site)
    if live is None:
        return jsonify(live=False, turn=turn)
    return jsonify(live=True, name=live["meeting"].name, join_url=live["join_url"], turn=turn)
