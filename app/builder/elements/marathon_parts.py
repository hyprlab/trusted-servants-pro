# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon website's elements: its hero, what is on now, featured
marathons, a filterable list, a calendar, the fellowship types, and the text
sections its page templates are made of.

Each is drawn by templates/marathons/parts/<name>.html with the site's own
styles (static/marathons/css), so a page of them alone loads nothing of the
other website's. They are offered only while the Marathon website is on
(builder_routes.hidden_types)."""

from __future__ import annotations

import re
from datetime import timedelta

from flask import current_app
from markupsafe import Markup

from ._marathon_design import DESIGN
from .menu import lucide
from .site_parts import _finish, _notice

GROUP = "mx"
MAX_CARDS = 24


# ———— Values ————


def _values(node) -> dict:
    mx = ((node.get("props") or {}).get("content") or {}).get(GROUP)
    return {**DEFAULTS.get(node.get("type"), {}), **(mx if isinstance(mx, dict) else {})}


def _text(v, key):
    value = v.get(key)
    return value.strip() if isinstance(value, str) else ""


def _number(v, key, low, high, default):
    try:
        return max(low, min(high, int(v.get(key) or default)))
    except (TypeError, ValueError):
        return default


def _program(v):
    from ...models import db
    from ...models.marathons import MarathonProgram

    raw = str(v.get("program_id") or "")
    return db.session.get(MarathonProgram, int(raw)) if raw.isdigit() else None


def _filters(v):
    """The marathons an element is limited to."""
    from ...marathons.queries import Filters
    from ...marathons.vocab import OCCASION_NAMES

    program, occasion, fmt = _program(v), v.get("occasion"), v.get("format")
    return Filters(
        types=(program.slug,) if program else (),
        occasion=occasion if occasion in OCCASION_NAMES else "",
        format=fmt if fmt in ("online", "in_person") else "",
        when=v.get("when") if v.get("when") in ("live", "week", "month", "daily", "past") else "upcoming",
    )


# ———— What each one shows ————


def _next_day(mx):
    """The published marathons of the next 24 hours, each with the hours of
    the day it has a meeting in, once for every meeting."""
    from ...marathons import hours, queries, times

    now = times.utcnow()
    until = now + timedelta(hours=24)
    marathons = [m for m in queries.overlapping(queries.public(), now, until) if m.status == "published"]
    meetings = queries.meetings_between(marathons, now, until)
    here = times.to_local(now, mx["mx_zone"])

    def on(m, row):
        clock = times.display_zone(m, mx["mx_zone"])
        return hours.of(max(row.starts_at, now), min(row.ends_at, until), clock)

    found = [(m, [on(m, row) for row in meetings.get(m.id, [])]) for m in marathons]
    return found, here.hour + here.minute / 60


def _busy(found):
    """How many meetings are on in each hour, and how many there are."""
    rows = [hours for _, meetings in found for hours in meetings]
    return {"hours": [sum(h in r for r in rows) for h in range(24)], "ahead": len(rows)}


def _dial(mx):
    """The hours of the next day, and where on the clock it is now."""
    found, at = _next_day(mx)
    return {**_busy(found), "hour_now": at}


def _street(mx):
    """The same, with the marathons as buildings, busiest first: which of
    the 24 hours each has a meeting in."""
    found, at = _next_day(mx)
    lit = [{"marathon": m, "hours": set().union(*meetings)} for m, meetings in found if meetings]
    lit.sort(key=lambda b: -len(b["hours"]))
    return {**_busy(found), "hour_now": at, "buildings": lit[:10]}


def _flyers(mx):
    """The marathons whose flyers hang on the wall."""
    return {"flyers": _featured({"limit": 7}, mx)["cards"]}


def _next_card(mx):
    """The marathon the framed hero shows: the first featured one, else the
    soonest."""
    found = _featured({"limit": 1}, mx)["cards"]
    return {"next_card": found[0] if found else None}


# What a theme's form of the hero draws beside its words.
FORMS = {"dial": _dial, "frame": _next_card, "street": _street, "wall": _flyers}


def _hero(v, mx):
    """The types with a marathon, busiest first, and what the theme's form
    of the hero draws."""
    from ...marathons import queries

    counts = queries.upcoming_counts()
    listed = queries.listed_programs()
    busiest = sorted(listed, key=lambda p: -counts.get(p.id, 0))
    more = FORMS.get(mx["mx_theme"].hero)
    return {
        "tiles": busiest if v.get("tiles") else [],
        "types": [p for p in listed if counts.get(p.id)][:10] if v.get("types") else [],
        **(more(mx) if more else {}),
    }


def _live(v, mx):
    """The meetings on now, then the ones starting within a day."""
    from ...marathons import context, queries, times

    now, limit = times.utcnow(), _number(v, "limit", 2, 12, 6)
    soon = queries.overlapping(queries.scoped(queries.public(), _filters(v)), now, now + timedelta(hours=24))
    marathons = [m for m in soon.limit(60) if m.status == "published"]
    rows = []
    for m in marathons:
        current, following = queries.now_and_next([m])[m.id]
        meeting = current or following
        if meeting is None or meeting.starts_at > now + timedelta(hours=24):
            continue
        clock = times.display_zone(m, mx["mx_zone"])
        at = times.to_local(meeting.ends_at if current else meeting.starts_at, clock)
        rows.append(
            {
                "marathon": m,
                "meeting": meeting,
                "live": current is not None,
                "at": times.clock(at),
                "day": times.day_name(at, times.to_local(now, clock).date()),
                "sort": (current is None, meeting.starts_at),
                "color": m.color,
                "ink": context.ink_on(m.color),
            }
        )
    rows.sort(key=lambda r: r["sort"])
    return {"rows": rows[:limit], "any_live": any(r["live"] for r in rows)}


def _featured(v, mx):
    """The ones the admin featured, filled up with the soonest. The ones held
    every day have a section of their own (mx_daily)."""
    from ...marathons import queries
    from ...marathons.context import cards
    from ...models.marathons import Marathon

    limit = _number(v, "limit", 1, 7, 5)
    f = _filters(v)
    now = queries.times.utcnow()
    ahead = queries.scoped(queries.public(), f).filter(Marathon.ends_at > now, Marathon.status == "published")
    ahead = ahead.filter(Marathon.is_featured | ~queries.IS_DAILY)
    found = ahead.order_by(Marathon.is_featured.desc(), *queries.soonest(now)).limit(limit)
    return {"cards": cards(found.all(), mx["mx_zone"])}


def _daily(v, mx):
    """The ones held every day of the year: those that are on first, then by
    when they start."""
    from dataclasses import replace

    from ...marathons import queries
    from ...marathons.context import cards

    f = replace(_filters(v), when="daily")
    found = cards(queries.find(f, mx["mx_zone"])[0], mx["mx_zone"])
    found = [c for c in found if not c["canceled"]]
    found.sort(key=lambda c: (not c["live"], c["on"], c["marathon"].title.lower()))
    return {"cards": found[: _number(v, "limit", 1, MAX_CARDS, 12)], "total": len(found), "f": f}


def lead_with_daily(tree, mx):
    """Put the marathons held every day before the sections of what is on now
    and coming up, while those have none to show."""
    nodes = tree.get("children") or []
    kinds = [n.get("type") for n in nodes]
    if "mx_daily" not in kinds:
        return
    at = kinds.index("mx_daily")
    ahead = [n for n in nodes[:at] if n.get("type") in ("mx_featured", "mx_live")]
    # The featured ones first: one short query, and mostly the answer.
    for node in sorted(ahead, key=lambda n: n["type"]):
        data = PARTS[node["type"]][1](_values(node), mx)
        if data.get("cards") or data.get("rows"):
            return
    if ahead:
        nodes.insert(nodes.index(ahead[0]), nodes.pop(at))


def _list(v, mx):
    from ...marathons import queries
    from ...marathons.context import cards
    from ...marathons.views import filter_lists

    f = _filters(v)
    found, total = queries.find(f, mx["mx_zone"], limit=_number(v, "limit", 1, MAX_CARDS, 6))
    return {
        "f": f,
        "cards": cards(found, mx["mx_zone"]),
        "total": total,
        **(filter_lists() if v.get("filters") else {}),
    }


def _calendar(v, mx):
    from ...marathons import times
    from ...marathons.views import calendar_data

    f = _filters(v)
    today = times.to_local(times.utcnow(), mx["mx_zone"]).date()
    view = v.get("view") if v.get("view") in ("month", "week", "day") else "month"
    return {"f": f, "cal": calendar_data(f, view, today, mx["mx_zone"])}


def _fellowships(v, mx):
    from ...marathons import queries

    counts = queries.upcoming_counts()
    programs = [p for p in queries.listed_programs() if counts.get(p.id) or not v.get("hide_quiet")]
    return {"programs": programs, "program_counts": counts}


def _rich(v, mx):
    from ...setup.filters import safe_rich_html

    return {"html": safe_rich_html(v.get("html"))}


def _items(v, mx):
    from ...setup.filters import safe_rich_html as clean

    items = [i for i in v.get("items") or [] if isinstance(i, dict)]
    return {"items": [{"title": str(i.get("title") or ""), "html": clean(i.get("text"))} for i in items]}


def _points(v, mx):
    from ..render import icon_svg

    out = _items(v, mx)["items"]
    icons = [i.get("icon") for i in v.get("items") or [] if isinstance(i, dict)]
    return {"items": [{**item, "icon": icon_svg(icon)} for item, icon in zip(out, icons, strict=True)]}


def _person(v, mx):
    """The person's photo, words and links, and the way to give while the
    donations are on (the Donations screen)."""
    from ...marathons.donations import summary

    photo = v.get("photo") if isinstance(v.get("photo"), dict) else {}
    given = summary(mx["site"]) if v.get("donate") else None
    links = [i for i in v.get("links") or [] if isinstance(i, dict) and i.get("label") and i.get("url")]
    return {**_rich(v, mx), "photo": photo, "links": links, "give": given if given and given["url"] else None}


def _join(v, mx):
    from ...marathons.joining import form_vars

    return form_vars()


# ———— Drawing ————


def _context(ctx) -> dict:
    """The site's variables, worked out once for a page."""
    found = getattr(ctx, "marathon_vars", None)
    if found is None:
        from ...marathons.context import site_context

        found = ctx.marathon_vars = site_context()
    return found


