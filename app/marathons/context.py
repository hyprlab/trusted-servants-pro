# SPDX-License-Identifier: AGPL-3.0-or-later
"""What every page of the Marathon website renders with, and the pieces its
templates and builder elements share."""

from flask import render_template, request, url_for

from ..login_bg import luminance
from ..models import Page, SiteSetting
from ..thumbnails import image_dimensions
from . import (
    accounts,
    artwork,
    footer,
    freshness,
    logos,
    parts,
    queries,
    schedule,
    search,
    settings,
    themes,
    times,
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


def card(marathon, visitor, counts=None, live=None):
    """A marathon as the cards and lists show it."""
    now = times.utcnow()
    tz_name = times.display_zone(marathon, visitor)
    start, end = times.to_local(marathon.starts_at, tz_name), times.to_local(marathon.ends_at, tz_name)
    today = times.to_local(now, tz_name).date()
    current, following = (live or {}).get(marathon.id, (None, None))
    return {
        "marathon": marathon,
        "url": url_for("marathons.marathon_page", slug=marathon.slug),
        "color": marathon.color,
        "ink": ink_on(marathon.color),
        "code": marathon.program.code if marathon.program else "",
        "dates": times.date_range(start, end),
        "start": start,
        "end": end,
        "start_clock": times.short_clock(start),
        "end_clock": times.short_clock(end),
        "day": times.day_name(start, today),
        "hours": f"{times.short_clock(start)} to {times.short_clock(end)}",
        "left": times.about(marathon.ends_at - now),
        "length": times.duration(start, end),
        "zone": times.zone_label(tz_name, marathon.starts_at),
        "count": (counts or {}).get(marathon.id, 0),
        "live": marathon.starts_at <= now < marathon.ends_at and marathon.status == "published",
        "over": marathon.ends_at <= now,
        "canceled": marathon.status == "canceled",
        "now": current,
        "next": following,
        "next_time": times.clock(times.to_local(following.starts_at, tz_name)) if following else "",
        "format": FORMAT_NAMES.get(marathon.format, ""),
        "occasion": OCCASION_NAMES.get(marathon.occasion, ""),
    }


def cards(marathons, visitor):
    counts, live = queries.meeting_counts(marathons), queries.now_and_next(marathons)
    return [card(m, visitor, counts, live) for m in marathons]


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

    here, menu = parts.of(site), parts.nav_model(site).in_order()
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
