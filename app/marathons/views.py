# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon website's public pages: the list with its calendar, a marathon,
the fellowships, and calendar downloads. The homepage and any other page are
builder pages (frontend/views_pages.py)."""

import os
from datetime import timedelta
from urllib.parse import urlencode

from flask import (
    abort,
    current_app,
    make_response,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)

from .. import page_cache
from ..colors import slugify
from ..models import SiteSetting
from ..models.marathons import Marathon, MarathonAccount, MarathonMeeting
from ..thumbnails import ALLOWED_SIZES
from . import (
    accounts,
    addresses,
    artwork,
    calendar,
    claims,
    hours,
    ics,
    logos,
    paging,
    queries,
    schedule,
    settings,
    times,
)
from .blueprint import bp
from .context import art_url, base_url, card, cards, clock_at, site_context
from .vocab import OCCASIONS


def filter_lists():
    """What the filter bar offers."""
    return {
        "programs": queries.listed_programs(),
        "program_counts": queries.upcoming_counts(),
        "occasions": OCCASIONS,
        "regions": queries.distinct_values(queries.PLACE),
        "languages": queries.distinct_values(Marathon.language),
        "when_choices": queries.WHEN,
        "hour_choices": queries.HOURS,
    }


LAYOUTS = ("cards", "list", "calendar")


@bp.route("/marathons")
def browse():
    """The marathons in one of three layouts: cards, a list or a calendar."""
    ctx = site_context()
    layout = request.args.get("view")
    layout = layout if layout in LAYOUTS else "cards"
    shown = _on_calendar(ctx) if layout == "calendar" else _listed(ctx, layout)
    return render_template(
        "marathons/browse.html",
        layout=layout,
        action=url_for("marathons.browse"),
        **shown,
        **filter_lists(),
        **ctx,
    )


def _listed(ctx, layout):
    """The cards or the list, a part at a time."""
    f = queries.from_args(request.args, {"view": "list"} if layout == "list" else {})
    after, count = paging.part()
    if f.hour:
        rows, found = hours.meetings(f, ctx["mx_zone"]), []
        total, rows = len(rows), rows[after : after + count]
    else:
        found, total = queries.find(f, ctx["mx_zone"], limit=count, offset=after)
        rows = []
    return {
        "f": f,
        "cards": cards(found, ctx["mx_zone"]),
        "rows": hours.by_day(rows),
        "total": total,
        "more": paging.following(after, len(rows or found), total),
    }


def _on_calendar(ctx):
    """A month, a week or a day of the calendar."""
    span = request.args.get("span")
    span = span if span in calendar.VIEWS else "month"
    today = times.to_local(times.utcnow(), ctx["mx_zone"]).date()
    day = queries.parse_date(request.args.get("date")) or today
    # A month's arrows need room on both sides of the calendar's own limits.
    day = max(today.replace(year=2000, month=1, day=1), min(today.replace(year=2100, month=1, day=1), day))
    f = queries.from_args(request.args, {"view": "calendar", "span": span, "date": day.isoformat()})
    return {"f": f, "cal": calendar_data(f, span, day, ctx["mx_zone"]), "hide_when": True}


@bp.route("/pub/marathon-search")
def quick_search():
    """What the header's search shows under its field as a visitor types."""
    page_cache.personal()  # one for every letter typed would push out the pages
    ctx, f = site_context(), queries.from_args(request.args)
    found = queries.quick(f, ctx["mx_zone"]) if f.q else {"marathons": []}
    return render_template(
        "marathons/_found.html", f=f, found=found, cards=cards(found["marathons"], ctx["mx_zone"]), **ctx
    )


@bp.route("/calendar")
def calendar_page():
    """The calendar's old address: it is a layout of the list."""
    args = [("view", "calendar")]
    args += [("span" if k == "view" else k, v) for k, v in request.args.items(multi=True)]
    return redirect(f"{url_for('marathons.browse')}?{urlencode(args)}", code=301)