def _picked(value):
    """A Design panel's color as a hex: its own, the design color it names,
    or a gradient's first; "" for anything else."""
    from ...design import resolve_design
    from ...models import SiteSetting

    if isinstance(value, dict):
        value = value.get("@base") or value.get("value")
    if isinstance(value, dict):
        return _picked(value)
    named = re.match(r"var\(--fe-([a-z0-9-]+)", str(value or ""))
    if named:
        value = resolve_design(SiteSetting.query.first()).get(named[1].replace("-", "_"))
    found = re.search(r"#[0-9a-fA-F]{6}\b", str(value or ""))
    return found[0] if found else ""


def _ink(p):
    """Text that reads on a background color picked in the Design panel, as
    the root's style, until a text color is picked too."""
    from ...marathons.context import ink_on

    design = p.get("design") or {}
    color = _picked((design.get("background") or {}).get("color"))
    if not color or _picked((design.get("colors") or {}).get("text")):
        return ""
    ink = ink_on(color)
    return Markup(' style="--mx-ink: {0}; --mx-top-ink: {0}; --mx-soft: {0}; color: {0}"').format(ink)


def render(node, p, doc_id, ctx) -> Markup:
    kind = node.get("type") or ""
    name, fill = PARTS[kind]
    mx = _context(ctx)
    v = _values(node)
    data = fill(v, mx) if fill else {}
    first = not getattr(ctx, "marathon_h1", False)
    if kind in ("mx_hero", "mx_title"):
        ctx.marathon_h1 = True
    template = current_app.jinja_env.get_template(f"marathons/parts/{name}.html")
    html = template.render(
        v={k: _text(v, k) if isinstance(val, str) else val for k, val in v.items()},
        heading_tag="h1" if first else "h2",
        part_id=f"mx-{doc_id}-{node.get('id')}",
        look=_ink(p),
        **mx,
        **data,
    )
    return _finish(node, p, html.strip(), doc_id, ctx, LABELS[kind])


