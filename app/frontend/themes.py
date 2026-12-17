# SPDX-License-Identifier: AGPL-3.0-or-later
"""The site-chrome catalogs: themes, header, footer and mega-menu layouts,
homepage layouts, and the per-theme state saved when switching themes.
"""

# ---------------------------------------------------------------------------
# Template library — ships layout presets for the major public-site regions.
# Each entry defines a template key, a display name, a description, and the
# Jinja partial path to include in frontend/base.html. Adding a new header
# layout is just a matter of dropping a template file into templates/frontend/
# headers/ and appending to HEADER_TEMPLATES.
#
# Settings (width mode, logo, nav, alert bars) are shared across every
# template so picking a new layout never wipes your content.
# ---------------------------------------------------------------------------
HEADER_TEMPLATES = [
    {
        "key": "classic",
        "name": "Classic",
        "description": "Sticky glassy header with a logo on the left and pill-shaped nav links on the right, a hairline that firms up on scroll, and an ink call-to-action that turns blue on hover.",
        "partial": "frontend/headers/classic.html",
    },
    {
        "key": "recovery-blue",
        "name": "Recovery Blue",
        "description": "Fellowship-style two-row layout: a blue utility strip on top (helpline + hyperlist link), wide logotype on the left of the main row, and a row of primary nav links on the right. White-on-white with a soft hairline divider.",
        "partial": "frontend/headers/recovery-blue.html",
    },
    {
        "key": "modern-dark",
        "name": "Modern Dark",
        "description": "Translucent glass bar that blurs the page behind it, with a thin teal-to-violet line along its lower edge, quiet sentence-case nav links, full-width mega menus, and a lit mint call-to-action pill. Styled by the active theme.",
        "partial": "frontend/headers/themed.html",
    },
    {
        "key": "cyberpunk",
        "name": "Cyberpunk",
        "description": "HUD header: a translucent bar (near-black in dark mode, pale paper in light) with a hairline rule, wide-tracked uppercase Chakra Petch nav with a cyan underline on hover, and a chamfered call-to-action. Styled by the active theme.",
        "partial": "frontend/headers/themed.html",
    },
    {
        "key": "sanctuary",
        "name": "Sanctuary",
        "description": "Translucent cream header over a sand utility strip, with a hairline border, a sage underline that grows under the hovered nav link, and a rounded sage call-to-action. Styled by the active theme.",
        "partial": "frontend/headers/themed.html",
    },
    {
        "key": "terminal",
        "name": "Terminal",
        "description": "A terminal menu bar: JetBrains Mono, lowercase nav items that invert on hover, a double rule underneath, and a bracketed [ key ] call-to-action. The utility bar is a status line that turns amber while a meeting is live. Styled by the active theme.",
        "partial": "frontend/headers/themed.html",
    },
    {
        "key": "neobrutal",
        "name": "Neobrutal",
        "description": "A white bar with a thick ink rule under an ink utility strip. Uppercase nav labels fill with their page's color on hover (meetings yellow, events cyan, announcements lime, literature lavender, stories pink), and the pink call-to-action has a hard shadow and presses on click. Styled by the active theme.",
        "partial": "frontend/headers/themed.html",
    },
]

# The blocks each prebuilt footer renders, in reading order, taken from
# its Jinja file. The Footer admin marks content these layouts don't
# show, and the layout picker's chips draw from it.
FOOTER_PREBUILT_BLOCKS = {
    "classic": ["brand", "link_columns", "copyright", "secondary_nav", "social_row"],
    "minimal": ["copyright", "secondary_nav"],
    "stacked": ["brand", "link_columns", "social_row", "secondary_nav", "copyright"],
    "mega": ["brand", "social_row", "link_columns", "copyright", "secondary_nav"],
}
_FOOTER_PREBUILT_PREVIEWS = {k: [{"type": t} for t in v] for k, v in FOOTER_PREBUILT_BLOCKS.items()}


