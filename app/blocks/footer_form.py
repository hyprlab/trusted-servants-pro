# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reading the footer editor's form posts: content and background."""

from .footer import FOOTER_DEFAULTS, _coerce_hex, _normalize_footer_bg

FOOTER_MAX_COLUMNS = 6
FOOTER_MAX_LINKS = 12
FOOTER_MAX_SOCIAL = 10
FOOTER_MAX_SECONDARY = 8
FOOTER_MAX_LOCATIONS = 12
FOOTER_MAX_CONTACT_PANES = 4


def parse_footer_bg(form):
    """Read the footer background controls (_footer_bg_controls.html,
    on Design → Footer) into a normalized background dict, or None when
    the post doesn't carry them (``footer_bg_section_present``). The
    Dynamic style's ``dynamic_key`` / ``dynbg_config`` come back empty:
    routes._save_footer_appearance fills them from the dynbg picker."""
    if "footer_bg_section_present" not in form:
        return None
    # Sinewave palette — four discrete colour pickers
    # `footer_bg_sinewave_c1` … `c4`. Empty / non-hex slots drop out
    # so the public footer falls back to the default teal→blue→purple
    # when no valid colours are stored. Legacy comma-separated
    # `footer_bg_sinewave_colors` field is still honoured for posts
    # from older form caches.
    sw_list = []
    for i in range(1, 5):
        c = (form.get(f"footer_bg_sinewave_c{i}") or "").strip()
        if c and _coerce_hex(c):
            sw_list.append(c)
    if not sw_list:
        sw_raw = (form.get("footer_bg_sinewave_colors") or "").strip()
        if sw_raw:
            try:
                import json as _json_local

                parsed = _json_local.loads(sw_raw)
                if isinstance(parsed, list):
                    sw_list = [str(c) for c in parsed]
            except (ValueError, TypeError):
                sw_list = [c.strip() for c in sw_raw.split(",") if c.strip()]
    # Wave-shape JSON — emitted by the admin's Randomize button as a
    # `{f1Mul, f2Mul, amp1, amp2, phase}` blob. Empty / invalid →
    # fall back to the canonical wave on the public painter.
    sw_wave = None
    raw_wave = (form.get("footer_bg_sinewave_wave") or "").strip()
    if raw_wave:
        try:
            import json as _json_local

            parsed_wave = _json_local.loads(raw_wave)
            if isinstance(parsed_wave, dict):
                sw_wave = parsed_wave
        except (ValueError, TypeError):
            sw_wave = None
    # Solid and Gradient each have their own first color input. A
    # Solid color stays empty (the theme's footer color) until the
    # admin picks one, flagged by `footer_bg_color_custom`.
    _style = (form.get("footer_bg_style") or "").strip()
    if _style == "gradient":
        _color = form.get("footer_bg_gradient_start") or form.get("footer_bg_color")
    elif "footer_bg_color_custom" in form and form.get("footer_bg_color_custom") != "1":
        _color = ""
    else:
        _color = form.get("footer_bg_color")
    return _normalize_footer_bg(
        {
            "style": form.get("footer_bg_style"),
            "color": _color,
            "color_2": form.get("footer_bg_color_2"),
            "gradient_angle": form.get("footer_bg_gradient_angle"),
            "hue": form.get("footer_bg_hue"),
            "hue_2": form.get("footer_bg_hue_2"),
            "blur": form.get("footer_bg_blur"),
            "opacity": form.get("footer_bg_opacity"),
            "randomize": form.get("footer_bg_randomize") == "1",
            "sinewave_colors": sw_list,
            "sinewave_wave": sw_wave,
            "sinewave_randomize_colors": form.get("footer_bg_sinewave_randomize_colors") == "1",
            "sinewave_randomize_wave": form.get("footer_bg_sinewave_randomize_wave") == "1",
            "particle_enabled": form.get("footer_bg_particle_enabled") == "1",
            "particle_effect": form.get("footer_bg_particle_effect"),
            "particle_speed": form.get("footer_bg_particle_speed"),
            "particle_size": form.get("footer_bg_particle_size"),
        }
    )


