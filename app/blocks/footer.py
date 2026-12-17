# SPDX-License-Identifier: AGPL-3.0-or-later
"""The footer content store: its defaults, the normalizer every saved value
passes through, and ``footer_content(site)``.
"""

import json
import re as _re

# ─── Footer content layer ─────────────────────────────────────────────────
# Stored in SiteSetting.frontend_footer_blocks_json. Schema:
#
#   {
#     "brand": {"show": true, "show_logo": true, "tagline": "..."},
#     "columns": [
#       {"title": "Get involved",
#        "links": [{"label": "Meetings", "url": "/meetings",
#                   "open_in_new_tab": false}, ...]},
#       ...
#     ],
#     "social": [{"icon": "instagram", "label": "Instagram",
#                 "url": "https://..."}, ...],
#     "secondary_nav": [{"label": "Privacy", "url": "/privacy"}, ...],
#     "copyright": "© {year} {site_name}. All rights reserved."
#   }
#
# Footer templates read this dict via `footer_content(site)` below; missing
# keys fall back to FOOTER_DEFAULTS so a fresh install still renders well.

FOOTER_DEFAULTS = {
    "brand": {
        # Logo source: 'header' uses the public-site header logo
        # (`site.frontend_logo_filename`); 'custom' uses the dedicated
        # `site.frontend_brand_logo_filename` admins upload from the
        # Brand modal on the Footer admin. When neither file is present,
        # the brand block falls back to the text site name.
        "logo_source": "header",
        "logo_width": 180,
        "tagline": "",
    },
    "columns": [
        {
            "title": "Fellowship",
            "links": [
                {"label": "Meetings", "url": "#meetings", "open_in_new_tab": False},
                {"label": "About us", "url": "#about", "open_in_new_tab": False},
                {"label": "Get help", "url": "#contact", "open_in_new_tab": False},
            ],
        },
        {
            "title": "Resources",
            "links": [
                {"label": "Helpline", "url": "tel:+18556384373", "open_in_new_tab": False},
                {"label": "Find a meeting", "url": "/meetings", "open_in_new_tab": False},
                {"label": "Sign in", "url": "/tspro/auth/login", "open_in_new_tab": False},
            ],
        },
    ],
    "social": [],
    "secondary_nav": [
        {"label": "Privacy", "url": "#"},
        {"label": "Terms", "url": "#"},
    ],
    "copyright": "© {year} {site_name}. All rights reserved.",
    # Block-specific content for the meeting_locations footer block —
    # rendered as a card grid (3-4 columns) when placed in a layout.
    "meeting_locations": {
        "heading": "Search Meeting Locations",
        # Predefined-location IDs from the `Location` table — admin
        # checks them off in the footer modal; the public render
        # expands each ID to a card before falling through to `items`
        # (the manually-authored custom entries below).
        "predefined_ids": [],
        "items": [
            {
                "name": "TRIANGLE CLUB",
                "address": "1638 R St NW\nWashington, DC 20009",
                "note": 'with the "red door"',
                "url": "https://triangleclub.org/",
            },
            {
                "name": "DUPONT CIRCLE CLUB",
                "address": "1623 Connecticut Avenue, NW\nWashington, DC 20009",
                "note": "second floor",
                "url": "http://www.dupontcircleclub.org/",
            },
            {
                "name": "EMMANUEL EPISCOPAL CHURCH",
                "address": "811 Cathedral Street\nBaltimore, MD 21201",
                "note": "enter on W. Read Street",
                "url": "",
            },
            {
                "name": "IN OTHER CITIES",
                "address": "World-wide CMA meeting search",
                "note": "crystalmeth.org →",
                "url": "https://www.crystalmeth.org/",
            },
        ],
    },
    # Block-specific content for the contact_section footer block —
    # rendered as a 2-pane row of contact panels.
    "contact_section": {
        "panes": [
            {
                "heading": "Contact Us",
                "body": "For general inquiries, [contact us](https://www.crystalmeth.org/contact-help/).",
            },
            {
                "heading": "Meetings",
                "body": "We have in-person, online and hybrid meetings 7 days a week. See our [Meetings page](#meetings) for more information.",
            },
        ],
    },
    # Background generator — mirrors the hero's full menu (solid /
    # gradient / frosty / sinewave / image) plus an optional particle
    # overlay. The render macro reads from this dict and emits the
    # matching `.fe-footer-bg-<style>` markup. Reuses the hero's CSS +
    # JS effects (blob animation, particle canvas, sinewave gradient).
    # `dynamic` uses the shared dynamic-background library (app/dynbg/).
    "bg": {
        "style": "solid",  # solid | gradient | frosty | sinewave | dynamic
        "color": "",  # solid color OR gradient stop 1
        "color_2": "",  # gradient stop 2
        "gradient_angle": 180,
        "hue": 225,  # frosty primary hue
        "hue_2": 170,  # frosty accent hue
        "blur": 80,  # frosty blob blur (px)
        "opacity": 45,  # frosty blob opacity (0-100)
        "randomize": False,  # frosty: re-randomise hues on load
        "sinewave_colors": ["#16c2ba", "#1883d5", "#5a1ce5"],
        "sinewave_wave": None,  # None = default wave; dict = stored randomised
        "sinewave_randomize_colors": False,  # re-pick palette on every page load
        "sinewave_randomize_wave": False,  # re-pick wave shape on every page load
        "dynamic_key": None,  # dynbg CATALOG key
        "dynbg_config": None,  # dynbg config JSON (dynbg.encode_config)
        "particle_enabled": False,
        "particle_effect": "stars",
        "particle_speed": 100,
        "particle_size": 100,
    },
}