def all_footer_layouts():
    """Return a unified list of footer layouts for the picker: hardcoded
    FOOTER_TEMPLATES prebuilts wrapped to look like CustomLayout rows,
    followed by user-created CustomLayout rows of kind='footer'. Both
    duck-type the same `key`/`name`/`description`/`blocks_json`/`is_prebuilt`
    attributes the layout-picker macro reads."""
    import json as _json
    from types import SimpleNamespace

    from ..models import CustomLayout

    out = []
    for t in FOOTER_TEMPLATES:
        out.append(
            SimpleNamespace(
                key=t["key"],
                name=t["name"],
                description=t["description"],
                blocks_json=_json.dumps(_FOOTER_PREBUILT_PREVIEWS.get(t["key"], [])),
                is_prebuilt=True,
            )
        )
    customs = CustomLayout.query.filter_by(kind="footer").order_by(CustomLayout.created_at).all()
    out.extend(customs)
    return out


FOOTER_TEMPLATES = [
    {
        "key": "classic",
        "name": "Classic",
        "description": "Three-column: brand on the left, link columns in the middle, copyright on the right. Bottom row carries a thin secondary nav (privacy / terms) + the social icon row when set.",
        "partial": "frontend/footers/classic.html",
    },
    {
        "key": "minimal",
        "name": "Minimal",
        "description": "Single-line footer — copyright on the left, a row of inline secondary nav links on the right. No brand, no columns. Quietest possible footing.",
        "partial": "frontend/footers/minimal.html",
    },
    {
        "key": "stacked",
        "name": "Stacked",
        "description": "Centered stack: brand + tagline at the top, link columns below in a centred grid, social icon row, copyright at the bottom. Spacious and brand-forward.",
        "partial": "frontend/footers/stacked.html",
    },
    {
        "key": "mega",
        "name": "Mega",
        "description": "Four-column wall: brand + tagline + social row in the first column, three link columns to the right. Bottom row carries copyright + secondary nav. Best for sites with lots of pages to surface.",
        "partial": "frontend/footers/mega.html",
    },
    # Recovery Blue used to live here as a hardcoded Jinja partial. It's
    # now seeded at boot as a CustomLayout(kind='footer', is_prebuilt=False)
    # so admins can rearrange its block sequence in the drag-drop builder.
    # The seeded layout's content is editable through the Meeting Locations
    # + Contact Section editors on the Footer admin page.
]

MEGAMENU_TEMPLATES = [
    {
        "key": "classic",
        "name": "Classic",
        "description": "Compact card-style dropdown: centered white panel with a soft shadow and subtle dividers between columns. Uses an inline arrow glyph after each link, no full-width color wash.",
        "partial": "frontend/megamenus/classic.html",
    },
    {
        "key": "recovery-blue",
        "name": "Recovery Blue",
        "description": "Full-width colored panel: bold bg color with rounded bottom corners, animated chevrons, and a hover-slide effect on each link.",
        "partial": "frontend/megamenus/recovery-blue.html",
    },
    {
        "key": "modern-dark",
        "name": "Modern Dark",
        "description": "Full-width frosted glass panel lit by a faint teal and violet wash, serif column titles over hairline rules, and links that show a chevron on hover. Styled by the active theme.",
        "partial": "frontend/megamenus/themed.html",
    },
    {
        "key": "cyberpunk",
        "name": "Cyberpunk",
        "description": "Full-width near-black panel in both modes with a fine cyan grid, corner brackets, magenta section labels, and a cyan edge bar on hovered links. Styled by the active theme.",
        "partial": "frontend/megamenus/themed.html",
    },
    {
        "key": "sanctuary",
        "name": "Sanctuary",
        "description": "Full-width cream paper panel (warm brown in dark mode) with a soft warm shadow, Lora column titles, italic section labels on hairline rules, and sage hover states. Styled by the active theme.",
        "partial": "frontend/megamenus/themed.html",
    },
    {
        "key": "terminal",
        "name": "Terminal",
        "description": "Full-width dropdown window on the page color (near-black in dark mode, paper in light), columns divided by thin rules, uppercase green headings, and links marked with a › that invert on hover. Styled by the active theme.",
        "partial": "frontend/megamenus/themed.html",
    },
    {
        "key": "neobrutal",
        "name": "Neobrutal",
        "description": "A full-width off-white sheet holding each column as a color block (yellow, cyan, lavender) with an ink outline and hard shadow. Column titles are set in Archivo Black; links turn into white outlined labels on hover. Styled by the active theme.",
        "partial": "frontend/megamenus/themed.html",
    },
]

