# SPDX-License-Identifier: AGPL-3.0-or-later
"""Page blocks: the block catalog, layout shapes, preset entries and
blank blocks for the page editor."""

from ..models import CustomLayout

# Block catalog for the page-layout drag-and-drop builder. Lists every
# content block type the admin can drop into a custom page layout. Maps
# 1:1 to the JS BlockEditor's BLOCK_TYPES, plus icon strings drawn from
# the same Lucide set the rest of the admin uses.
_PAGE_BLOCK_CATALOG = [
    {
        "key": "split",
        "name": "Two-panel row",
        "icon": "columns",
        "desc": "Side-by-side layout with two drop zones — the page applies it as a real two-column container.",
    },
    {
        "key": "split3",
        "name": "Three-panel row",
        "icon": "layout-grid",
        "desc": "Three-column layout with three drop zones — equal-width grid container with three inner containers ready for content.",
    },
    {
        "key": "container",
        "name": "Container",
        "icon": "layout-grid",
        "desc": "Nested layout primitive — flex/grid, padding, gap, background, border, hover. Drop other blocks inside.",
    },
    {
        "key": "toc_sidebar",
        "name": "Wiki sidebar",
        "icon": "panel-left",
        "desc": "Sticky 'On this page' table of contents built from the page's heading blocks. Place inside a column to get a wiki-style sidebar.",
    },
    {"key": "heading", "name": "Heading", "icon": "heading", "desc": "Section heading (H2-H5)."},
    {"key": "paragraph", "name": "Text", "icon": "type", "desc": "Markdown paragraph or rich-text block."},
    {"key": "image", "name": "Image", "icon": "image", "desc": "Image with alt text + optional caption."},
    {
        "key": "icon",
        "name": "Icon",
        "icon": "star",
        "desc": "Single Lucide / custom icon with size, colour, dark-mode colour, alignment, and optional click-through link.",
    },
    {
        "key": "button",
        "name": "Button",
        "icon": "mouse-pointer-click",
        "desc": "Primary, secondary, or fully-custom CTA button.",
    },
    {
        "key": "list",
        "name": "List",
        "icon": "list",
        "desc": "Bulleted / numbered list — renders as numbered step cards in showcase layouts.",
    },
    {
        "key": "callout",
        "name": "Callout",
        "icon": "alert-triangle",
        "desc": "Info / warn / danger / success callout box.",
    },
    {"key": "video", "name": "Video", "icon": "video", "desc": "HTML5 video with optional poster."},
    {
        "key": "lottie",
        "name": "Lottie animation",
        "icon": "sparkles",
        "desc": "Embed a Bodymovin / Lottie JSON animation. Loops, autoplays, and scales to its column.",
    },
    {
        "key": "intergroup_member",
        "name": "Intergroup Member",
        "icon": "users",
        "desc": "Render a single officer's contact info (position, name, phone, email). Pulls live from Settings → Global → Intergroup Officers.",
    },
    {
        "key": "intergroup_member_roster",
        "name": "Officer Roster",
        "icon": "users",
        "desc": "Loop every Intergroup Officer into a 2- or 3-column card grid. Toggle which fields to show; editing a row in Settings → Global propagates everywhere.",
    },
    {
        "key": "library",
        "name": "Library",
        "icon": "book-open",
        "desc": "Render any Library's items in your chosen style (bulleted list, plain list, or card grid). Pick the whole library or hand-select specific items.",
    },
    {
        "key": "code",
        "name": "Code",
        "icon": "code",
        "desc": "Monospace code block with optional language hint.",
    },
    {"key": "separator", "name": "Divider", "icon": "minus", "desc": "Horizontal hairline separator."},
    {
        "key": "hero",
        "name": "Hero",
        "icon": "image",
        "desc": "Embed the site-wide hero (heading, subheading, CTA buttons, background style). Pulls live from Settings → Frontend → Hero so every page using the block stays in sync.",
    },
    {
        "key": "meetings",
        "name": "Meetings list",
        "icon": "calendar-clock",
        "desc": "Live list of meetings filtered by your choice of window (today, next 24h, this week, all). Same configurable card grid the homepage uses.",
    },
    {
        "key": "events",
        "name": "Upcoming events",
        "icon": "calendar",
        "desc": "Upcoming-events list pulled from the Posts module. Same configurable list block the homepage uses.",
    },
    {
        "key": "features",
        "name": "Features",
        "icon": "layout-grid",
        "desc": "Up to six clickable cards with icon, title, and Markdown body. Same configurable cards grid the homepage 'Features' section uses.",
    },
    {
        "key": "faq",
        "name": "FAQ",
        "icon": "help-circle",
        "desc": "Up to twenty accordion items with optional per-question icon. Markdown answers, drag-to-reorder. Same accordion the homepage FAQ section uses.",
    },
]