def calendar_data(f, view, day, visitor):
    """One view of the calendar, for the page and the builder's element."""
    now = times.utcnow()
    today = times.to_local(now, visitor).date()
    start, end = calendar.window(view, day)
    asked = queries.scoped(queries.public(), f)
    # The ones held every day would fill every day of it.
    found = queries.overlapping(asked, start, end).filter(~queries.IS_DAILY)
    marathons = found.order_by(Marathon.starts_at, Marathon.id).all()
    meetings = queries.meetings_between(marathons, start, end) if f.hour or view != "month" else {}
    if f.hour:
        meetings = hours.keep(meetings, marathons, f.hour, visitor)
        marathons = [m for m in marathons if meetings[m.id]]
    shown = {c["marathon"].id: c for c in cards(marathons, visitor)}
    tables = {mid: c["table"] for mid, c in shown.items()}
    data = {
        "view": view,
        "day": day,
        "today": today,
        "title": calendar.title(view, day),
        "previous": calendar.step(view, day, -1),
        "following": calendar.step(view, day, 1),
        "now_mark": calendar.now_mark(view, day, visitor),
        "agenda": calendar.agenda(marathons, tables, view, day, visitor, today) if view != "day" else [],
        "cards": shown,
        "every_day": asked.filter(queries.IS_DAILY).count(),
    }
    if view == "month":
        data["weeks"] = calendar.month(marathons, tables, day, visitor, today)
        return data
    data["lines"] = calendar.lines(marathons, tables, meetings, view, day, visitor)
    first = calendar.span(view, day)[0]
    data["days"] = [first + timedelta(days=i) for i in range(7 if view == "week" else 1)]
    return data


def _visible(marathon):
    """Whether this visitor may open it: the public ones, and drafts for the
    fellowship they belong to and for admins."""
    if marathon is None:
        return False
    owner = accounts.current()
    if marathon.is_public or (owner is not None and owner.id == marathon.account_id):
        return True
    from flask_login import current_user

    return current_user.is_authenticated and current_user.can_edit_frontend()


def _marathon_or_404(slug):
    marathon = Marathon.query.filter_by(slug=slug).first()
    if not _visible(marathon):
        abort(404)
    return marathon


@bp.route("/marathons/<slug>")
def marathon_page(slug):
    if Marathon.query.filter_by(slug=slug).first() is None:
        moved = addresses.moved_from(Marathon, slug)
        if moved is not None and _visible(moved):
            return redirect(url_for("marathons.marathon_page", slug=moved.slug), code=301)
    marathon = _marathon_or_404(slug)
    ctx = site_context()
    event_clock = request.args.get("clock") == "event"
    tz_name = marathon.timezone if event_clock else times.display_zone(marathon, ctx["mx_zone"])
    days = schedule.days(marathon, tz_name)
    more, _total = queries.find(queries.Filters(group=marathon.account.slug), ctx["mx_zone"], limit=4)
    now, upcoming = queries.now_and_next([marathon])[marathon.id]
    at = clock_at(marathon)
    return render_template(
        "marathons/marathon.html",
        marathon=marathon,
        c=card(marathon, tz_name if event_clock else ctx["mx_zone"]),
        days=days,
        open_day=schedule.current_day(days),
        facts=schedule.facts(marathon),
        usual=schedule.usual(marathon, days),
        now_meeting=now,
        next_meeting=upcoming,
        next_day=times.day_name(
            times.to_local(upcoming.starts_at, tz_name), times.to_local(times.utcnow(), tz_name).date()
        )
        if upcoming
        else "",
        clock=lambda utc: times.clock(times.to_local(utc, tz_name)),
        same_clock=times.to_local(at, marathon.timezone).utcoffset()
        == times.to_local(at, ctx["mx_zone"]).utcoffset(),
        event_clock=event_clock,
        clock_label=times.zone_label(tz_name, at),
        event_label=times.zone_label(marathon.timezone, at),
        link=f"{base_url(ctx['site'])}{url_for('marathons.marathon_page', slug=marathon.slug)}",
        more=cards([m for m in more if m.id != marathon.id][:3], ctx["mx_zone"]),
        kinds=sorted({m.kind for m in marathon.meetings if m.kind}),
        can_be_claimed=claims.can_be_claimed(marathon),
        **ctx,
    )


