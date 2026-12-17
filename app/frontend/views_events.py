# SPDX-License-Identifier: AGPL-3.0-or-later
"""Events, the archive and announcements: their lists and detail pages."""

from flask import abort, current_app, redirect, render_template, request, url_for

from ..models import Post
from ..widths import normalize_width_mode, resolve_width
from .blueprint import bp, public_section
from .context import (
    _frontend_context,
    _frontend_gate,
    _page_og,
    _post_in_archive,
    _post_live_clause,
    _post_url,
    _site,
)
from .layouts import (
    ANNOUNCEMENTS_LIST_TEMPLATES,
    ARCHIVE_TEMPLATES,
    EVENT_TEMPLATES,
    EVENTS_LIST_TEMPLATES,
    _template_meta,
)
from .template_settings import template_css_vars, template_settings


def _submission_link(site):
    """Resolve the public "Submit an announcement or event" URL used by
    the Submit pill / CTA on the announcements list, the events list,
    and the announcement / event / archive detail pages.

    The admin-set URL (Templates -> Announcements list -> Submit button)
    wins; otherwise it points at the built-in submission form, but only
    while that form is enabled so the default never links to a 404.
    Returns "" when there is nothing to link to, which is every
    surface's signal to hide the affordance entirely."""
    if not site:
        return ""
    url = (site.frontend_announcements_list_submit_url or "").strip()
    if url:
        return url
    if getattr(site, "submission_form_enabled", True):
        return url_for("frontend.submission_form")
    return ""


@bp.route("/events")
@public_section("Events", gate=lambda s: bool(getattr(s, "posts_enabled", True)))
def events_list():
    """Public list of every upcoming event. Linked from the homepage
    Upcoming Events block via the "See all events" CTA. Uses the same
    Post query the homepage block does, but with a high cap so visitors
    can browse the full upcoming queue."""
    from ..routes import _auto_archive_events

    _auto_archive_events()
    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "posts_enabled", True):
        abort(404)
    ctx = _frontend_context(site)
    # Every layout reads soonest first: the Overview hero is "Next up",
    # the Calendar opens on the first event's month and the Timeline
    # runs top to bottom in time. Past events drop off so the public
    # list stays "upcoming only"; /archive is the home for ended events.
    from sqlalchemy import func as _sql_func

    from ..timezone import now_local_naive

    # event_ends_at is naive site-local — compare in the same frame
    # so events drop off at midnight local, not at midnight UTC.
    _now = now_local_naive(site)
    _rows = (
        Post.query.filter(_post_live_clause())
        .filter(Post.is_event.is_(True), Post.is_archived.is_(False))
        .order_by(_sql_func.coalesce(Post.event_starts_at, Post.event_ends_at).asc(), Post.id.asc())
        .all()
    )
    all_events = []
    for p in _rows:
        ref_end = p.event_ends_at or p.event_starts_at
        if ref_end is None or ref_end < _now:
            continue
        all_events.append(p)
        if len(all_events) >= 500:
            break
    tpl = _template_meta(
        EVENTS_LIST_TEMPLATES, (site.frontend_events_list_template if site else None) or "cards"
    )
    width_mode = (site.frontend_events_list_width_mode if site else None) or "boxed"
    width_mode = normalize_width_mode(width_mode, "boxed")
    try:
        max_width = int(site.frontend_events_list_max_width) if site else 1160
    except (TypeError, ValueError):
        max_width = 1160
    max_width = max(640, min(2400, max_width))
    try:
        pad_pct = int(site.frontend_events_list_padding_pct) if site else 5
    except (TypeError, ValueError):
        pad_pct = 5
    pad_pct = max(0, min(20, pad_pct))
    list_heading = (site.frontend_events_list_heading if site else None) or ""
    list_subheading = (site.frontend_events_list_subheading if site else None) or ""
    return render_template(
        "frontend/events_list.html",
        list_submit_url=_submission_link(site),
        list_partial=tpl["partial"],
        list_template_key=tpl["key"],
        list_width_mode=resolve_width(site, width_mode, max_width)[0],
        list_max_width=resolve_width(site, width_mode, max_width)[1],
        list_padding_pct=pad_pct,
        list_heading=list_heading,
        list_subheading=list_subheading,
        all_events=all_events,
        **ctx,
    )