_FOOTER_LINK_FIELDS = ("label", "url", "open_in_new_tab")


def _coerce_footer_link(it, with_new_tab=True):
    out = {"label": "", "url": ""}
    if with_new_tab:
        out["open_in_new_tab"] = False
    if not isinstance(it, dict):
        return out
    out["label"] = (it.get("label") or "").strip()
    out["url"] = (it.get("url") or "").strip()
    if with_new_tab:
        out["open_in_new_tab"] = bool(it.get("open_in_new_tab"))
    return out


def _coerce_footer_column(c):
    if not isinstance(c, dict):
        c = {}
    return {
        "title": (c.get("title") or "").strip(),
        "links": [_coerce_footer_link(l) for l in (c.get("links") or []) if isinstance(l, dict)],
    }


def _coerce_footer_social(s):
    if not isinstance(s, dict):
        s = {}
    return {
        "icon": (s.get("icon") or "").strip(),
        "label": (s.get("label") or "").strip(),
        "url": (s.get("url") or "").strip(),
    }


def _coerce_footer_location(it):
    """Canonical custom-location shape. Mirrors the `Location` model's
    fieldset (street/city/state/zip + maps + website + notes) so the
    footer admin's "Custom locations" form has the same controls as
    Settings → Meeting Locations. Backward-compat: legacy `url` field
    is promoted to `website_url` when the latter is empty so existing
    saves survive the rename without losing their card-link data."""
    if not isinstance(it, dict):
        it = {}
    website_url = (it.get("website_url") or "").strip()
    if not website_url:
        website_url = (it.get("url") or "").strip()
    return {
        "name": (it.get("name") or "").strip(),
        "street": (it.get("street") or "").strip(),
        "city": (it.get("city") or "").strip(),
        "state": (it.get("state") or "").strip(),
        "zip_code": (it.get("zip_code") or "").strip(),
        # Legacy single-line address — kept for rows that pre-date the
        # split fields. Render-side falls back to it via address_lines.
        "address": (it.get("address") or "").strip(),
        "note": (it.get("note") or "").strip(),
        "maps_url": (it.get("maps_url") or "").strip(),
        "website_url": website_url,
        "icon": (it.get("icon") or "").strip(),
    }


def _coerce_footer_contact_pane(it):
    if not isinstance(it, dict):
        it = {}
    return {
        "heading": (it.get("heading") or "").strip(),
        "body": (it.get("body") or "").strip(),
    }


