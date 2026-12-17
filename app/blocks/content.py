# SPDX-License-Identifier: AGPL-3.0-or-later
"""The homepage block-content store: each block type's default copy, the
reader that merges saved copy over it, and the parsers for the admin's
pipe-delimited text areas.
"""

import json
import re as _re

from .listings import EVENTS_DEFAULTS, MEETINGS_DEFAULTS

# Default content used when a block hasn't been customized yet.
DEFAULTS = {
    "features": {
        "heading": "What we offer",
        "subheading": "Everything a fellowship needs to stay connected and welcoming.",
        "items": [
            {
                "icon": "calendar",
                "icon_color": "",
                "icon_size": "",
                "title": "Live schedule",
                "body": "Every meeting, every day. In-person, online, and hybrid options across the entire region — kept up to date by trusted servants.",
                "href": "",
                "open_in_new_tab": False,
            },
            {
                "icon": "users",
                "icon_color": "",
                "icon_size": "",
                "title": "Welcoming fellowship",
                "body": "The only requirement is a desire to stop using. No dues, no fees — we're entirely self-supported by our own contributions.",
                "href": "",
                "open_in_new_tab": False,
            },
            {
                "icon": "phone",
                "icon_color": "",
                "icon_size": "",
                "title": "24/7 helpline",
                "body": "Confidential, free support whenever you need it. Speak to someone who's been there and made it through.",
                "href": "",
                "open_in_new_tab": False,
            },
        ],
    },
    "cta": {
        "heading": "You don't have to do this alone.",
        "body": "Find a meeting today, or call our helpline 24/7. Whatever step is next, we're here for it.",
        "primary_label": "Find a Meeting",
        "primary_url": "#meetings",
        "secondary_label": "Need Help Now?",
        "secondary_url": "#contact",
    },
    "stats": [
        {"num": "7", "label": "Days a week"},
        {"num": "24/7", "label": "Helpline coverage"},
        {"num": "3", "label": "Meeting formats"},
        {"num": "$0", "label": "Dues & fees"},
    ],
    "testimonials": [
        {
            "quote": "My first meeting felt like coming home. I haven't missed one since.",
            "attribution": "Member, four years sober",
        },
        {
            "quote": "The hotline picked up at 2 a.m. on the worst night of my life. Someone was there. It saved me.",
            "attribution": "Newcomer, six months in",
        },
        {
            "quote": "Service work changed my recovery. There's always somewhere to plug in.",
            "attribution": "Trusted servant, GSR",
        },
    ],
    "faq": [
        {
            "question": "Do I have to share?",
            "answer": "Never. Many newcomers attend their first several meetings without saying a word. The only requirement is a desire to stop using.",
            "icon": "message-circle-question",
            "icon_size": "",
        },
        {
            "question": "Is there a cost?",
            "answer": "No dues, no fees. The fellowship is entirely self-supported through voluntary contributions from members — typically a dollar or two passed in a basket.",
            "icon": "wallet",
            "icon_size": "",
        },
        {
            "question": "Will anyone know I was there?",
            "answer": "Anonymity is the spiritual foundation of the program. What's said in the room stays in the room.",
            "icon": "shield",
            "icon_size": "",
        },
        {
            "question": "What if I can't get to an in-person meeting?",
            "answer": "We host online and hybrid meetings on Zoom every day. Check the meetings list for current times and links.",
            "icon": "video",
            "icon_size": "",
        },
    ],
    "inclusion": {
        "heading": "All Are Welcome",
        "body": "The only requirement for membership is a desire to stop using. Whoever you are — wherever you come from — there's a seat for you in this fellowship. <strong>You belong here.</strong>",
        "tags": [
            "LGBTQIA+",
            "All races",
            "All faiths",
            "All ages",
            "All abilities",
            "All genders",
            "All backgrounds",
        ],
        "icon": "heart-handshake",
        "icon_color": "",
        "icon_size": "",
        "link_label": "",
        "link_url": "",
        "alignment": "center",
    },
    "quick_links": [
        {
            "icon": "◈",
            "title": "Meetings",
            "body": "Find an in-person, online, or hybrid meeting that fits your schedule.",
            "href": "#meetings",
        },
        {
            "icon": "◉",
            "title": "About Us",
            "body": "Learn who we are, what we stand for, and how we serve the fellowship.",
            "href": "#about",
        },
        {
            "icon": "◎",
            "title": "Get Help",
            "body": "Connect with someone today. We're here to answer the call, 24/7.",
            "href": "#contact",
        },
        {
            "icon": "◊",
            "title": "Trusted Servants",
            "body": "Admin sign-in for meeting hosts, intergroup members, and volunteers.",
            "href": "/login",
        },
    ],
}