@bp.route("/archive")
@public_section("Archive", gate=lambda s: bool(getattr(s, "posts_enabled", True)))
def archive():
    """Unified public archive of past announcements + events. The rail
    has a search input, type checkboxes (Events / Announcements), and
    year buckets; the main column shows year-grouped cards mixing both
    kinds. Past events = ended OR explicitly archived (auto-sweep
    doesn't always run before a visitor lands). Past announcements =
    explicitly archived. Replaces the older /events/archive +
    /announcements/archive routes — both now 301 here."""
    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "posts_enabled", True):
        abort(404)
    ctx = _frontend_context(site)

    from ..timezone import now_local_naive

    # event_ends_at is naive site-local — see _auto_archive_events
    # for the canonical writeup.
    now = now_local_naive(site)

    # Past events: ended OR is_archived. Skip the ones with no date.
    event_rows = (
        Post.query.filter(_post_live_clause())
        .filter(Post.is_event.is_(True))
        .order_by(Post.event_starts_at.desc().nulls_last())
        .all()
    )
    past_events = []
    for p in event_rows:
        ref_end = p.event_ends_at or p.event_starts_at
        if ref_end is None:
            continue
        if p.is_archived or ref_end < now:
            past_events.append(p)

    # Archived announcements (excludes anything also tagged is_event so
    # mixed posts only appear once, on the events side).
    ann_rows = (
        Post.query.filter(_post_live_clause())
        .filter(Post.is_announcement.is_(True), Post.is_event.is_(False), Post.is_archived.is_(True))
        .order_by(Post.created_at.desc())
        .all()
    )

    # Combined items list: each carries kind + sort_at + year so the
    # template can render the right card partial and the year buckets
    # mix both kinds in date order.
    items = []
    for p in past_events:
        items.append(
            {
                "kind": "event",
                "post": p,
                "sort_at": p.event_starts_at,
                "year": p.event_starts_at.year,
            }
        )
    for p in ann_rows:
        # Prefer the admin-set / WP-imported publish timestamp so
        # backdated + bulk-imported posts bucket under the year they
        # were originally published, not the year the row was inserted.
        # Falls back to created_at when published_at is NULL so legacy
        # rows still surface a date.
        ts = p.published_at or p.created_at
        if not ts:
            continue
        items.append(
            {
                "kind": "announcement",
                "post": p,
                "sort_at": ts,
                "year": ts.year,
            }
        )
    items.sort(key=lambda x: x["sort_at"], reverse=True)

    # Year buckets, newest first.
    from collections import OrderedDict

    year_buckets_map = OrderedDict()
    for it in items:
        year_buckets_map.setdefault(it["year"], []).append(it)
    year_buckets = [{"year": y, "items": its} for y, its in year_buckets_map.items()]

    # Per-post search blob — same punctuation strip as the meetings
    # sidebar so apostrophes / quotes / commas don't break matches.
    # Built once per post and keyed by Post.id (unique across both
    # kinds since they share the post table).
    import re as _re_search

    _PUNCT_STRIP_RE = _re_search.compile(r"[‘’'?!.,;\"“”()\[\]{}]")

    def _archive_search_blob(it):
        p = it["post"]
        parts = []
        if p.title:
            parts.append(p.title.lower())
        if p.summary:
            parts.append(p.summary.lower())
        if it["kind"] == "event":
            if p.location_name:
                parts.append(p.location_name.lower())
            if p.is_online:
                parts.extend(["online", "zoom", "virtual"])
        d = it["sort_at"]
        if d:
            parts.append(d.strftime("%B").lower())
            parts.append(d.strftime("%b").lower())
            parts.append(d.strftime("%A").lower())
            parts.append(d.strftime("%a").lower())
            parts.append(str(d.year))
        # Type token so a search for "announcement" or "event" hits.
        parts.append(it["kind"])
        return _PUNCT_STRIP_RE.sub("", " ".join(parts))

    blobs = {it["post"].id: _archive_search_blob(it) for it in items}

    # Type counts for the rail checkboxes.
    counts = {
        "event": sum(1 for it in items if it["kind"] == "event"),
        "announcement": sum(1 for it in items if it["kind"] == "announcement"),
    }

    # Reuse the events-list width / padding admin settings — the archive
    # is the visual successor to /events/archive so it inherits the
    # same horizontal geometry.
    width_mode = (site.frontend_events_list_width_mode if site else None) or "boxed"
    width_mode = normalize_width_mode(width_mode, "boxed")
    try:
        max_width = int(site.frontend_events_list_max_width) if site else 1160
    except (TypeError, ValueError):
        max_width = 1160
    max_width = max(640, min(2400, max_width))
    try:
        pad_pct = int(site.frontend_events_list_padding_pct) if site else 5
    except (TypeError, ValueError):
        pad_pct = 5
    pad_pct = max(0, min(20, pad_pct))

    # Pagination strategy + initial page size. Two modes:
    #   - 'infinite' (default): reveal page_size cards on load, JS shows
    #     another page_size each time the visitor scrolls to the end.
    #   - 'numbered': page_size at a time with numbered page links at
    #     the bottom of the results column.
    # The work happens client-side so the existing search / year /
    # type filters can keep adjusting the visible set live without a
    # round-trip.
    pagination_mode = (site.frontend_archive_pagination_mode if site else None) or "infinite"
    if pagination_mode not in ("infinite", "numbered"):
        pagination_mode = "infinite"
    try:
        page_size = int(site.frontend_archive_page_size) if site else 20
    except (TypeError, ValueError):
        page_size = 20
    page_size = max(1, min(200, page_size))

    # Pick the layout partial. Falls back to the catalog's first entry
    # (year-sidebar) when a stored key was removed from ARCHIVE_TEMPLATES.
    tpl = _template_meta(
        ARCHIVE_TEMPLATES, (site.frontend_archive_template if site else None) or "year-sidebar"
    )

    return render_template(
        "frontend/archive.html",
        list_partial=tpl["partial"],
        list_template_key=tpl["key"],
        list_width_mode=resolve_width(site, width_mode, max_width)[0],
        list_max_width=resolve_width(site, width_mode, max_width)[1],
        list_padding_pct=pad_pct,
        archive_items=items,
        year_buckets=year_buckets,
        search_blobs=blobs,
        archive_counts=counts,
        archive_pagination_mode=pagination_mode,
        archive_page_size=page_size,
        **ctx,
    )