def _page_layouts_for_picker():
    """Return all page layout rows ordered presets-first-then-custom,
    matching the homepage / footer pickers' sort order. The Marathon
    website has its own templates (app/marathons/page_templates.py)."""
    from ..marathons.page_templates import TEMPLATES
    from ..models import SiteSetting

    site = SiteSetting.query.first()
    if site is not None and site.is_marathon:
        return TEMPLATES
    return (
        CustomLayout.query.filter_by(kind="page")
        .order_by(CustomLayout.is_prebuilt.desc(), CustomLayout.created_at)
        .all()
    )


def _page_active_layout(page, layouts):
    """Resolve the page's active layout row. Returns the matching
    CustomLayout, or None when the page is on 'custom' or the saved
    layout was deleted."""
    if not page or not page.layout_key or page.layout_key == "custom":
        return None
    return next((l for l in layouts if l.key == page.layout_key), None)


def _layout_block_shape(b):
    """Return a structural signature for a single block, ignoring
    user-content fields (text, md, src, items, alt, label, url, etc.)
    Used to detect whether a page has been structurally edited away
    from its prebuilt layout's stamped shape — content edits don't
    count as customization, only structural ones (added / removed /
    rearranged blocks, changed container display / grid columns)."""
    if not isinstance(b, dict):
        return None
    t = b.get("type")
    if not t:
        return None
    sig = {"type": t}
    if t == "container":
        d = b.get("data") or {}
        sig["display"] = d.get("display", "flex")
        sig["grid_columns"] = d.get("grid_columns", "")
        sig["blocks"] = [_layout_block_shape(c) for c in (d.get("blocks") or [])]
        sig["blocks"] = [s for s in sig["blocks"] if s is not None]
    return sig


def _layout_section_shape(sections):
    """Walk a sections list and return a hashable signature for the
    structural (non-titled, non-orphan) sections. Skips orphan bins
    and titled sections — only the layout-stamped UNTITLED sections
    contribute, since those are what the layout owns."""
    out = []
    for s in sections or []:
        if not isinstance(s, dict):
            continue
        if s.get("_orphans"):
            continue
        if (s.get("title") or "").strip():
            continue
        out.append([_layout_block_shape(b) for b in (s.get("blocks") or [])])
    return out


def _page_is_customized(page, active_layout):
    """True when the page's structural shape deviates from what the
    active layout would stamp fresh. Always False for `layout_key=custom`
    (free-form pages don't have a template to deviate from), and for
    pages with no active layout. Orphan-bin content also flags as
    customized — those are blocks the admin lifted out of the layout
    that haven't been re-placed yet."""
    if not active_layout:
        return False
    if not isinstance(active_layout, CustomLayout):
        from ..marathons.page_templates import is_changed

        return is_changed(page)
    if not page or not page.layout_key or page.layout_key == "custom":
        return False
    import json as _json

    from ..builder.legacy import sections_of

    page_sections = sections_of(page.blocks_json or "[]")
    try:
        preset_entries = _json.loads(active_layout.blocks_json or "[]") or []
    except (ValueError, TypeError):
        return False
    # Anything in the orphan bin = structural drift = customized.
    for s in page_sections:
        if isinstance(s, dict) and s.get("_orphans") and (s.get("blocks") or []):
            return True
    # Compare structural shape: stamp the layout fresh and diff
    # signatures. Identical shape (same number of untitled sections,
    # each with the same block types nested the same way) = not
    # customized.
    expected_sections = []
    for entry in preset_entries:
        b = _instantiate_preset_entry(entry)
        if b:
            expected_sections.append({"title": "", "blocks": [b]})
    return _layout_section_shape(page_sections) != _layout_section_shape(expected_sections)


