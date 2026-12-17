# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Design field schema: one entry per token, which drives the admin
form, the saved-value validator and the CSS variable emitter.
"""

from .scales import LINK_DECORATION_KEYS, ON_OFF_KEYS, TEXT_TRANSFORM_KEYS, WEIGHT_KEYS

# ----- Field schema ---------------------------------------------------
# Drives the admin form, the saved-value validator, and the css_vars
# emitter. Each entry has a `kind`:
#   "color"  — hex string (#rgb / #rrggbb / #rrggbbaa)
#   "scale"  — one of SPACING_KEYS / RADIUS_KEYS / SHADOW_KEYS keyed by `scale`
#   "select" — explicit `choices` list
#   "int"    — integer with optional min/max
#   "text"   — short free string (length-capped)

DESIGN_FIELDS = [
    # ----- Colors -----
    {"key": "color_brand", "kind": "color", "group": "Colors", "label": "Brand"},
    {"key": "color_accent", "kind": "color", "group": "Colors", "label": "Accent"},
    {"key": "color_surface", "kind": "color", "group": "Colors", "label": "Surface (page bg)"},
    {"key": "color_surface_alt", "kind": "color", "group": "Colors", "label": "Surface — alt"},
    {
        "key": "color_surface_dark",
        "kind": "color",
        "group": "Colors",
        "label": "Surface — Darkmode",
        "help": "Default dark-mode background for pages, containers, and any element without an explicit colour. Sections that hardcoded #0b1026 also inherit this token.",
    },
    {"key": "color_border", "kind": "color", "group": "Colors", "label": "Border"},
    {"key": "color_text", "kind": "color", "group": "Colors", "label": "Text"},
    {
        "key": "color_text_dark",
        "kind": "color",
        "group": "Colors",
        "label": "Text — Darkmode",
        "help": "Body/text colour used site-wide in dark mode. Anywhere the Text token is consumed, this value takes over when the site renders in dark mode.",
    },
    {"key": "color_text_soft", "kind": "color", "group": "Colors", "label": "Text — muted"},
    {"key": "color_link", "kind": "color", "group": "Colors", "label": "Link"},
    {"key": "color_link_hover", "kind": "color", "group": "Colors", "label": "Link — hover"},
    {"key": "color_nav_link", "kind": "color", "group": "Colors", "label": "Header nav link"},
    {"key": "color_nav_link_hover", "kind": "color", "group": "Colors", "label": "Header nav link — hover"},
    {"key": "color_megamenu_link", "kind": "color", "group": "Colors", "label": "Mega-menu link"},
    {
        "key": "color_megamenu_link_hover",
        "kind": "color",
        "group": "Colors",
        "label": "Mega-menu link — hover",
    },
    {
        "key": "color_card_primary_bg",
        "kind": "color",
        "group": "Colors",
        "label": "Primary card — background",
        "help": "Default background for meeting cards and every elevated card that shares the meeting-card style.",
    },
    {
        "key": "color_card_primary_bg_dark",
        "kind": "color",
        "group": "Colors",
        "label": "Primary card — background (dark)",
        "help": "Background used when the public site renders in dark mode.",
    },
    {
        "key": "color_card_primary_border",
        "kind": "color",
        "group": "Colors",
        "label": "Primary card — border",
    },
    {
        "key": "color_card_primary_border_dark",
        "kind": "color",
        "group": "Colors",
        "label": "Primary card — border (dark)",
    },
    {
        "key": "color_card_secondary_bg",
        "kind": "color",
        "group": "Colors",
        "label": "Secondary card — background",
        "help": "Default background for feature cards and every soft-surface card that shares the features-block style.",
    },
    {
        "key": "color_card_secondary_bg_dark",
        "kind": "color",
        "group": "Colors",
        "label": "Secondary card — background (dark)",
        "help": "Background used when the public site renders in dark mode.",
    },
    {
        "key": "color_card_secondary_border",
        "kind": "color",
        "group": "Colors",
        "label": "Secondary card — border",
    },
    {
        "key": "color_card_secondary_border_dark",
        "kind": "color",
        "group": "Colors",
        "label": "Secondary card — border (dark)",
    },
    {
        "key": "color_card_primary_hover_border",
        "kind": "color",
        "group": "Colors",
        "label": "Primary card — hover border",
        "help": "Border colour applied on hover. Defaults to the primary card's resting border (no visible shift).",
    },
    {
        "key": "color_card_secondary_hover_border",
        "kind": "color",
        "group": "Colors",
        "label": "Secondary card — hover border",
        "help": "Border colour applied on hover. Defaults to the accent colour (matches the legacy feature-card hover).",
    },
    # ----- Layout -----
    {
        "key": "section_gap",
        "kind": "scale",
        "scale": "spacing",
        "group": "Layout",
        "label": "Default section spacing",
        "help": "Vertical rhythm between top-level sections.",
    },
    {
        "key": "container_max_px",
        "kind": "int",
        "min": 720,
        "max": 1600,
        "step": 20,
        "group": "Layout",
        "label": "Container max width (px)",
    },
    {
        "key": "container_pad_desktop",
        "kind": "text",
        "max_len": 16,
        "group": "Layout",
        "label": "Container padding — desktop",
        "placeholder": "5vw",
        "help": "Horizontal padding inside the container at desktop widths. Default 5vw keeps a visible gutter at intermediate widths where the boxed max-width cap doesn't yet engage. Any CSS length: 0, 24px, 2rem, 5vw, 5%.",
    },
    {
        "key": "container_pad_mobile",
        "kind": "text",
        "max_len": 16,
        "group": "Layout",
        "label": "Container padding — mobile",
        "placeholder": "5vw",
        "help": "Horizontal padding inside the container at mobile widths (≤768px). Default 5vw keeps a small gutter so content doesn't crash into the screen edges.",
    },
    {"key": "card_radius", "kind": "scale", "scale": "radius", "group": "Layout", "label": "Card radius"},
    {
        "key": "card_shadow",
        "kind": "scale",
        "scale": "shadow",
        "group": "Layout",
        "label": "Card shadow",
        "help": "Shadow on panels that use neither card style, such as the event poster's ticket and the actions panel on a meeting page.",
    },
    # ----- Buttons -----
    {"key": "color_btn_primary_bg", "kind": "color", "group": "Buttons", "label": "Primary — background"},
    {
        "key": "color_btn_primary_hover_bg",
        "kind": "color",
        "group": "Buttons",
        "label": "Primary — hover background",
    },
    {"key": "color_btn_primary_text", "kind": "color", "group": "Buttons", "label": "Primary — text"},
    {"key": "color_btn_primary_border", "kind": "color", "group": "Buttons", "label": "Primary — border"},
    {
        "key": "color_btn_primary_hover_border",
        "kind": "color",
        "group": "Buttons",
        "label": "Primary — hover border",
    },
    {
        "key": "btn_primary_border_width",
        "kind": "scale",
        "scale": "border_width",
        "group": "Buttons",
        "label": "Primary — border width",
    },
    {
        "key": "btn_primary_hover_border_width",
        "kind": "scale",
        "scale": "border_width",
        "group": "Buttons",
        "label": "Primary — hover border width",
    },
    {"key": "color_btn_secondary_bg", "kind": "color", "group": "Buttons", "label": "Secondary — background"},
    {
        "key": "color_btn_secondary_hover_bg",
        "kind": "color",
        "group": "Buttons",
        "label": "Secondary — hover background",
    },
    {"key": "color_btn_secondary_text", "kind": "color", "group": "Buttons", "label": "Secondary — text"},
    {"key": "color_btn_secondary_border", "kind": "color", "group": "Buttons", "label": "Secondary — border"},
    {
        "key": "color_btn_secondary_hover_border",
        "kind": "color",
        "group": "Buttons",
        "label": "Secondary — hover border",
    },
    {
        "key": "btn_secondary_border_width",
        "kind": "scale",
        "scale": "border_width",
        "group": "Buttons",
        "label": "Secondary — border width",
    },
    {
        "key": "btn_secondary_hover_border_width",
        "kind": "scale",
        "scale": "border_width",
        "group": "Buttons",
        "label": "Secondary — hover border width",
    },
    {"key": "btn_radius", "kind": "scale", "scale": "radius", "group": "Buttons", "label": "Radius"},
    {
        "key": "btn_padding_x",
        "kind": "text",
        "max_len": 16,
        "group": "Buttons",
        "label": "Horizontal padding (left/right)",
        "placeholder": "28px",
        "help": "Any CSS length: 28px, 1.75rem, 2vw.",
    },
    {
        "key": "btn_padding_y",
        "kind": "text",
        "max_len": 16,
        "group": "Buttons",
        "label": "Vertical padding (top/bottom)",
        "placeholder": "14px",
        "help": "Any CSS length: 14px, 0.875rem, 1vw.",
    },
    {
        "key": "btn_weight",
        "kind": "select",
        "choices": WEIGHT_KEYS,
        "group": "Buttons",
        "label": "Font weight",
    },
    {
        "key": "btn_text_transform",
        "kind": "select",
        "choices": TEXT_TRANSFORM_KEYS,
        "group": "Buttons",
        "label": "Text transform",
    },
    {
        "key": "btn_decoration",
        "kind": "select",
        "choices": LINK_DECORATION_KEYS,
        "group": "Buttons",
        "label": "Text decoration",
        "help": "Off (`none`) keeps anchor-styled buttons free of underline.",
    },
    {
        "key": "btn_shadow",
        "kind": "select",
        "choices": ON_OFF_KEYS,
        "group": "Buttons",
        "label": "Primary — drop shadow",
        "help": "Soft shadow under primary buttons at rest. Off makes the button sit flat on the page.",
    },
    {
        "key": "btn_hover_transform",
        "kind": "select",
        "choices": ON_OFF_KEYS,
        "group": "Buttons",
        "label": "Primary — hover lift",
        "help": "Slight upward translate on hover that gives primary buttons a lift cue.",
    },
    {
        "key": "btn_hover_glow",
        "kind": "select",
        "choices": ON_OFF_KEYS,
        "group": "Buttons",
        "label": "Primary — hover glow",
        "help": "Larger coloured shadow on hover that reads as an outer glow.",
    },
    # ----- Links -----
    {
        "key": "link_decoration",
        "kind": "select",
        "choices": LINK_DECORATION_KEYS,
        "group": "Links",
        "label": "Body link decoration",
    },
    {
        "key": "link_decoration_hover",
        "kind": "select",
        "choices": LINK_DECORATION_KEYS,
        "group": "Links",
        "label": "Body link decoration on hover",
    },
    {
        "key": "megamenu_link_decoration",
        "kind": "select",
        "choices": LINK_DECORATION_KEYS,
        "group": "Links",
        "label": "Mega-menu link decoration",
    },
    {
        "key": "megamenu_link_decoration_hover",
        "kind": "select",
        "choices": LINK_DECORATION_KEYS,
        "group": "Links",
        "label": "Mega-menu link decoration on hover",
    },
    # ----- Text -----
    {
        "key": "text_size_base",
        "kind": "text",
        "max_len": 16,
        "group": "Text",
        "label": "Base size",
        "placeholder": "1rem",
    },
    {
        "key": "text_line_height",
        "kind": "text",
        "max_len": 16,
        "group": "Text",
        "label": "Line height",
        "placeholder": "1.6",
    },
    # ----- Card styles -----
    # The 8 card colour tokens above (in Colors) are mirrored into this
    # group by the admin template: same canonical form inputs, rendered
    # twice with bidirectional JS sync, so an admin can tune the look
    # from either tab without losing changes.
    {
        "key": "card_primary_border_width",
        "kind": "scale",
        "scale": "border_width",
        "group": "Card styles",
        "label": "Primary card — border width",
    },
    {
        "key": "card_primary_shadow",
        "kind": "scale",
        "scale": "shadow",
        "group": "Card styles",
        "label": "Primary card — shadow",
    },
    {
        "key": "card_primary_hover_shadow",
        "kind": "scale",
        "scale": "shadow",
        "group": "Card styles",
        "label": "Primary card — hover shadow",
    },
    # Single shadow tint per card style — applies to both the resting
    # and the hover shadow on this card kind, and identically in light
    # and dark mode. Alpha comes from whichever shadow scale is
    # currently selected; this colour just supplies the RGB.
    {
        "key": "card_primary_shadow_color",
        "kind": "color",
        "group": "Card styles",
        "label": "Primary card — shadow color",
    },
    {
        "key": "card_primary_shadow_color_dark",
        "kind": "color",
        "group": "Card styles",
        "label": "Primary card — shadow color (dark mode)",
    },
    {
        "key": "card_primary_transition",
        "kind": "scale",
        "scale": "transition",
        "group": "Card styles",
        "label": "Primary card — transition",
    },
    {
        "key": "card_primary_hover_transform",
        "kind": "scale",
        "scale": "transform",
        "group": "Card styles",
        "label": "Primary card — hover transform",
    },
    {
        "key": "card_secondary_border_width",
        "kind": "scale",
        "scale": "border_width",
        "group": "Card styles",
        "label": "Secondary card — border width",
    },
    {
        "key": "card_secondary_shadow",
        "kind": "scale",
        "scale": "shadow",
        "group": "Card styles",
        "label": "Secondary card — shadow",
    },
    {
        "key": "card_secondary_hover_shadow",
        "kind": "scale",
        "scale": "shadow",
        "group": "Card styles",
        "label": "Secondary card — hover shadow",
    },
    {
        "key": "card_secondary_shadow_color",
        "kind": "color",
        "group": "Card styles",
        "label": "Secondary card — shadow color",
    },
    {
        "key": "card_secondary_shadow_color_dark",
        "kind": "color",
        "group": "Card styles",
        "label": "Secondary card — shadow color (dark mode)",
    },
    {
        "key": "card_secondary_transition",
        "kind": "scale",
        "scale": "transition",
        "group": "Card styles",
        "label": "Secondary card — transition",
    },
    {
        "key": "card_secondary_hover_transform",
        "kind": "scale",
        "scale": "transform",
        "group": "Card styles",
        "label": "Secondary card — hover transform",
    },
]

DESIGN_FIELDS += [
    {
        "key": "color_footer_dark_bg",
        "kind": "color",
        "group": "Footer",
        "label": "Background",
        "help": "Behind a dark footer when its background style doesn't paint one (a Solid style with no color picked).",
    },
    {
        "key": "color_footer_dark_line",
        "kind": "color",
        "group": "Footer",
        "label": "Lines",
        "help": "The top border and the rules between rows.",
    },
    {
        "key": "color_footer_dark_text",
        "kind": "color",
        "group": "Footer",
        "label": "Text on a light page",
        "help": "Text and links of the always-dark footer while the rest of the page is light.",
    },
    {
        "key": "color_footer_dark_muted",
        "kind": "color",
        "group": "Footer",
        "label": "Text on a dark page",
        "help": "Links, tagline and copyright when the whole page is in dark mode; kept quiet against the dark page.",
    },
    {
        "key": "color_footer_dark_chip",
        "kind": "color",
        "group": "Footer",
        "label": "Social icon",
        "help": "The circle behind each social icon.",
    },
    {
        "key": "color_footer_dark_chip_hover",
        "kind": "color",
        "group": "Footer",
        "label": "Social icon on hover",
    },
]

DESIGN_FIELDS_BY_KEY = {f["key"]: f for f in DESIGN_FIELDS}