@bp.route("/marathons/<slug>.ics")
def marathon_ics(slug):
    marathon = _marathon_or_404(slug)
    raw, meeting = request.args.get("meeting", ""), None
    if raw.isdigit():
        meeting = MarathonMeeting.query.filter_by(id=int(raw), marathon_id=marathon.id).first_or_404()
    url = f"{base_url(SiteSetting.query.first())}{url_for('marathons.marathon_page', slug=marathon.slug)}"
    body = ics.calendar(marathon, url, meeting=meeting, every=request.args.get("every") == "1")
    resp = make_response(body)
    resp.headers["Content-Type"] = "text/calendar; charset=utf-8"
    name = slugify(meeting.title) if meeting is not None and meeting.title else marathon.slug
    resp.headers["Content-Disposition"] = f'attachment; filename="{name}.ics"'
    return resp


@bp.route("/fellowships")
def fellowships():
    ctx = site_context()
    f = queries.from_args(request.args)
    groups, (after, count) = queries.groups(f), paging.part()
    shown, ahead = groups[after : after + count], {}
    coming = queries.public().filter(Marathon.ends_at > times.utcnow(), Marathon.status == "published")
    for m in coming.order_by(*queries.soonest(times.utcnow())):
        ahead.setdefault(m.account_id, []).append(m)
    firsts = {c["marathon"].account_id: c for c in cards([ms[0] for ms in ahead.values()], ctx["mx_zone"])}
    return render_template(
        "marathons/fellowships.html",
        f=f,
        groups=shown,
        total=len(groups),
        more=paging.following(after, len(shown), len(groups)),
        ahead={gid: {"count": len(ms), "next": firsts[gid]} for gid, ms in ahead.items()},
        programs=queries.group_programs(),
        program_counts=queries.upcoming_counts(),
        **ctx,
    )


@bp.route("/fellowships/<slug>")
def fellowship_page(slug):
    group = MarathonAccount.query.filter_by(slug=slug, status="approved").first()
    if group is None:
        moved = addresses.moved_from(MarathonAccount, slug)
        if moved is None or not moved.is_approved:
            abort(404)
        return redirect(url_for("marathons.fellowship_page", slug=moved.slug), code=301)
    ctx = site_context()
    f = queries.Filters(group=slug)
    ahead, _n = queries.find(f, ctx["mx_zone"])
    after, count = paging.part()
    past, past_total = queries.find(
        queries.Filters(group=slug, when="past"), ctx["mx_zone"], limit=count, offset=after
    )
    return render_template(
        "marathons/fellowship.html",
        group=group,
        region_used=(group.region or "").lower()
        in [r.lower() for r in queries.distinct_values(queries.PLACE)],
        upcoming=cards(ahead, ctx["mx_zone"]),
        past=cards(past, ctx["mx_zone"]),
        past_total=past_total,
        more=paging.following(after, len(past), past_total),
        **ctx,
    )


@bp.route("/pub/marathon-art/<stored>")
def artwork_file(stored):
    """A picture, or its JPEG version when ``stored`` ends in .jpg. What
    doesn't say it can show WebP is sent on to the JPEG."""
    if not artwork.is_ours(stored):
        abort(404)
    size = request.args.get("thumb", "")
    size = int(size) if size.isdigit() and int(size) in ALLOWED_SIZES else None
    as_jpeg = artwork.jpeg_name(stored)
    if as_jpeg and "image/webp" not in request.headers.get("Accept", ""):
        resp = redirect(art_url(as_jpeg, size))
        # Kept by a cache, it would send every browser to the JPEG.
        resp.headers.update({"Cache-Control": "private, no-store", "Vary": "Accept"})
        return resp
    name, folder = artwork.sized(stored, size), current_app.config["UPLOAD_FOLDER"]
    if not name or not os.path.isfile(os.path.join(folder, name)):
        abort(404)
    resp = send_from_directory(folder, name)
    resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    if as_jpeg:
        resp.headers["Vary"] = "Accept"
    return resp


@bp.route("/pub/marathon-logo/<any(light, dark):made_for>.png")
def email_logo(made_for):
    """The website's logo in the emails. The address stays the same when the
    logo changes, so the emails already sent keep one."""
    data = logos.email_png(settings.get(SiteSetting.query.first()), made_for)
    if data is None:
        abort(404)
    resp = make_response(data)
    resp.headers.update({"Content-Type": "image/png", "Cache-Control": "public, max-age=86400"})
    return resp