@bp.route("/events/archive")
def events_archive():
    """Legacy redirect — the events archive merged into /archive. Kept
    as a 301 so external links + the old omni Archive pill don't
    break."""
    return redirect(url_for("frontend.archive"), code=301)


@bp.route("/archive/<slug>")
def archive_detail(slug):
    """Public detail page for archived events + announcements. Posts
    that live in the unified /archive (events that have ended OR posts
    flagged is_archived) get their canonical URL here so the path
    matches what the archive index links to. An active post hit via
    this route 301s to its live URL — keeps a single canonical URL
    per post even if the lifecycle flag flips."""
    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "posts_enabled", True):
        abort(404)
    candidates = Post.query.filter(_post_live_clause()).order_by(Post.id).all()
    candidates = [p for p in candidates if p.is_event or p.is_announcement]
    post = next((p for p in candidates if p.public_slug == slug), None)
    if post is None:
        from ..models import EntitySlugHistory

        hist = (
            EntitySlugHistory.query.filter_by(entity_type="post", old_slug=slug)
            .order_by(EntitySlugHistory.changed_at.desc())
            .first()
        )
        if hist:
            target = next((p for p in candidates if p.id == hist.entity_id), None)
            if target:
                return redirect(_post_url(target), code=301)
        abort(404)
    if not _post_in_archive(post):
        return redirect(_post_url(post), code=301)
    ctx = _frontend_context(site)
    tpl = _template_meta(EVENT_TEMPLATES, (site.frontend_event_template if site else None) or "classic")
    _tpl_settings = template_settings(site, "event", tpl["key"])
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
    og = _page_og(
        site,
        title=post.title,
        description=post.summary or post.body,
        image_url=(
            url_for("public.post_featured_image", pid=post.id, _external=True)
            if post.featured_image_filename
            else None
        ),
    )
    return render_template(
        tpl["partial"],
        event=post,
        tpl_style=tpl_style,
        tpl_dynbg_key=tpl_dynbg_key,
        tpl_dynbg_overlay=tpl_dynbg_overlay,
        tpl_dynbg_colors=tpl_dynbg_colors,
        tpl_dynbg_config=tpl_dynbg_config,
        submit_url=_submission_link(site),
        is_in_archive=True,
        **og,
        **ctx,
    )


def _active_announcements():
    """Active announcements (non-archived, published, approved), newest
    first. Shared by the /announcements list and the GSR-summary fragment
    so both surfaces show exactly the same set.

    Newest-first by post order. ``display_posted`` prefers the admin-set
    ``published_at`` over the auto ``created_at``, so the SQL sort mirrors
    that priority via ``coalesce`` — back-dated posts surface in the right
    slot, and rows with NULL ``published_at`` (legacy imports) still sort
    sensibly via their creation time.
    """
    from sqlalchemy import func as _sql_func

    return (
        Post.query.filter(_post_live_clause())
        .filter(Post.is_announcement.is_(True), Post.is_archived.is_(False))
        .order_by(_sql_func.coalesce(Post.published_at, Post.created_at).desc())
        .all()
    )


