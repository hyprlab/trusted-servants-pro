# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon website's page templates, and what its builder pages render
with. A template is a whole page of marathon elements
(app/builder/elements/marathon_parts.py), ready to edit."""

import json
from dataclasses import dataclass

# How such a page fills the window: edge to edge, the elements bringing
# their own margins.
LOOK = {
    "width_mode": "full",
    "full_padding_pct": 0,
    "pad_top": 0,
    "pad_bottom": 0,
    "pad_x": 0,
    "section_gap": 76,
}


@dataclass(frozen=True)
class PageTemplate:
    """Read by the layout pickers as they read a CustomLayout row."""

    key: str
    name: str
    description: str
    parts: tuple = ()
    is_prebuilt: bool = True

    @property
    def blocks_json(self):
        """The parts' types, for the picker's small drawing."""
        return json.dumps([{"type": type_} for type_, _values in self.parts])


_ABOUT = (
    "<p>A marathon is a run of recovery meetings back to back, often all day and all night over a holiday. "
    "Groups host them so nobody has to spend a hard day alone.</p>"
)
_ACCOUNT_STEP = {
    "title": "Create an account",
    "text": "<p>One account per group. Tell us who you are and how to reach you.</p>",
}
_HOME_STEPS = [
    _ACCOUNT_STEP,
    {
        "title": "Post your marathon",
        "text": "<p>Easily upload your marathon to the site. Changes and updates happen instantly.</p>",
    },
    {
        "title": "Share it",
        "text": "<p>Share the unique marathon URL with your fellows so they can easily find it.</p>",
    },
]
_POST_STEPS = [
    _ACCOUNT_STEP,
    {
        "title": "Confirm your email",
        "text": "<p>We send you a code to type in. Then you choose a password.</p>",
    },
    {
        "title": "Post and update",
        "text": "<p>Add your marathon, its schedule and artwork. Change it any time.</p>",
    },
]
_POST_FAQ = [
    {
        "title": "Do my changes need approval?",
        "text": "<p>No. What you save on a published marathon shows right away.</p>",
    },
    {
        "title": "Do I have to type in every meeting?",
        "text": "<p>No. Every hour is laid out to fill in, or you can paste a list from an email or a spreadsheet.</p>",
    },
    {
        "title": "Can I reuse last year's marathon?",
        "text": "<p>Yes. Copy it to new dates and change what is different.</p>",
    },
]

TEMPLATES = [
    PageTemplate(
        "mx-home",
        "Home",
        "A bright hero with search, what is on now, featured marathons, the fellowship types and how to post.",
        (
            ("mx_hero", {}),
            ("mx_live", {}),
            ("mx_featured", {}),
            ("mx_fellowships", {}),
            ("mx_cta", {}),
            ("mx_steps", {"heading": "Three easy steps", "items": _HOME_STEPS}),
        ),
    ),
    PageTemplate(
        "mx-holiday",
        "Holiday",
        "Everything on for one holiday: a hero, a list you limit to an occasion, and the calendar.",
        (
            (
                "mx_hero",
                {
                    "eyebrow": "Holiday marathons",
                    "heading": "You don't have to do it",
                    "faded": "alone",
                    "text": "Meetings all day and all night, from every fellowship that is hosting.",
                    "types": False,
                },
            ),
            ("mx_live", {}),
            ("mx_list", {"heading": "All the marathons", "layout": "cards", "limit": 12}),
            ("mx_calendar", {"heading": "On the calendar"}),
        ),
    ),
    PageTemplate(
        "mx-fellowship",
        "One fellowship",
        "A landing page for a single fellowship type: choose it on the list and the live section.",
        (
            (
                "mx_title",
                {"heading": "Our marathons", "text": "Every marathon from our fellowship in one place."},
            ),
            ("mx_live", {}),
            ("mx_list", {"heading": "Coming up", "layout": "cards", "limit": 12}),
            ("mx_text", {"heading": "About our fellowship"}),
        ),
    ),
    PageTemplate(
        "mx-host",
        "Post a marathon",
        "Where groups sign up: the account form, how posting works, and questions.",
        (
            (
                "mx_title",
                {
                    "heading": "Post a marathon",
                    "text": "A free listing with your schedule, meeting link and artwork, on a page that's easy to "
                    "share.",
                },
            ),
            ("mx_join", {}),
            ("mx_steps", {"items": _POST_STEPS}),
            ("mx_faq", {"items": _POST_FAQ}),
        ),
    ),
    PageTemplate(
        "mx-about",
        "About",
        "What a marathon is, what the site does, and a closing call to action. Add the Person element to say "
        "who runs it.",
        (
            ("mx_title", {"heading": "About this site", "text": ""}),
            ("mx_text", {"heading": "What a marathon is", "html": _ABOUT, "lead": True}),
            ("mx_points", {}),
            ("mx_cta", {}),
        ),
    ),
    PageTemplate(
        "mx-program",
        "Program board",
        "Today's meetings hour by hour across every marathon, for a screen or a busy day.",
        (
            ("mx_title", {"heading": "Today, hour by hour", "text": ""}),
            ("mx_live", {"heading": ""}),
            ("mx_calendar", {"view": "day"}),
        ),
    ),
    PageTemplate("mx-blank", "Blank", "A page title and nothing else.", (("mx_title", {}),)),
]
BY_KEY = {t.key: t for t in TEMPLATES}


def tree_json(template, title=""):
    """A template as a page's content. Its title element takes the page's
    title when the template has no wording of its own."""
    from ..builder import render as R
    from ..builder.elements.marathon_parts import DEFAULTS

    nodes = []
    for type_, values in template.parts:
        values = {**DEFAULTS[type_], **values}
        if title and type_ == "mx_title" and template.key in ("mx-blank", "mx-about"):
            values["heading"] = title
        nodes.append({"id": R.new_id(), "type": type_, "props": {"content": {"mx": values}}, "children": []})
    return json.dumps({"id": "root", "type": "root", "props": {}, "children": nodes})


def fill(page, key):
    """Give a page a template's content and look."""
    page.layout_key = key
    if key in BY_KEY:
        page.blocks_json = tree_json(BY_KEY[key], page.title)
    for name, value in LOOK.items():
        setattr(page, name, value)