def _block_has_content(b):
    """Return True if a block is worth preserving on a layout switch.
    Empty placeholders (a container with no children, a heading with
    no text, a paragraph with no markdown) get dropped silently so the
    orphan bin doesn't collect noise. Anything else — including
    half-edited blocks — gets preserved so the admin can drag them
    back into the new layout."""
    if not isinstance(b, dict):
        return False
    t = b.get("type")
    d = b.get("data") or {}
    if t == "container":
        kids = d.get("blocks") or []
        # A container is meaningful if it carries children OR explicit
        # styling overrides (admin tweaked padding/bg/etc.).
        if any(_block_has_content(c) for c in kids):
            return True
        return False
    if t == "paragraph":
        return bool((d.get("md") or "").strip())
    if t == "heading":
        return bool((d.get("text") or "").strip())
    if t == "image":
        return bool((d.get("src") or "").strip())
    if t == "video":
        return bool((d.get("src") or "").strip())
    if t == "code":
        return bool((d.get("code") or "").strip())
    if t == "callout":
        return bool((d.get("md") or "").strip() or (d.get("title") or "").strip())
    if t == "list":
        items = [i for i in (d.get("items") or []) if (i or "").strip()]
        return bool(items)
    if t == "button":
        return bool((d.get("url") or "").strip() or (d.get("label") or "").strip() != "Click here")
    if t == "toc_sidebar":
        # Sidebar is structural — useful enough to preserve.
        return True
    if t == "separator":
        # Dividers are throwaway; not worth orphan-binning.
        return False
    return True


def _instantiate_preset_entry(entry):
    """Convert a single layout-template entry into a real page block.

    Layout-template entries can carry a `data` field — its keys are
    merged on top of the type's blank defaults so prebuilt layouts can
    ship real styling (background colour, shadow preset, padding,
    border radius, etc.) that the page picks up on stamp. The user
    then edits these via the block's settings panel exactly like any
    other field, so the layout's visual choices become a starting
    point rather than a hard-coded constant.

    Splits expand into a 2-column container holding two inner
    containers (one per panel). Containers honour their nested
    `blocks` array (so a layout authored with a Container holding
    e.g. a Heading + Paragraph stamps that exact tree onto the page).
    Every other type maps to `_blank_page_block(t)` with the entry's
    `data` overrides merged in."""
    if not isinstance(entry, dict):
        return None
    t = entry.get("type")
    if not t:
        return None
    overrides = entry.get("data") if isinstance(entry.get("data"), dict) else {}
    # Pull blocks-list-shape overrides out of `overrides` so they
    # don't fight the recursion logic below for container-style entries.
    overrides = {k: v for k, v in overrides.items() if k != "blocks"}
    if t == "split":

        def _panel(items, panel_overrides=None):
            inner = _blank_page_block("container")
            inner["data"]["padding"] = "0"
            inner["data"]["gap"] = "1.25rem"
            inner["data"]["max_width"] = 0
            inner["data"]["width_mode"] = "full"
            if isinstance(panel_overrides, dict):
                inner["data"].update({k: v for k, v in panel_overrides.items() if k != "blocks"})
            inner["data"]["blocks"] = [
                ib for ib in (_instantiate_preset_entry(c) for c in (items or [])) if ib
            ]
            return inner

        outer = _blank_page_block("container")
        outer["data"]["display"] = "grid"
        outer["data"]["grid_columns"] = "1fr 1fr"
        outer["data"]["gap"] = "2.5rem"
        outer["data"]["padding"] = "0"
        outer["data"]["align"] = "center"
        # Outer container's data overrides come from the split's
        # `data`. Per-panel overrides come from `data_left` / `data_right`
        # on the entry — that way a layout can style each panel
        # independently (e.g. tinted left, white right) without
        # having to expand the split into raw containers manually.
        outer["data"].update(overrides)
        outer["data"]["blocks"] = [
            _panel(entry.get("left"), entry.get("data_left")),
            _panel(entry.get("right"), entry.get("data_right")),
        ]
        return outer
    if t == "container":
        block = _blank_page_block("container")
        block["data"].update(overrides)
        children = entry.get("blocks") if isinstance(entry, dict) else None
        block["data"]["blocks"] = [
            ib for ib in (_instantiate_preset_entry(c) for c in (children or [])) if ib
        ]
        return block
    # Leaf type — merge overrides on top of the blank defaults so
    # things like a heading's font / size / colour land pre-styled.
    block = _blank_page_block(t)
    if isinstance(block.get("data"), dict):
        block["data"].update(overrides)
    return block


def _uuid_short():
    from uuid import uuid4

    return uuid4().hex[:8]