PARTS = {
    "mx_hero": ("hero", _hero),
    "mx_title": ("title", None),
    "mx_live": ("live", _live),
    "mx_featured": ("featured", _featured),
    "mx_daily": ("daily", _daily),
    "mx_list": ("list", _list),
    "mx_calendar": ("calendar", _calendar),
    "mx_fellowships": ("fellowships", _fellowships),
    "mx_text": ("text", _rich),
    "mx_steps": ("steps", _items),
    "mx_points": ("points", _points),
    "mx_faq": ("faq", _items),
    "mx_person": ("person", _person),
    "mx_cta": ("cta", None),
    "mx_join": ("join", _join),
}
TYPES = tuple(PARTS)

# TS Pro blocks that show the Fellowship website's own content.
FELLOWSHIP_BLOCKS = (
    "ts_meetings",
    "ts_events",
    "ts_library",
    "ts_blog_list",
    "ts_intergroup_member",
    "ts_intergroup_member_roster",
)


# ———— Definitions ————


def _c(key, label, type_="text", **more):
    return {"key": key, "label": label, "type": type_, "layout": "vertical", "responsive": False, **more}


def _pairs(pairs):
    return [{"value": value, "label": label} for value, label in pairs]


def _switch(key, label, **more):
    return _c(key, label, "toggle", **{"layout": "inline", **more})