def site_blocks(site):
    """Return a dict of {block_type: content} for a SiteSetting row.
    Uses DEFAULTS for any block the admin hasn't customized. Also
    surfaces `_meetings` and `_events` settings dicts stored alongside
    the content keys in the same JSON column. Whether a block renders
    on the public page is now driven entirely by the active layout's
    block sequence — there's no separate visibility map. Removing a
    block from the layout is the way to hide it; adding it back brings
    it back with its previously-saved content intact."""
    raw = (site.frontend_blocks_json if site else None) or ""
    try:
        stored = json.loads(raw) if raw else {}
    except (ValueError, TypeError):
        stored = {}
    out = {}
    for k, default in DEFAULTS.items():
        v = stored.get(k)
        if k == "features":
            out[k] = _normalize_features(v, default)
        elif k == "faq":
            out[k] = _normalize_faq(v, default)
        else:
            out[k] = v if v else default
    out["_meetings"] = {**MEETINGS_DEFAULTS, **(stored.get("_meetings") or {})}
    out["_events"] = {**EVENTS_DEFAULTS, **(stored.get("_events") or {})}
    return out


_FEATURE_ITEM_FIELDS = (
    "icon",
    "icon_color",
    "icon_size",
    "title",
    "body",
    "href",
    "open_in_new_tab",
    "button_label",
    "button_style",
)
_FEATURE_BUTTON_STYLES = ("primary", "ghost")


def _normalize_features(v, default):
    """Coerce stored features content into the canonical dict shape.
    The legacy shape was a bare list of card dicts; the new shape is
    ``{heading, subheading, cta_*, items: [...]}``. We accept either
    so old saved data keeps rendering after the upgrade."""
    if not v:
        return default
    if isinstance(v, list):
        return {
            "heading": default["heading"],
            "subheading": default["subheading"],
            "cta_label": "",
            "cta_url": "",
            "cta_style": "primary",
            "cta_new_tab": False,
            "items": [_coerce_feature_item(it) for it in v if isinstance(it, dict)],
        }
    if isinstance(v, dict):
        items = v.get("items")
        if not isinstance(items, list):
            items = default["items"]
        cta_style = (v.get("cta_style") or "").strip().lower()
        if cta_style not in _FEATURE_BUTTON_STYLES:
            cta_style = "primary"
        return {
            "heading": v.get("heading", default["heading"]),
            "subheading": v.get("subheading", default["subheading"]),
            "cta_label": v.get("cta_label", "") or "",
            "cta_url": v.get("cta_url", "") or "",
            "cta_style": cta_style,
            "cta_new_tab": bool(v.get("cta_new_tab")),
            "items": [_coerce_feature_item(it) for it in items if isinstance(it, dict)],
        }
    return default


def _coerce_feature_item(it):
    """Ensure every feature item has all expected keys (defaults to empty)."""
    out = {f: "" for f in _FEATURE_ITEM_FIELDS}
    out["open_in_new_tab"] = False
    for f in _FEATURE_ITEM_FIELDS:
        if f in it:
            out[f] = it[f]
    out["open_in_new_tab"] = bool(out.get("open_in_new_tab"))
    bs = (out.get("button_style") or "").strip().lower()
    out["button_style"] = bs if bs in _FEATURE_BUTTON_STYLES else "primary"
    return out


_FAQ_ITEM_FIELDS = ("question", "answer", "icon", "icon_size")


def _normalize_faq(v, default):
    """Coerce stored FAQ content into the canonical list shape.
    Each item is {question, answer, icon, icon_size}. The legacy shape
    {question, answer} is auto-upgraded with empty icon/size on read."""
    if not v:
        return default
    if isinstance(v, list):
        return [_coerce_faq_item(it) for it in v if isinstance(it, dict)]
    return default


def _coerce_faq_item(it):
    out = {f: "" for f in _FAQ_ITEM_FIELDS}
    for f in _FAQ_ITEM_FIELDS:
        if f in it:
            out[f] = it[f]
    return out


# ── Pipe-delimited text-area parsers / formatters ──────────────────────
# The admin form serializes each block's content as a small block of text
# with one item per line and ``|`` separating fields. These helpers do the
# round-trip so the editor is friendly for non-technical users.


def _parse_lines_pipe(text, fields):
    """Parse "a | b | c" lines into a list of dicts keyed by `fields`.
    Empty/short lines are skipped. Trims whitespace on every cell."""
    items = []
    for raw in (text or "").splitlines():
        cells = [p.strip() for p in raw.split("|")]
        # Skip lines that don't have at least the first field populated.
        if not cells or not cells[0]:
            continue
        item = {}
        for i, f in enumerate(fields):
            item[f] = cells[i] if i < len(cells) else ""
        items.append(item)
    return items


def _format_lines_pipe(items, fields):
    return "\n".join(" | ".join((it.get(f) or "") for f in fields) for it in (items or []))


# Per-block (de)serializers. Keys here drive what the admin form posts.
FEATURES_MAX_CARDS = 6


