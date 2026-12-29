# SPDX-License-Identifier: AGPL-3.0-or-later
"""What every page of the Marathon website renders with, and the pieces its
templates and builder elements share."""

from flask import render_template, request, url_for

from ..login_bg import luminance
from ..models import Page, SiteSetting
from ..models.marathons import MarathonMeeting, MarathonNavItem
from ..thumbnails import image_dimensions
from . import (
    accounts,
    artwork,
    footer,
    freshness,
    hours,
    logos,
    parts,
    schedule,
    search,
    settings,
    themes,
    times,
    timetable,
)
from .vocab import FORMAT_NAMES, OCCASION_NAMES


def base_url(site):
    """The address links are copied with: Site URL when it is set."""
    return ((site.site_url if site else "") or request.url_root).rstrip("/")


def join_url():
    """Where a group asks for an account: the page that holds the sign-up
    form (the builder's ``mx_join``), or the form's own page without one."""
    found = Page.query.filter_by(site_kind="marathon", is_published=True, is_private=False)
    row = found.filter(Page.blocks_json.contains('"mx_join"')).order_by(Page.id).with_entities(Page.slug)
    slug = row.limit(1).scalar()
    return f"/{slug}" if slug else url_for("marathons.join")


def ink_on(color):
    """Text that reads on a color: white, or near black on a light one."""
    return "#17131a" if luminance(color) > 0.26 else "#ffffff"


def _next_in_words(at, today):
    """ "Next today at 3 PM"."""
    day = times.day_name(at, today)
    return f"Next {day.lower() if day in ('Today', 'Tomorrow') else day} at {times.short_clock(at)}"


def _time_of(marathon, table, tz_name, now):
    """What a card says about a marathon's time, on one clock."""
    is_published, over = marathon.status == "published", marathon.ends_at <= now
    live = is_published and table.is_on(now)
    begun = is_published and marathon.starts_at <= now and bool(table.left(now))
    again = table.following(now)
    turn = None if over or not is_published else table.turn(now)
    # The day a list has it under: today while it is on, else its next one.
    on = now if live else again if begun and again else marathon.starts_at
    return {
        "live": live,
        "begun": begun,
        "over": over,
        "on": times.to_local(on, tz_name),
        "again": _next_in_words(times.to_local(again, tz_name), times.to_local(now, tz_name).date())
        if begun and again and not live
        else "",
        "turn": f"{turn.isoformat()}Z" if turn else "",
        "left": times.about(table.left(now)),
        "length": times.duration(table.length),
        "hours": table.hours(tz_name),
    }


def clock_at(marathon):
    """The moment a marathon's clock is named for: one held every day is on in
    summer time as well."""
    return times.utcnow() if marathon.is_daily else marathon.starts_at


def _card(marathon, visitor, table, current):
    now = times.utcnow()
    tz_name = times.display_zone(marathon, visitor)
    start, end = times.to_local(marathon.starts_at, tz_name), times.to_local(marathon.ends_at, tz_name)
    return {
        "marathon": marathon,
        "table": table,
        "url": url_for("marathons.marathon_page", slug=marathon.slug),
        "color": marathon.color,
        "ink": ink_on(marathon.color),
        "code": marathon.program.code if marathon.program else "",
        "daily": marathon.is_daily,
        "nonstop": table.nonstop,
        "dates": "Every day" if marathon.is_daily else times.date_range(start, end),
        "start": start,
        "end": end,
        "start_clock": times.short_clock(start),
        "end_clock": times.short_clock(end),
        "lit": set().union(*(hours.of(*run, tz_name) for run in table.runs)),
        "zone": times.zone_label(tz_name, clock_at(marathon)),
        "count": len(table.meetings),
        "canceled": marathon.status == "canceled",
        "now": current,
        "format": FORMAT_NAMES.get(marathon.format, ""),
        "occasion": OCCASION_NAMES.get(marathon.occasion, ""),
        **_time_of(marathon, table, tz_name, now),
    }


def cards(marathons, visitor):
    """Marathons as the cards and lists show them."""
    now, tables = times.utcnow(), timetable.of(marathons)
    current = {mid: table.current(now) for mid, table in tables.items()}
    wanted = [i for i in current.values() if i]
    meetings = MarathonMeeting.query.filter(MarathonMeeting.id.in_(wanted)) if wanted else []
    on = {meeting.id: meeting for meeting in meetings}
    return [_card(m, visitor, tables[m.id], on.get(current[m.id])) for m in marathons]


def card(marathon, visitor):
    return cards([marathon], visitor)[0]


def art_url(stored, thumb=None):
    if not stored:
        return ""
    return url_for("marathons.artwork_file", stored=stored, **({"thumb": thumb} if thumb else {}))


def link_picture(stored, thumb=None):
    """The picture of a link preview: its JPEG address and its size, which
    lets a first preview show it at once. None without one."""
    if not stored:
        return None
    width, height = image_dimensions(stored) or (0, 0)
    shrink = min(1, thumb / max(width, height)) if thumb and width else 1
    return {
        "url": art_url(artwork.jpeg_name(stored) or stored, thumb),
        "is_jpeg": bool(artwork.jpeg_name(stored)),
        "width": round(width * shrink),
        "height": round(height * shrink),
    }


def _header_and_footer(site):
    """What the header and footer are drawn with, and where from. The names
    are the Fellowship website's (frontend/context.py), whose parts and page
    builder draw these too."""
    from .page_templates import parts_need_site_css

    here, menu = parts.of(site), MarathonNavItem.in_order()
    return {
        "mx_parts": here,
        "mx_parts_css": parts_need_site_css(site, menu),
        "mx_footer": footer.content(site),
        "nav_items": menu,
        "utility_bar": parts.utility_bar(site),
        "utility_bar_partial": "marathons/headers/_utility_bar.html",
        "site_parts_folder": "marathons",
        "megamenu_template_partial": "marathons/headers/_megamenu.html",
        "footer_template_key": here.frontend_footer_template,
    }


def site_context(site=None):
    """The variables of marathons/base.html."""
    from ..frontend.context import _inject_cookie_compliance

    site = site or SiteSetting.query.first()
    s = settings.get(site)
    visitor, account = times.visitor_zone(site), accounts.current()
    return {
        "site": site,
        "mx": s,
        "mx_theme": themes.find(s["theme"]),
        "mx_ink": ink_on(s["brand"]),
        "mx_accent_ink": ink_on(s["accent"]),
        "mx_account": account,
        "mx_by_admin": accounts.opened_by_admin(),
        "mx_zone": visitor,
        "mx_zones": times.COMMON_ZONES,
        "mx_zone_label": times.zone_label(visitor),
        "mx_sign": freshness.sign(account.id if account else ""),
        "mx_base_url": base_url(site),
        "mx_join_url": join_url(),
        "mx_logos": logos.versions(s),
        "mx_art": art_url,
        "mx_link_picture": link_picture,
        "mx_logo_tones": logos.tones,
        "mx_max_mb": artwork.MAX_MB,
        "mx_ink_on": ink_on,
        "search_meant": search.meant,
        "schedule_parts": schedule.PARTS,
        **_inject_cookie_compliance(),
        **_header_and_footer(site),
        "frontend_title": s["name"],
        "frontend_tagline": s["tagline"],
    }


def account_page(name, **more):
    """A page under /account."""
    return render_template(f"marathons/account/{name}.html", **more, **site_context())