THEMES = [
    {
        "key": "classic",
        "name": "Classic",
        "description": "The original theme, refined: glassy sticky header, soft gradient hero, Fraunces display headings over Inter text, hairline cards with soft shadows, a blue brand with amber accents, and a deep ink dark mode. Picking this theme cascades to every section's layout.",
    },
    {
        "key": "recovery-blue",
        "name": "Recovery Blue",
        "description": "Fellowship-style — blue utility strip, two-row header with wide logotype, fellowship-style copy, full-width mega menus. Picking this theme cascades to every section's layout.",
    },
    {
        "key": "modern-dark",
        "name": "Modern Dark",
        "description": "Aurora: an indigo-black canvas under slow teal, cyan and violet light, glass cards with hairline borders and a lit top edge, mint action buttons, and Fraunces display headings over Inter. Defaults to dark mode; the light mode is a pale lavender daylight version with the same structure. Cascades to every region.",
        "default_mode": "dark",
    },
    {
        "key": "cyberpunk",
        "name": "Cyberpunk",
        "description": "Neon heads-up display: near-black canvas with a faint perspective grid and scanlines, cyan as the main color, magenta as the accent, yellow for live meetings. Orbitron display headlines over Chakra Petch, chamfered panels with corner brackets. Defaults to dark mode; light mode is pale blueprint paper with ink text. Cascades to every region.",
        "default_mode": "dark",
    },
    {
        "key": "sanctuary",
        "name": "Sanctuary",
        "description": "A printed book: cream paper canvas with a faint grain, olive-ink text, sage green for actions and terracotta clay for accents. Lora headings, italic decks and long reading with drop caps and pull quotes, soft rounded cards with warm shadows, leaf marks under section heads and a domed olive footer. Defaults to light mode; the dark mode is a candlelit warm brown. Cascades to every region.",
        "default_mode": "light",
    },
    {
        "key": "terminal",
        "name": "Terminal",
        "description": "The site as a terminal application: JetBrains Mono throughout, a near-black canvas with phosphor-green and amber for live meetings, panels drawn as framed windows with titles set into the border, prompt-prefixed headings with a blinking cursor, and [ key ] buttons that invert on hover. Defaults to dark mode; light mode is a printout on off-white paper. Cascades to every region.",
        "default_mode": "dark",
    },
    {
        "key": "neobrutal",
        "name": "Neobrutal",
        "description": "Neobrutalism: flat saturated color blocks on a warm off-white canvas, thick ink outlines, hard offset shadows, Archivo Black headings over Space Grotesk text, and buttons that press on click. Each page family keeps one color (meetings yellow, events cyan, announcements lime, literature lavender, stories and blog pink); cards are white panels and reading pages a plain white column. Defaults to light mode; dark mode keeps the bright blocks on a near-black canvas with light outlines. Cascades to every region.",
        "default_mode": "light",
    },
]

# Theme key → the visitor light/dark default that best fits the theme.
# `frontend_theme_save` applies this to `SiteSetting.frontend_default_theme`
# so a dark-by-design theme greets first-time visitors in dark mode (the
# visitor's own saved sun/moon choice still wins via localStorage). Themes
# absent from this map leave the admin's existing default untouched.
THEME_DEFAULT_MODE = {t["key"]: t["default_mode"] for t in THEMES if t.get("default_mode")}

# Which light/dark modes draw the utility bar in its admin-chosen colors.
# The other themes paint it themselves (themes/<key>.css), so Design →
# Header marks the colors as unused there.
# Themes whose footer shows the Design → Footer background and colors.
# The others paint the footer themselves (themes/<key>.css, with
# !important), so the admin marks those settings as unused there.
FOOTER_SURFACE_THEMES = {"classic", "recovery-blue"}