def _blank_page_block(t):
    """Server-side mirror of BlockEditor.js `blankBlock(type)`. Used
    when applying a layout preset — populates a fresh content block of
    the requested type with the SAME minimal defaults the JS editor
    would set on a `+ <type>` click.

    Defaults are deliberately UNSTYLED. Containers ship transparent
    (no bg / border / shadow / radius), with no padding, gap, or
    max-width constraint — width_mode='full' so they fill their
    parent without imposing any chrome. Images ship with no alignment
    override and full natural width capped at the parent (max_width_pct=100).
    Layout primitives (display/direction/justify/align) keep their
    CSS-default values so a freshly-dropped container behaves like a
    plain `<div>` until the admin styles it.

    Unknown types fall through to an empty paragraph so a corrupted
    preset doesn't 500 the route."""
    # Typography colour fields carry a `_dark` (dark-mode hex) and
    # `_dark_mode` ('same' | 'auto' | 'manual') alongside the light
    # value, so a single picker UI can drive both modes. The renderer
    # emits `_dark` as a CSS custom property when non-empty; a global
    # rule under `html[data-theme="dark"]` swaps it in. Default mode
    # is 'same' (no dark override) so existing pages render unchanged.
    TYPO_DARK = {"color_dark": "", "color_dark_mode": "same"}
    DEFAULTS = {
        "paragraph": {"md": "", **TYPO_DARK},
        "heading": {"level": 3, "text": "", **TYPO_DARK},
        "image": {
            "src": "",
            "alt": "",
            "caption": "",
            "max_width_pct": 100,
            "align": "",
            "caption_color": "",
            "caption_size": "",
        },
        # Icon block — `name` is an icon ref accepted by the `icon()`
        # Jinja helper (Lucide name like "heart" or `custom:<id>` for
        # admin-uploaded icons). Size is rendered as `font-size` on the
        # wrapper since `.icon` is sized via `1em`. Colour rides the
        # standard `*_dark` / `*_dark_mode` triplet so the same picker
        # as headings/paragraphs drives both modes. Align controls the
        # block's flex alignment within its parent. URL turns the icon
        # into a click-through link.
        "icon": {
            "name": "",
            "size": 32,
            "color": "",
            "color_dark": "",
            "color_dark_mode": "same",
            "align": "center",
            "url": "",
            "new_tab": False,
        },
        "video": {"src": "", "poster": ""},
        "code": {"lang": "", "code": ""},
        "callout": {"variant": "info", "title": "", "md": ""},
        # List block — `display_style` switches presentation (plain
        # ul/ol, numbered cards, checklist, arrows, inline pills).
        # When the admin picks 'cards', the `card_*` fields below
        # carry visual overrides that the renderer applies as inline
        # styles + CSS custom properties on `.fe-pp-steps` / `.fe-pp-
        # step` / `.fe-pp-step-num`. Empty strings = inherit the
        # default look (matches `.fe-meeting-card` chrome).
        "list": {
            "ordered": False,
            "items": [""],
            "bullet_style": "",
            "display_style": "",  # '' | 'cards' | 'checklist' | 'arrows' | 'pills'
            # Card-only overrides (only applied when display_style='cards')
            "card_bg": "",
            "card_bg_dark": "",
            "card_bg_dark_mode": "same",
            "card_border_color": "",
            "card_border_color_dark": "",
            "card_border_color_dark_mode": "same",
            "card_border_radius": "",  # CSS px / '' = default 16px
            "card_padding": "",  # CSS shorthand / '' = default 18px 22px
            "card_gap": "",  # CSS gap value / '' = default 14px
            "card_shadow": "",  # '' | 'none' | 'sm' | 'md' | 'lg' | 'xl'
            "card_hover_lift": True,  # bool toggle for translateY(-2px) + shadow on hover
            "card_num_bg": "",
            "card_num_bg_dark": "",
            "card_num_bg_dark_mode": "same",
            "card_num_color": "",
            "card_num_color_dark": "",
            "card_num_color_dark_mode": "same",
            **TYPO_DARK,
        },
        "separator": {},
        "button": {
            "label": "Click here",
            "url": "",
            "align": "left",
            "style": "primary",
            "new_tab": False,
            "bg": "",
            "hover_bg": "",
            "text_color": "",
            "hover_text": "",
            "border": "",
            "hover_border": "",
            "shadow": "",
        },
        "container": {
            # Admin-only label surfaced in the page-edit structure tree
            # (next to "Container" / "N-column row") so admins can tell
            # at a glance what a given container is for. Public render
            # ignores it.
            "label": "",
            "display": "flex",
            "direction": "column",
            "justify": "flex-start",
            "align": "stretch",
            "wrap": False,
            "grid_columns": "repeat(2, 1fr)",
            "gap": "0",
            "padding": "0",
            "width_mode": "full",
            "max_width": 0,
            "bg_color": "",
            "bg_color_dark": "",
            "bg_color_dark_mode": "same",
            "border_width": 0,
            "border_style": "solid",
            "border_color": "",
            "border_color_dark": "",
            "border_color_dark_mode": "same",
            "border_radius": 0,
            "shadow": "none",
            "hover_bg_color": "",
            "hover_border_color": "",
            "hover_shadow": "",
            "hover_lift": False,
            "blocks": [],
        },
        "toc_sidebar": {
            "title": "On this page",
            "max_level": 3,  # include h2..h<max_level>
            "sticky": True,
            "sticky_offset": 96,  # px from top when sticky
        },
        # Intergroup member block — references one officer row in the
        # IntergroupOfficer table by id. Public renderer looks up the
        # row at request time so changes to officer info propagate
        # without re-saving every page that uses the block. Each
        # `show_*` toggle gates one field; if all four are off, the
        # block renders nothing visible (defensive — lets admins
        # temporarily hide a block without removing it).
        "intergroup_member": {
            "officer_id": 0,
            "show_role": True,
            "show_name": True,
            "show_phone": True,
            "show_email": True,
        },
        # Intergroup officer roster — loops every IntergroupOfficer
        # row into a configurable card grid. `columns` is 2 or 3.
        # `gap` accepts any CSS length. Field toggles match the single-
        # member block so the same fields-shown decision rides through
        # to every card in the grid.
        "intergroup_member_roster": {
            "columns": 3,
            "gap": "1rem",
            "show_role": True,
            "show_name": True,
            "show_phone": True,
            "show_email": True,
        },
        # Library block — renders a Library's items in a chosen style.
        # `mode='all'` shows every item in the library; `mode='granular'`
        # shows only those whose ids are in `item_ids` (admin hand-picks
        # a subset). Style picks the visual treatment: 'bulleted' (UL
        # with markers), 'list' (plain stacked list), 'cards' (grid
        # with optional thumbnails). The block re-fetches items at
        # request time so admin edits to the library propagate without
        # re-saving every page that references it.
        "library": {
            "library_id": 0,
            "mode": "all",  # 'all' | 'granular'
            "item_ids": [],
            "style": "cards",  # 'bulleted' | 'list' | 'cards'
            "columns": 2,  # cards-only: 1 / 2 / 3
            "gap": "1rem",
            "show_description": True,
            "show_thumbnails": True,
            "show_categories": True,
            "title": "",
        },
        # Lottie animation block — `src` points at a Bodymovin/Lottie
        # JSON file (uploaded via the file picker -> /pub/<filename>, or
        # an external URL). The public renderer emits a wrapper div with
        # `data-lottie-*` attributes and pages that contain at least one
        # lottie block load `vendor/lottie/lottie.min.js` plus a small
        # init script that calls `lottie.loadAnimation` against each
        # wrapper. Speed is clamped to [0.25, 3.0]; size mirrors the
        # image block (max_width_pct + align). Background is optional —
        # most Lottie animations are transparent.
        "lottie": {
            "src": "",
            "loop": True,
            "autoplay": True,
            "speed": 1,
            "max_width_pct": 100,
            "align": "center",
            "bg_color": "",
            "renderer": "svg",  # svg | canvas — lottie-web's two main render modes
            # Playback mode. 'auto' respects autoplay/loop directly.
            # 'hover' parks the animation at frame 0, plays forward on
            # mouseenter, and reverses back to frame 0 on mouseleave —
            # the public-side init script wires up the listeners and the
            # frame watcher that pauses on reaching frame 0.
            "playback": "auto",
        },
    }
    data = DEFAULTS.get(t, {"md": ""})
    real_t = t if t in DEFAULTS else "paragraph"
    return {"id": _uuid_short(), "type": real_t, "data": data}


def _slugify_page(value):
    import re as _re

    value = (value or "").strip().lower()
    value = _re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    return value or "page"