def parse_footer(form, existing=None):
    """Read the structured footer admin form into the canonical dict.
    Each editor section carries its own `footer_<section>_present`
    hidden marker; sections whose marker is missing (e.g. their card
    was hidden because the active layout doesn't use that block) fall
    back to the `existing` dict so the data isn't wiped on save. Empty
    rows are dropped; per-section caps prevent runaway growth."""
    existing = existing or {}

    # ── Brand ──
    if "footer_brand_present" in form:
        raw_src = (form.get("footer_brand_logo_source") or "").strip().lower()
        if raw_src not in ("header", "custom"):
            raw_src = FOOTER_DEFAULTS["brand"]["logo_source"]
        try:
            width = int(form.get("footer_brand_logo_width") or FOOTER_DEFAULTS["brand"]["logo_width"])
        except (TypeError, ValueError):
            width = FOOTER_DEFAULTS["brand"]["logo_width"]
        width = max(40, min(width, 600))
        brand = {
            "logo_source": raw_src,
            "logo_width": width,
            "tagline": (form.get("footer_brand_tagline") or "").strip(),
        }
    else:
        brand = existing.get("brand") or dict(FOOTER_DEFAULTS["brand"])

    # ── Columns ── section marker: `footer_cols_section_present`. Row
    # markers (`footer_col_present=<idx>`) drive enumeration; without
    # the section marker we keep whatever was previously saved.
    if "footer_cols_section_present" in form:
        columns = []
        for raw_idx in form.getlist("footer_col_present"):
            try:
                i = int(raw_idx)
            except (TypeError, ValueError):
                continue
            title = (form.get(f"footer_col_{i}_title") or "").strip()
            links = []
            for raw_lidx in form.getlist(f"footer_col_{i}_link_present"):
                try:
                    j = int(raw_lidx)
                except (TypeError, ValueError):
                    continue
                label = (form.get(f"footer_col_{i}_link_{j}_label") or "").strip()
                url = (form.get(f"footer_col_{i}_link_{j}_url") or "").strip()
                if not (label or url):
                    continue
                links.append(
                    {
                        "label": label,
                        "url": url,
                        "open_in_new_tab": form.get(f"footer_col_{i}_link_{j}_new_tab") == "1",
                    }
                )
                if len(links) >= FOOTER_MAX_LINKS:
                    break
            if not (title or links):
                continue
            columns.append({"title": title, "links": links})
            if len(columns) >= FOOTER_MAX_COLUMNS:
                break
    else:
        columns = existing.get("columns") or []

    # ── Social row ──
    if "footer_social_section_present" in form:
        social = []
        for raw_idx in form.getlist("footer_social_present"):
            try:
                i = int(raw_idx)
            except (TypeError, ValueError):
                continue
            icon = (form.get(f"footer_social_{i}_icon") or "").strip()
            label = (form.get(f"footer_social_{i}_label") or "").strip()
            url = (form.get(f"footer_social_{i}_url") or "").strip()
            if not (icon or url):
                continue
            social.append({"icon": icon, "label": label, "url": url})
            if len(social) >= FOOTER_MAX_SOCIAL:
                break
    else:
        social = existing.get("social") or []

    # ── Secondary nav ──
    if "footer_secnav_section_present" in form:
        secondary_nav = []
        for raw_idx in form.getlist("footer_nav_present"):
            try:
                i = int(raw_idx)
            except (TypeError, ValueError):
                continue
            label = (form.get(f"footer_nav_{i}_label") or "").strip()
            url = (form.get(f"footer_nav_{i}_url") or "").strip()
            if not (label or url):
                continue
            secondary_nav.append(
                {"label": label, "url": url, "open_in_new_tab": form.get(f"footer_nav_{i}_new_tab") == "1"}
            )
            if len(secondary_nav) >= FOOTER_MAX_SECONDARY:
                break
    else:
        secondary_nav = existing.get("secondary_nav") or []

    # ── Meeting locations ──
    if "footer_loc_section_present" in form:
        locations = []
        for raw_idx in form.getlist("footer_loc_present"):
            try:
                i = int(raw_idx)
            except (TypeError, ValueError):
                continue
            name = (form.get(f"footer_loc_{i}_name") or "").strip()
            street = (form.get(f"footer_loc_{i}_street") or "").strip()
            city = (form.get(f"footer_loc_{i}_city") or "").strip()
            state = (form.get(f"footer_loc_{i}_state") or "").strip()
            zip_code = (form.get(f"footer_loc_{i}_zip_code") or "").strip()
            note = (form.get(f"footer_loc_{i}_note") or "").strip()
            website_url = (form.get(f"footer_loc_{i}_website_url") or "").strip()
            maps_url = (form.get(f"footer_loc_{i}_maps_url") or "").strip()
            icon = (form.get(f"footer_loc_{i}_icon") or "").strip()
            # Sync the legacy `address` column from the split fields so
            # any callers reading `it.address` still see the canonical
            # string. Falls back to a posted `_address` value when the
            # admin form isn't in split-fields mode (legacy saves).
            csz_line = (
                ", ".join(p for p in [city, " ".join(p for p in [state, zip_code] if p)] if p)
                if (city or state or zip_code)
                else ""
            )
            address_lines_acc = [p for p in [street, csz_line] if p]
            address = (
                "\n".join(address_lines_acc)
                if address_lines_acc
                else (form.get(f"footer_loc_{i}_address") or "").strip()
            )
            if not (name or street or city or address):
                continue
            locations.append(
                {
                    "name": name,
                    "street": street,
                    "city": city,
                    "state": state,
                    "zip_code": zip_code,
                    "address": address,
                    "note": note,
                    "website_url": website_url,
                    "maps_url": maps_url,
                    "icon": icon,
                }
            )
            if len(locations) >= FOOTER_MAX_LOCATIONS:
                break
        # Predefined Location IDs — checkbox list emits each checked
        # row as `footer_loc_predefined_id` with the integer PK as the
        # value. Drop noise + dupes; cap at FOOTER_MAX_LOCATIONS so a
        # giant Location table doesn't overrun the footer.
        predefined_ids = []
        seen = set()
        for raw in form.getlist("footer_loc_predefined_id"):
            try:
                n = int(raw)
            except (TypeError, ValueError):
                continue
            if n > 0 and n not in seen:
                seen.add(n)
                predefined_ids.append(n)
            if len(predefined_ids) >= FOOTER_MAX_LOCATIONS:
                break
        meeting_locations = {
            "heading": (form.get("footer_loc_heading") or "").strip()
            or FOOTER_DEFAULTS["meeting_locations"]["heading"],
            "predefined_ids": predefined_ids,
            "items": locations,
        }
    else:
        meeting_locations = existing.get("meeting_locations") or {
            "heading": FOOTER_DEFAULTS["meeting_locations"]["heading"],
            "predefined_ids": [],
            "items": [],
        }

    # ── Contact section panes ──
    if "footer_contact_section_present" in form:
        contact_panes = []
        for raw_idx in form.getlist("footer_contact_present"):
            try:
                i = int(raw_idx)
            except (TypeError, ValueError):
                continue
            heading = (form.get(f"footer_contact_{i}_heading") or "").strip()
            body = (form.get(f"footer_contact_{i}_body") or "").strip()
            if not (heading or body):
                continue
            contact_panes.append({"heading": heading, "body": body})
            if len(contact_panes) >= FOOTER_MAX_CONTACT_PANES:
                break
        contact_section = {"panes": contact_panes}
    else:
        contact_section = existing.get("contact_section") or {"panes": []}

    # ── Copyright ──
    if "footer_copyright_present" in form:
        copyright_str = (form.get("footer_copyright") or "").strip() or FOOTER_DEFAULTS["copyright"]
    else:
        copyright_str = existing.get("copyright") or FOOTER_DEFAULTS["copyright"]

    # ── Background: set on Design → Footer (parse_footer_bg); kept
    #    as saved unless this post carries the background controls. ──
    bg = parse_footer_bg(form) or existing.get("bg") or _normalize_footer_bg(None)

    return {
        "brand": brand,
        "columns": columns,
        "social": social,
        "secondary_nav": secondary_nav,
        "copyright": copyright_str,
        "meeting_locations": meeting_locations,
        "contact_section": contact_section,
        "bg": bg,
    }