def _normalize_footer(stored):
    """Coerce stored footer JSON into the canonical shape, falling back to
    FOOTER_DEFAULTS for any missing or malformed branch. Returns a fresh
    dict so callers can mutate without touching the defaults."""
    if not isinstance(stored, dict):
        stored = {}
    brand_in = stored.get("brand") if isinstance(stored.get("brand"), dict) else {}
    raw_src = (brand_in.get("logo_source") or "").strip().lower()
    logo_source = raw_src if raw_src in ("header", "custom") else FOOTER_DEFAULTS["brand"]["logo_source"]
    try:
        logo_width = int(brand_in.get("logo_width") or FOOTER_DEFAULTS["brand"]["logo_width"])
    except (TypeError, ValueError):
        logo_width = FOOTER_DEFAULTS["brand"]["logo_width"]
    logo_width = max(40, min(logo_width, 600))
    brand = {
        "logo_source": logo_source,
        "logo_width": logo_width,
        "tagline": (brand_in.get("tagline") or "").strip(),
    }
    cols_in = stored.get("columns")
    if isinstance(cols_in, list):
        columns = [_coerce_footer_column(c) for c in cols_in]
    else:
        columns = [dict(c, links=list(c["links"])) for c in FOOTER_DEFAULTS["columns"]]
    social_in = stored.get("social")
    social = [_coerce_footer_social(s) for s in social_in] if isinstance(social_in, list) else []
    nav_in = stored.get("secondary_nav")
    if isinstance(nav_in, list):
        secondary_nav = [_coerce_footer_link(l) for l in nav_in]
    else:
        secondary_nav = list(FOOTER_DEFAULTS["secondary_nav"])
    copyright_str = stored.get("copyright")
    if not isinstance(copyright_str, str) or not copyright_str.strip():
        copyright_str = FOOTER_DEFAULTS["copyright"]
    # Meeting locations block content
    locs_in = stored.get("meeting_locations") if isinstance(stored.get("meeting_locations"), dict) else None
    if locs_in:
        loc_items = locs_in.get("items")
        loc_items = [_coerce_footer_location(i) for i in loc_items] if isinstance(loc_items, list) else []
        # Predefined IDs reference rows in the Location table — coerce
        # to a clean list of positive ints, dropping noise / dupes.
        raw_ids = locs_in.get("predefined_ids")
        predefined_ids = []
        if isinstance(raw_ids, list):
            seen = set()
            for v in raw_ids:
                try:
                    n = int(v)
                except (TypeError, ValueError):
                    continue
                if n > 0 and n not in seen:
                    seen.add(n)
                    predefined_ids.append(n)
        meeting_locations = {
            "heading": (locs_in.get("heading") or "").strip()
            or FOOTER_DEFAULTS["meeting_locations"]["heading"],
            "predefined_ids": predefined_ids,
            "items": loc_items,
        }
    else:
        d = FOOTER_DEFAULTS["meeting_locations"]
        meeting_locations = {
            "heading": d["heading"],
            "predefined_ids": list(d.get("predefined_ids") or []),
            "items": [dict(i) for i in d["items"]],
        }
    # Contact section block content
    cs_in = stored.get("contact_section") if isinstance(stored.get("contact_section"), dict) else None
    if cs_in:
        panes = cs_in.get("panes")
        panes = [_coerce_footer_contact_pane(p) for p in panes] if isinstance(panes, list) else []
        contact_section = {"panes": panes}
    else:
        contact_section = {"panes": [dict(p) for p in FOOTER_DEFAULTS["contact_section"]["panes"]]}
    return {
        "brand": brand,
        "columns": columns,
        "social": social,
        "secondary_nav": secondary_nav,
        "copyright": copyright_str,
        "meeting_locations": meeting_locations,
        "contact_section": contact_section,
        "bg": _normalize_footer_bg(stored.get("bg")),
    }


_FOOTER_BG_STYLES = {"solid", "gradient", "frosty", "sinewave", "dynamic"}
_FOOTER_BG_HEX_RE = _re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def _coerce_hex(v, fallback=""):
    v = (v or "").strip()
    return v if _FOOTER_BG_HEX_RE.match(v) else fallback


def _coerce_int(v, lo, hi, fallback):
    try:
        n = int(v)
    except (TypeError, ValueError):
        return fallback
    return max(lo, min(n, hi))