def _buttons():
    return [
        _c("button", "Button text"),
        _c("url", "Button link", help="A page on this site such as /marathons, or a full address."),
    ]


def _heading(text="Text"):
    return [_c("heading", "Heading"), _c("text", text, multiline=True)]


def _scope(*, when=False):
    from ...marathons.vocab import OCCASIONS

    out = [
        _c("program_id", "Fellowship type", "select", options_from="marathon_programs"),
        _c("occasion", "Occasion", "select", options=_pairs([("", "Any occasion"), *OCCASIONS])),
        _c(
            "format",
            "Online or in person",
            "select",
            options=_pairs([("", "Both"), ("online", "Online"), ("in_person", "In person")]),
        ),
    ]
    choices = [
        ("", "Coming up"),
        ("live", "Happening now"),
        ("week", "Next 7 days"),
        ("month", "Next 30 days"),
        ("daily", "Every day"),
    ]
    if when:
        out.append(_c("when", "When", "select", options=_pairs([*choices, ("past", "Past")])))
    return out


def _repeater(label, button, title, text, *more):
    return _c(
        "items",
        label,
        "repeater",
        item_label="{title}",
        default_title=title,
        button_name=button,
        fields=[*more, _c("title", title), _c("text", text, "richtext")],
    )


def _el(type_, label, icon, controls, defaults, about=""):
    children = ([_notice(about)] if about else []) + controls
    section = {
        "key": GROUP,
        "label": "Content",
        "type": "section",
        "layout": "vertical",
        "children": children,
    }
    return {
        "type": type_,
        "v": 2,
        "label": label,
        "icon": icon,
        "category": "marathons",
        "order": TYPES.index(type_) + 1,
        "ssr": True,
        "container": False,
        "theme": True,
        "controls": {"content": [section], "design": DESIGN[type_]},
        "defaults": {"content": {GROUP: defaults}},
    }