@bp.route("/announcements/gsr-summary")
def announcements_gsr_summary():
    """HTML fragment: just the GSR Summary "paper", reusing the exact
    partial the /announcements page renders. Powers the GSR modal opened
    by the utility-bar GSR button on any page — the button is global but
    the announcement data only lives here, so the modal fetches this
    fragment on demand. Not a navigable section (no @public_section); the
    static path is matched ahead of any dynamic /announcements/<slug>."""
    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "posts_enabled", True):
        abort(404)
    return render_template("frontend/_gsr_summary.html", all_announcements=_active_announcements())


@bp.route("/announcements")
@public_section("Announcements", gate=lambda s: bool(getattr(s, "posts_enabled", True)))
def announcements_list():
    """Public list of every active announcement. Layout is picked from
    ANNOUNCEMENTS_LIST_TEMPLATES via the admin Templates panel — currently
    a single omni layout (Cards + GSR Summary) with a separate Archive
    pill linking to /announcements/archive."""
    from ..routes import _auto_archive_events

    _auto_archive_events()
    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "posts_enabled", True):
        abort(404)
    ctx = _frontend_context(site)

    rows = _active_announcements()

    tpl = _template_meta(
        ANNOUNCEMENTS_LIST_TEMPLATES, (site.frontend_announcements_list_template if site else None) or "omni"
    )
    width_mode = (site.frontend_announcements_list_width_mode if site else None) or "boxed"
    width_mode = normalize_width_mode(width_mode, "boxed")
    try:
        max_width = int(site.frontend_announcements_list_max_width) if site else 1160
    except (TypeError, ValueError):
        max_width = 1160
    max_width = max(640, min(2400, max_width))
    try:
        pad_pct = int(site.frontend_announcements_list_padding_pct) if site else 5
    except (TypeError, ValueError):
        pad_pct = 5
    pad_pct = max(0, min(20, pad_pct))
    list_heading = (site.frontend_announcements_list_heading if site else None) or ""
    list_subheading = (site.frontend_announcements_list_subheading if site else None) or ""
    # "Submit" pill next to the Archive pill — shared resolver, so the
    # events list and the detail pages link to the same place.
    list_submit_url = _submission_link(site)

    return render_template(
        "frontend/announcements_list.html",
        list_partial=tpl["partial"],
        list_template_key=tpl["key"],
        list_width_mode=resolve_width(site, width_mode, max_width)[0],
        list_max_width=resolve_width(site, width_mode, max_width)[1],
        list_padding_pct=pad_pct,
        list_heading=list_heading,
        list_subheading=list_subheading,
        list_submit_url=list_submit_url,
        all_announcements=rows,
        **ctx,
    )


@bp.route("/announcements/archive")
def announcements_archive():
    """Legacy redirect — the announcements archive merged into /archive.
    Kept as a 301 so external links + the old omni Archive pill don't
    break."""
    return redirect(url_for("frontend.archive"), code=301)


@bp.route("/event/<slug>")
def event_detail(slug):
    """Public event detail page — featured image, schedule, location,
    online/Zoom info, contact, and full body. The slug is the event
    title with non-alphanumerics collapsed to hyphens. Drafts are not
    viewable. Archived events stay reachable but 301 to
    /archive/<slug> so the canonical URL matches where the post
    surfaces in the unified archive index."""
    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "posts_enabled", True):
        abort(404)
    candidates = (
        Post.query.filter(_post_live_clause()).filter(Post.is_event.is_(True)).order_by(Post.id).all()
    )
    ev = next((p for p in candidates if p.public_slug == slug), None)
    if ev is None:
        from ..models import EntitySlugHistory

        hist = (
            EntitySlugHistory.query.filter_by(entity_type="post", old_slug=slug)
            .order_by(EntitySlugHistory.changed_at.desc())
            .first()
        )
        if hist:
            target = next((p for p in candidates if p.id == hist.entity_id), None)
            if target:
                return redirect(_post_url(target), code=301)
        abort(404)
    if _post_in_archive(ev):
        return redirect(url_for("frontend.archive_detail", slug=ev.public_slug or slug), code=301)
    ctx = _frontend_context(site)
    tpl = _template_meta(EVENT_TEMPLATES, (site.frontend_event_template if site else None) or "classic")
    _tpl_settings = template_settings(site, "event", tpl["key"])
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
    og = _page_og(
        site,
        title=ev.title,
        description=ev.summary or ev.body,
        image_url=(
            url_for("public.post_featured_image", pid=ev.id, _external=True)
            if ev.featured_image_filename
            else None
        ),
    )
    return render_template(
        tpl["partial"],
        event=ev,
        tpl_style=tpl_style,
        tpl_dynbg_key=tpl_dynbg_key,
        tpl_dynbg_overlay=tpl_dynbg_overlay,
        tpl_dynbg_colors=tpl_dynbg_colors,
        tpl_dynbg_config=tpl_dynbg_config,
        submit_url=_submission_link(site),
        is_in_archive=False,
        **og,
        **ctx,
    )