def is_changed(page):
    """Whether a page has other elements than its template gave it."""
    template = BY_KEY.get(page.layout_key if page else "")
    if template is None:
        return False
    from ..builder.legacy import load

    now = [n.get("type") for n in load(page.blocks_json or "[]").get("children") or []]
    return now != [type_ for type_, _values in template.parts]


# ———— Rendering ————


def needs_site_css(tree):
    """Whether a page holds elements the marathon styles don't cover."""
    from ..builder import render as R
    from ..builder.elements import marathon_parts, marathon_site, megamenu_parts, site_parts

    own = {"root", *marathon_parts.TYPES, *marathon_site.TYPES, *megamenu_parts.TYPES, *site_parts.TYPES}
    return any(n.get("type") not in own for n in R.walk(tree))


def parts_need_site_css(site, nav_items):
    """Whether the header, the footer or a mega menu made in the page builder
    does."""
    from ..builder.site_convert import stored

    trees = [stored(site, "header"), stored(site, "footer")]
    trees += [ni.megamenu_tree for ni in nav_items if ni.has_megamenu]
    return any(needs_site_css(tree) for tree in trees if tree)


def page_context(site, tree=None):
    """What frontend/page.html renders a Marathon website page with. Without
    a tree (the builder's canvas) every style is loaded."""
    from .context import site_context

    return {
        **site_context(site),
        "page_base": "marathons/base.html",
        "site_css": tree is None or needs_site_css(tree),
        "block_content": {},
        "meetings_groups": [],
        "events_list": [],
        "popups": [],
    }