def parse_features(form):
    """Read the features editor's structured fields out of the request form.
    Returns the canonical dict ``{heading, subheading, items: [...]}``.
    Cards are read in submission order via the ``feature_card_present``
    marker; empty cards (no title and no body) are dropped, and the list
    is capped at ``FEATURES_MAX_CARDS``."""
    heading = (form.get("features_heading") or "").strip()
    subheading = (form.get("features_subheading") or "").strip()
    items = []
    for raw_idx in form.getlist("feature_card_present"):
        try:
            i = int(raw_idx)
        except (TypeError, ValueError):
            continue
        title = (form.get(f"feature_card_{i}_title") or "").strip()
        body = (form.get(f"feature_card_{i}_body") or "").strip()
        icon = (form.get(f"feature_card_{i}_icon") or "").strip()
        if not (title or body or icon):
            continue
        items.append(
            {
                "icon": icon,
                "icon_color": (form.get(f"feature_card_{i}_icon_color") or "").strip(),
                "icon_size": (form.get(f"feature_card_{i}_icon_size") or "").strip(),
                "title": title,
                "body": body,
                "href": (form.get(f"feature_card_{i}_href") or "").strip(),
                "open_in_new_tab": form.get(f"feature_card_{i}_new_tab") == "1",
            }
        )
        if len(items) >= FEATURES_MAX_CARDS:
            break
    return {"heading": heading, "subheading": subheading, "items": items}


def parse_stats(text):
    return _parse_lines_pipe(text, ["num", "label"])


def format_stats(items):
    return _format_lines_pipe(items, ["num", "label"])


def parse_testimonials(text):
    return _parse_lines_pipe(text, ["quote", "attribution"])


def format_testimonials(items):
    return _format_lines_pipe(items, ["quote", "attribution"])


FAQ_MAX_ITEMS = 20


def parse_faq(form):
    """Read the FAQ editor's structured fields out of the request form.
    Returns the canonical list of {question, answer, icon, icon_size}.
    Items are read in submission order via the ``faq_item_present`` marker;
    empty items (no question and no answer) are dropped, and the list is
    capped at ``FAQ_MAX_ITEMS``."""
    items = []
    for raw_idx in form.getlist("faq_item_present"):
        try:
            i = int(raw_idx)
        except (TypeError, ValueError):
            continue
        question = (form.get(f"faq_item_{i}_question") or "").strip()
        answer = (form.get(f"faq_item_{i}_answer") or "").strip()
        icon = (form.get(f"faq_item_{i}_icon") or "").strip()
        if not (question or answer):
            continue
        raw_size = (form.get(f"faq_item_{i}_icon_size") or "").strip()
        try:
            size_int = int(raw_size) if raw_size else 0
        except (TypeError, ValueError):
            size_int = 0
        size = str(size_int) if 12 <= size_int <= 200 else ""
        items.append(
            {
                "question": question,
                "answer": answer,
                "icon": icon,
                "icon_size": size,
            }
        )
        if len(items) >= FAQ_MAX_ITEMS:
            break
    return items


def format_faq(items):
    return _format_lines_pipe(items, ["question", "answer"])


def parse_quick_links(text):
    return _parse_lines_pipe(text, ["icon", "title", "body", "href"])


def format_quick_links(items):
    return _format_lines_pipe(items, ["icon", "title", "body", "href"])


def parse_inclusion(form):
    """Read the inclusion-statement editor's structured fields out of the
    request form. Returns a flat dict with heading, body (HTML allowed via
    the safe_html filter on render), an optional list of welcome chips
    (one per textarea line), an icon ref + size from the icon picker, and
    an optional CTA link (label + URL). Alignment is left|center|right."""
    raw_tags = (form.get("inclusion_tags") or "").splitlines()
    tags = [t.strip() for t in raw_tags if t.strip()]
    align = (form.get("inclusion_alignment") or "center").strip().lower()
    if align not in {"left", "center", "right"}:
        align = "center"
    # Accept #abcdef or #abc; reject anything else so we can't smuggle CSS
    # through the inline style attribute. Empty = let the theme accent apply.
    raw_color = (form.get("inclusion_icon_color") or "").strip()
    color = raw_color if _re.match(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$", raw_color) else ""
    raw_size = (form.get("inclusion_icon_size") or "").strip()
    try:
        size_int = int(raw_size) if raw_size else 0
    except (TypeError, ValueError):
        size_int = 0
    size = str(size_int) if 12 <= size_int <= 200 else ""
    return {
        "heading": (form.get("inclusion_heading") or "").strip(),
        "body": (form.get("inclusion_body") or "").strip(),
        "tags": tags,
        "icon": (form.get("inclusion_icon") or "").strip(),
        "icon_color": color,
        "icon_size": size,
        "link_label": (form.get("inclusion_link_label") or "").strip(),
        "link_url": (form.get("inclusion_link_url") or "").strip(),
        "alignment": align,
    }


def parse_cta(form):
    """CTA is a flat object — read the six discrete fields directly from
    the request form rather than a single textarea."""
    return {
        "heading": (form.get("block_cta_heading") or "").strip(),
        "body": (form.get("block_cta_body") or "").strip(),
        "primary_label": (form.get("block_cta_primary_label") or "").strip(),
        "primary_url": (form.get("block_cta_primary_url") or "").strip(),
        "secondary_label": (form.get("block_cta_secondary_label") or "").strip(),
        "secondary_url": (form.get("block_cta_secondary_url") or "").strip(),
    }