@bp.route("/event/<slug>/calendar.ics")
def event_calendar_ics(slug):
    """One-tap "Add to Calendar" download for an event post. Same slug-
    resolution logic as ``event_detail`` (current → history → 404).
    Single VEVENT (no RRULE — events are one-time)."""
    from ..calendar_export import event_to_ics

    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "posts_enabled", True):
        abort(404)
    candidates = (
        Post.query.filter(_post_live_clause()).filter(Post.is_event.is_(True)).order_by(Post.id).all()
    )
    ev = next((p for p in candidates if p.public_slug == slug), None)
    if ev is None:
        from ..models import EntitySlugHistory

        hist = (
            EntitySlugHistory.query.filter_by(entity_type="post", old_slug=slug)
            .order_by(EntitySlugHistory.changed_at.desc())
            .first()
        )
        if hist:
            target = next((p for p in candidates if p.id == hist.entity_id), None)
            if target:
                return redirect(url_for("frontend.event_calendar_ics", slug=target.public_slug), code=301)
        abort(404)
    base = request.url_root or ""
    body = event_to_ics(ev, site, base_url=base)
    fname = (ev.public_slug or "event") + ".ics"
    resp = current_app.response_class(body, mimetype="text/calendar")
    resp.headers["Content-Disposition"] = 'attachment; filename="' + fname + '"'
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.route("/announcement/<slug>")
def announcement_detail(slug):
    """Public announcement detail page. Reuses the EVENT_TEMPLATES
    catalog (classic/poster/minimal/timeline) so the admin's chosen
    detail template renders both pure announcements and events. Pure
    announcements simply have no event_starts_at / location / Zoom —
    the detail templates already gate those panels behind `{% if %}`
    checks so they collapse gracefully."""
    from ..routes import _auto_archive_events

    _auto_archive_events()
    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "posts_enabled", True):
        abort(404)
    candidates = (
        Post.query.filter(_post_live_clause()).filter(Post.is_announcement.is_(True)).order_by(Post.id).all()
    )
    ann = next((p for p in candidates if p.public_slug == slug), None)
    if ann is None:
        from ..models import EntitySlugHistory

        hist = (
            EntitySlugHistory.query.filter_by(entity_type="post", old_slug=slug)
            .order_by(EntitySlugHistory.changed_at.desc())
            .first()
        )
        if hist:
            target = next((p for p in candidates if p.id == hist.entity_id), None)
            if target:
                return redirect(_post_url(target), code=301)
        abort(404)
    if _post_in_archive(ann):
        return redirect(url_for("frontend.archive_detail", slug=ann.public_slug or slug), code=301)
    ctx = _frontend_context(site)
    tpl = _template_meta(EVENT_TEMPLATES, (site.frontend_event_template if site else None) or "classic")
    _tpl_settings = template_settings(site, "event", tpl["key"])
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
    # Pass the post in as `event` so the existing event-detail templates
    # (which all reference `event.*`) render unchanged.
    og = _page_og(
        site,
        title=ann.title,
        description=ann.summary or ann.body,
        image_url=(
            url_for("public.post_featured_image", pid=ann.id, _external=True)
            if ann.featured_image_filename
            else None
        ),
    )
    return render_template(
        tpl["partial"],
        event=ann,
        tpl_style=tpl_style,
        tpl_dynbg_key=tpl_dynbg_key,
        tpl_dynbg_overlay=tpl_dynbg_overlay,
        tpl_dynbg_colors=tpl_dynbg_colors,
        tpl_dynbg_config=tpl_dynbg_config,
        submit_url=_submission_link(site),
        is_in_archive=False,
        **og,
        **ctx,
    )