def _normalize_footer_bg(stored):
    """Coerce stored bg dict into the canonical shape, dropping invalid
    values back to the FOOTER_DEFAULTS. Hex colors are validated
    against #rrggbb / #rgb; integers clamped to sensible ranges."""
    d = FOOTER_DEFAULTS["bg"]
    if not isinstance(stored, dict):
        return {**d, "sinewave_colors": list(d["sinewave_colors"])}
    style = (stored.get("style") or "").strip().lower()
    if style not in _FOOTER_BG_STYLES:
        style = d["style"]
    sw = stored.get("sinewave_colors")
    sw_colors = []
    if isinstance(sw, list):
        for c in sw[:6]:
            hx = _coerce_hex(c if isinstance(c, str) else "")
            if hx:
                sw_colors.append(hx)
    if not sw_colors:
        sw_colors = list(d["sinewave_colors"])
    # Wave shape — five floats clamped to sensible ranges. Passing
    # None/missing/invalid leaves it unset so the public painter falls
    # back to the canonical wave.
    sw_wave = None
    raw_wave = stored.get("sinewave_wave")
    if isinstance(raw_wave, dict):
        try:
            sw_wave = {
                "f1Mul": max(0.1, min(float(raw_wave.get("f1Mul", 1.0)), 6.0)),
                "f2Mul": max(0.1, min(float(raw_wave.get("f2Mul", 2.3)), 8.0)),
                "amp1": max(0.0, min(float(raw_wave.get("amp1", 0.18)), 0.5)),
                "amp2": max(0.0, min(float(raw_wave.get("amp2", 0.09)), 0.4)),
                "phase": float(raw_wave.get("phase", 1.2)) % (2 * 3.141592653589793),
            }
        except (TypeError, ValueError):
            sw_wave = None
    # Dynamic background: a catalog key plus the picker's config, kept as
    # the JSON string every other dynbg surface stores.
    from .. import dynbg as _dynbg

    dyn_cfg = stored.get("dynbg_config")
    if isinstance(dyn_cfg, dict):
        dyn_cfg = json.dumps(dyn_cfg) if dyn_cfg else None
    elif isinstance(dyn_cfg, str) and dyn_cfg.strip():
        try:
            dyn_cfg = dyn_cfg if isinstance(json.loads(dyn_cfg), dict) else None
        except ValueError:
            dyn_cfg = None
    else:
        dyn_cfg = None
    return {
        "style": style,
        "color": _coerce_hex(stored.get("color")),
        "color_2": _coerce_hex(stored.get("color_2")),
        "gradient_angle": _coerce_int(stored.get("gradient_angle"), 0, 360, d["gradient_angle"]),
        "hue": _coerce_int(stored.get("hue"), 0, 360, d["hue"]),
        "hue_2": _coerce_int(stored.get("hue_2"), 0, 360, d["hue_2"]),
        "blur": _coerce_int(stored.get("blur"), 0, 200, d["blur"]),
        "opacity": _coerce_int(stored.get("opacity"), 0, 100, d["opacity"]),
        "randomize": bool(stored.get("randomize")),
        "sinewave_colors": sw_colors,
        "sinewave_wave": sw_wave,
        # Independent per-load randomise flags. Legacy
        # `sinewave_randomize` (single combined toggle) is honoured as a
        # fallback so existing rows don't lose their setting on first
        # read after the schema split.
        "sinewave_randomize_colors": bool(
            stored.get("sinewave_randomize_colors", stored.get("sinewave_randomize", False))
        ),
        "sinewave_randomize_wave": bool(
            stored.get("sinewave_randomize_wave", stored.get("sinewave_randomize", False))
        ),
        "dynamic_key": _dynbg.normalize(stored.get("dynamic_key")),
        "dynbg_config": dyn_cfg,
        "particle_enabled": bool(stored.get("particle_enabled")),
        "particle_effect": (stored.get("particle_effect") or d["particle_effect"]).strip(),
        "particle_speed": _coerce_int(stored.get("particle_speed"), 10, 400, d["particle_speed"]),
        "particle_size": _coerce_int(stored.get("particle_size"), 10, 400, d["particle_size"]),
    }


def footer_content(site):
    """Return the canonical footer content dict for a SiteSetting row.
    Reads the JSON column, normalizes, falls back to FOOTER_DEFAULTS."""
    raw = (site.frontend_footer_blocks_json if site else None) or ""
    try:
        stored = json.loads(raw) if raw else {}
    except (ValueError, TypeError):
        stored = {}
    return _normalize_footer(stored)