UTILITY_BAR_COLOR_MODES = {
    "classic": ("light", "dark"),
    "recovery-blue": ("light", "dark"),
    "modern-dark": ("light", "dark"),
}


# ---------------------------------------------------------------------------
# Per-theme saved state.
#
# Switching themes snapshots the OUTGOING theme's appearance fields into
# SiteSetting.frontend_theme_states_json (keyed by theme), then restores the
# INCOMING theme's saved snapshot — so returning to a theme brings back how it
# was left. A theme with no snapshot yet starts from its built-in defaults.
# The theme switcher modal also exposes an explicit Reset-to-default and
# Return-to-last-state for the active theme.
#
# THEME_STATE_FIELDS is deliberately just the "appearance" fields (design
# tokens, fonts, default mode, per-template settings, mega-menu colours) so a
# snapshot is small and a switch never disturbs CONTENT (pages, blocks, footer
# content all live in their own columns and are untouched).
# ---------------------------------------------------------------------------
THEME_STATE_FIELDS = [
    "frontend_design_json",
    "frontend_fonts_json",
    "frontend_default_theme",
    "frontend_template_settings_json",
    "frontend_mega_bg_color",
    "frontend_mega_text_color",
    "frontend_mega_radius_bl",
    "frontend_mega_radius_br",
    "frontend_mega_bg_dynamic_key",
    "frontend_mega_bg_dynbg_config_json",
    "frontend_mega_bg_dynbg_dark",
    "frontend_mega_bg_color_dark",
    "frontend_mega_text_color_dark",
    "frontend_mega_bg_dynbg_blend",
]


def load_theme_states(site):
    """Parse the per-theme state map; returns {} on missing/invalid JSON."""
    import json as _json

    try:
        return _json.loads(site.frontend_theme_states_json or "{}") or {}
    except (ValueError, TypeError):
        return {}


def save_theme_states(site, states):
    import json as _json

    site.frontend_theme_states_json = _json.dumps(states)


def snapshot_theme_state(site):
    """Capture the current appearance-field values as a dict."""
    return {f: getattr(site, f, None) for f in THEME_STATE_FIELDS}


def apply_theme_state(site, state):
    """Restore a previously-captured snapshot onto the SiteSetting."""
    if not isinstance(state, dict):
        return
    for f in THEME_STATE_FIELDS:
        if f in state:
            setattr(site, f, state[f])


def reset_theme_state(site, theme_key):
    """Clear a theme's customisations back to its built-in defaults: drop the
    override JSON blobs (so the design.py / fonts.py theme defaults take over),
    set the visitor default mode to the theme's preferred one, and restore the
    mega-menu colour columns to their model defaults."""
    site.frontend_design_json = None
    site.frontend_fonts_json = None
    site.frontend_template_settings_json = None
    site.frontend_default_theme = THEME_DEFAULT_MODE.get(theme_key, "system")
    site.frontend_mega_bg_color = "#0B5CFF"
    site.frontend_mega_text_color = "#ffffff"
    site.frontend_mega_radius_bl = 18
    site.frontend_mega_radius_br = 18
    site.frontend_mega_bg_dynamic_key = None
    site.frontend_mega_bg_dynbg_config_json = None
    site.frontend_mega_bg_dynbg_dark = False
    site.frontend_mega_bg_color_dark = None
    site.frontend_mega_text_color_dark = None
    site.frontend_mega_bg_dynbg_blend = 100


HOMEPAGE_TEMPLATES = [
    {
        "key": "classic",
        "name": "Classic",
        "description": "Animated-blob hero, 4 quick-link cards, upcoming-meetings grid, about pillars, dark contact CTA. Our original homepage.",
        "partial": "frontend/homepages/classic.html",
    },
    {
        "key": "recovery-blue",
        "name": "Recovery Blue",
        "description": "Fellowship hero with a serving-area statement, a Meetings / Literature / Fellowship three-up, Today's Meetings preview, and CTAs.",
        "partial": "frontend/homepages/recovery-blue.html",
    },
]