ELEMENTS = [
    _el(
        "mx_hero",
        "Marathon hero",
        "sparkles",
        [
            _c("eyebrow", "Small line above"),
            _c("heading", "Heading"),
            _c("faded", "Last words, slanted"),
            _c("text", "Text", multiline=True),
            _switch("search", "Search box"),
            _switch("types", "Fellowship types to choose"),
            _switch("hide_zone", "Hide the time zone button"),
            _switch(
                "tiles", "Fellowships in the picture", help="The tiles, lines or blocks around the words."
            ),
            _switch(
                "still",
                "Keep the picture still",
                help="Otherwise it moves and follows the mouse, except for visitors whose device asks for "
                "less motion.",
            ),
            *_buttons(),
            _c("button2", "Second button text"),
            _c("url2", "Second button link"),
        ],
        {
            "eyebrow": "",
            "heading": "Recovery around the",
            "faded": "clock",
            "text": "Find a marathon meeting for the holidays, online or in-person",
            "search": True,
            "types": True,
            "hide_zone": False,
            "tiles": True,
            "still": False,
            "button": "",
            "url": "",
            "button2": "",
            "url2": "",
        },
    ),
    _el(
        "mx_title",
        "Page title",
        "heading",
        _heading(),
        {"heading": "Page title", "text": ""},
    ),
    _el(
        "mx_live",
        "On now and up next",
        "radio",
        [*_heading(), *_scope(), _c("limit", "How many", "number", min=2, max=12)],
        {"heading": "On now and up next", "text": "", "limit": 6},
        "The meetings on right now, then the ones in the next 24 hours. With none, visitors see nothing here.",
    ),
    _el(
        "mx_featured",
        "Featured marathons",
        "star",
        [*_heading(), *_scope(), _c("limit", "How many", "number", min=1, max=7), *_buttons()],
        {"heading": "Coming up", "text": "", "limit": 5, "button": "See all marathons", "url": "/marathons"},
        "The marathons you feature on the Marathons screen come first, then the soonest ones. "
        "Those held every day show here only when you feature them. With none, visitors see nothing here.",
    ),
    _el(
        "mx_daily",
        "Every day",
        "repeat",
        [*_heading(), *_scope(), _c("limit", "How many", "number", min=1, max=MAX_CARDS)],
        {"heading": "Every day of the year", "text": "", "limit": 12},
        "The marathons held every day, the ones that are on first. With none, visitors see nothing here.",
    ),
    _el(
        "mx_list",
        "Marathon list",
        "list",
        [
            *_heading(),
            *_scope(when=True),
            _c("layout", "Layout", "select", options=_pairs([("cards", "Cards"), ("list", "List")])),
            _c("limit", "How many", "number", min=1, max=MAX_CARDS),
            _switch("filters", "Filter bar", help="Searching opens the full list."),
        ],
        {"heading": "Marathons", "text": "", "layout": "list", "limit": 6, "filters": False},
    ),
    _el(
        "mx_calendar",
        "Marathon calendar",
        "calendar",
        [
            *_heading(),
            _c(
                "view",
                "View",
                "select",
                options=_pairs([("month", "Month"), ("week", "Week"), ("day", "Day")]),
            ),
            *_scope(),
        ],
        {"heading": "", "text": "", "view": "month"},
    ),
    _el(
        "mx_fellowships",
        "Fellowship types",
        "users",
        [*_heading(), _switch("hide_quiet", "Only types with something coming up")],
        {"heading": "Choose your fellowship", "text": "", "hide_quiet": False},
    ),
    _el(
        "mx_text",
        "Text section",
        "type",
        [
            _c("heading", "Heading"),
            _c("html", "Text", "richtext"),
            _switch("lead", "Large first paragraph"),
            *_buttons(),
        ],
        {"heading": "", "html": "<p>Write something here.</p>", "lead": False, "button": "", "url": ""},
    ),
    _el(
        "mx_steps",
        "Numbered steps",
        "list-ordered",
        [*_heading(), _repeater("Steps", "Add step", "Step", "Text")],
        {
            "heading": "How it works",
            "text": "",
            "items": [
                {
                    "title": "Create an account",
                    "text": "<p>Tell us your group's name and how to reach you.</p>",
                },
                {
                    "title": "Confirm your email",
                    "text": "<p>We send you a code to type in. Then you get your password.</p>",
                },
                {
                    "title": "Post your marathon",
                    "text": "<p>Add the schedule, the meeting link and your artwork.</p>",
                },
            ],
        },
    ),
    _el(
        "mx_points",
        "Points",
        "layout-list",
        [*_heading(), _repeater("Points", "Add point", "Point", "Text", _c("icon", "Icon", "icon"))],
        {
            "heading": "Features",
            "text": "",
            "items": [
                {
                    "icon": lucide("calendar-search"),
                    "title": "Centralized directory",
                    "text": "<p>Marathons from almost every 12-step fellowship can be posted here. Each is "
                    "searchable and filterable so users can find the one that's right for them.</p>",
                },
                {
                    "icon": lucide("link"),
                    "title": "A dedicated page for each marathon",
                    "text": "<p>Displaying the full schedule, how to join, and a short link that's easy to share. "
                    "Times show in your own time zone.</p>",
                },
                {
                    "icon": lucide("users-round"),
                    "title": "Self-serviced by your group",
                    "text": "<p>Each group has an account and changes its own schedule, links and artwork. "
                    "Changes are posted immediately.</p>",
                },
                {
                    "icon": lucide("hand-heart"),
                    "title": "Free forever",
                    "text": "<p>Marathon Meetings will forever be free to use for any 12-step group that needs "
                    "it. We are donor supported. Please consider chipping in to help with our hosting costs.</p>",
                },
            ],
        },
    ),
    _el(
        "mx_faq",
        "Questions and answers",
        "circle-help",
        [*_heading(), _repeater("Questions", "Add question", "Question", "Answer")],
        {
            "heading": "Questions",
            "text": "",
            "items": [
                {
                    "title": "What is a marathon meeting?",
                    "text": "<p>Meetings back to back, often all day and night over a holiday.</p>",
                }
            ],
        },
    ),
    _el(
        "mx_person",
        "Person",
        "circle-user-round",
        [
            _c("photo", "Photo", "media"),
            _c("heading", "Heading"),
            _c("html", "Text", "richtext"),
            _c(
                "links",
                "Links",
                "repeater",
                item_label="{label}",
                default_title="Link",
                button_name="Add link",
                fields=[_c("label", "Label"), _c("url", "Address")],
            ),
            _switch(
                "donate",
                "Donation link",
                help="The link and wording from the Donations screen, while donations are on.",
            ),
        ],
        {
            "photo": {},
            "heading": "Who makes this",
            "html": "<p>Write something here.</p>",
            "links": [],
            "donate": False,
        },
    ),
    _el(
        "mx_cta",
        "Call to action",
        "megaphone",
        [*_heading(), *_buttons()],
        {
            "heading": "Hosting a marathon?",
            "text": "Post it here so people can find it. It takes a few minutes, and you can change it any time.",
            "button": "Post a marathon",
            "url": "/account/join",
        },
    ),
    _el(
        "mx_join",
        "Sign-up form",
        "user-plus",
        _heading(),
        {"heading": "Create an account", "text": ""},
        "Groups create their account here, and every link to sign up leads to the page that holds it. Who can "
        "sign up, and the text it shows without one of its own, are under Groups.",
    ),
]
DEFAULTS = {el["type"]: el["defaults"]["content"][GROUP] for el in ELEMENTS}
LABELS = {el["type"]: el["label"] for el in ELEMENTS}
RENDERERS = dict.fromkeys(TYPES, render)
