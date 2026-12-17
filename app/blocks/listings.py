# SPDX-License-Identifier: AGPL-3.0-or-later
"""The meetings and events blocks: their default settings and the filtered
lists they show.
"""

# Day-of-week labels used in the grouped-by-day meeting view.
_DOW_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def filtered_meetings(meetings_settings):
    """Resolve the meetings list for the public hero meetings block.

    Returns a list of dicts:
      [{"label": "<day or empty>", "items":
          [{"meeting": <Meeting>, "schedule": <MeetingSchedule>,
            "day_label": "<dow>", "is_today": bool}, ...]}, ...]

    The structure carries optional day-grouping baked in, so the template
    just iterates groups → items without further branching."""
    from ..models import Meeting, MeetingSchedule, SiteSetting, db
    from ..timezone import now_in

    s = {**MEETINGS_DEFAULTS, **(meetings_settings or {})}
    mode = s.get("filter") or "upcoming_today"
    cap = max(1, int(s.get("max_count") or 6))

    # Resolve "now" in the configured site timezone so "today" matches the
    # fellowship's wall clock instead of the host's locale.
    now = now_in(SiteSetting.query.first())
    today_dow = now.weekday()  # 0 = Monday
    now_hhmm = now.strftime("%H:%M")

    # Active (not archived) meetings → all their schedules.
    rows = (
        db.session.query(MeetingSchedule, Meeting)
        .join(Meeting, Meeting.id == MeetingSchedule.meeting_id)
        .filter(Meeting.archived_at.is_(None))
        .order_by(MeetingSchedule.day_of_week, MeetingSchedule.start_time, Meeting.name)
        .all()
    )

    # Compute candidate (dow_offset, schedule, meeting) where dow_offset is
    # how many days from today the schedule next occurs (0..6).
    expanded = []
    for sch, m in rows:
        offset = (sch.day_of_week - today_dow) % 7
        # Same-day "upcoming" filter: drop schedules that already started.
        if offset == 0 and mode in ("upcoming_today", "next_24h"):
            if (sch.start_time or "") < now_hhmm:
                continue
        expanded.append((offset, sch, m))

    # Apply mode-specific filtering.
    if mode in ("today_all", "upcoming_today"):
        expanded = [t for t in expanded if t[0] == 0]
    elif mode == "next_24h":
        # today + tomorrow's morning (offset 1 only really matters as
        # "happens within 24h"; we approximate by including all of
        # tomorrow's schedules earlier than now's HH:MM).
        expanded = [t for t in expanded if t[0] == 0 or (t[0] == 1 and (t[1].start_time or "") < now_hhmm)]
    elif mode == "next_7_days":
        pass  # all 7 offsets are kept
    elif mode == "this_week":
        # Mon..Sun of the current calendar week. offset 0..(6 - today_dow).
        days_left = 6 - today_dow
        expanded = [t for t in expanded if t[0] <= days_left]
    elif mode == "all":
        # No date filter — show every active meeting once, picking its
        # next upcoming schedule.
        seen = set()
        deduped = []
        for offset, sch, m in expanded:
            if m.id in seen:
                continue
            seen.add(m.id)
            deduped.append((offset, sch, m))
        expanded = deduped

    # Sort chronologically within the filtered window.
    expanded.sort(key=lambda t: (t[0], t[1].start_time or "", t[2].name or ""))
    expanded = expanded[:cap]

    # Build groups (one group per offset when group_by_day is on; one
    # combined group otherwise).
    items = []
    for offset, sch, m in expanded:
        items.append(
            {
                "meeting": m,
                "schedule": sch,
                "day_label": _DOW_NAMES[(today_dow + offset) % 7],
                "is_today": offset == 0,
            }
        )

    if s.get("group_by_day"):
        groups = {}
        order = []
        for it in items:
            label = "Today" if it["is_today"] else it["day_label"]
            if label not in groups:
                groups[label] = []
                order.append(label)
            groups[label].append(it)
        return [{"label": k, "items": groups[k]} for k in order]
    return [{"label": "", "items": items}]


# Defaults for the configurable meetings list block.
MEETINGS_DEFAULTS = {
    "filter": "upcoming_today",  # today_all | upcoming_today | next_24h | next_7_days | this_week | all
    "max_count": 6,
    "group_by_day": False,
    "show_type_chip": True,
    "show_schedule": True,
    "show_first_n": 3,  # how many schedule lines to render per card
    "empty_message": "No meetings scheduled — check back soon.",
    "animation": "fade",  # fade | slide | none
    "stagger_ms": 60,
    "heading": "Upcoming Meetings",
    "intro": "A quick look at what's on the schedule. Sign in for full details, host accounts, and one-tap Zoom links.",
}


# Defaults for the configurable upcoming-events block.
EVENTS_DEFAULTS = {
    "max_count": 6,
    "heading": "Upcoming Events",
    "intro": "",
    "empty_message": "No upcoming events — check back soon.",
    "animation": "fade",  # fade | slide | none
    "stagger_ms": 60,
    "show_image": True,
    "show_summary": True,
    "show_location": True,
}


def filtered_events(events_settings, site=None):
    """Resolve the upcoming-events list for the public events block.

    Returns a list of Post rows (each ``is_event=True``) ordered by
    ``event_starts_at`` ascending. Past events drop off automatically
    (the auto-archive sweep marks them archived; this filter also
    excludes any whose end-time is already past, in case the sweep
    hasn't run yet).

    When the Posts module is disabled site-wide, returns an empty
    list — the public events block effectively disappears.
    """
    from ..models import Post, SiteSetting
    from ..timezone import now_local_naive

    if site is None:
        site = SiteSetting.query.first()
    if not site or not getattr(site, "posts_enabled", True):
        return []

    s = {**EVENTS_DEFAULTS, **(events_settings or {})}
    cap = max(1, int(s.get("max_count") or 6))
    # Site-local: ``event_ends_at`` is naive site-local (admin-typed),
    # so "is this past?" must compare against the same wall clock or
    # events disappear / linger by the UTC offset.
    now = now_local_naive(site)

    # _post_live_clause hides posts scheduled for a future publish date.
    # Without it a post scheduled a month out still surfaced here the
    # moment it was saved, because "upcoming" was decided purely by
    # event_starts_at — the schedule gates the *announcement*, and an
    # event dated sooner than its own publish date sailed straight past.
    from ..frontend import _post_live_clause

    rows = (
        Post.query.filter(_post_live_clause(site))
        .filter(Post.is_event.is_(True), Post.is_archived.is_(False))
        .order_by(Post.event_starts_at.asc().nulls_last())
        .all()
    )
    out = []
    for p in rows:
        # Drop events that have fully ended (or whose date is unset).
        ref_end = p.event_ends_at or p.event_starts_at
        if ref_end is None or ref_end < now:
            continue
        out.append(p)
        if len(out) >= cap:
            break
    return out
