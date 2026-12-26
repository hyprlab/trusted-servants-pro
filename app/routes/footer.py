# SPDX-License-Identifier: AGPL-3.0-or-later
"""The frontend footer: its page, block types, block normalizing and the
footer saves."""

from flask import current_app, flash, redirect, render_template, request, url_for

from .. import imgcache
from ..marathons import donations, parts
from ..marathons import footer as marathon_footer
from ..marathons import settings as marathon_settings
from ..marathons.times import zone_choices
from ..models import CustomLayout, Location, db
from .core import _get_site_setting, admin_required, bp
from .frontend_helpers import _dynbg_config_from_form


def _prebuilt_footer_blocks():
    from ..frontend import FOOTER_PREBUILT_BLOCKS

    return FOOTER_PREBUILT_BLOCKS


def _footer_active_block_types(active_key, active_rows):
    """Return the set of block-type strings used by the active footer
    layout. For prebuilt keys we read from the hardcoded mapping above;
    for custom layouts we walk the saved rows + columns."""
    if active_rows:
        types = set()
        for row in active_rows:
            for col in row.get("columns") or []:
                for b in col:
                    t = b.get("type") if isinstance(b, dict) else None
                    if t:
                        types.add(t)
        return types
    return set(_prebuilt_footer_blocks().get(active_key, []))


@bp.route("/frontend/footer")
@admin_required
def frontend_footer():
    s = _get_site_setting()
    return _marathon_footer(parts.of(s)) if s.is_marathon else _fellowship_footer(s)


def _fellowship_footer(s):
    """Render the Footer admin. When the active layout is a custom
    CustomLayout (kind='footer'), the page shows an additional
    "Active layout structure" card visualising rows/columns/blocks so
    the admin sees which slots they're filling. Prebuilt layouts skip
    that card — their structure is fixed in the Jinja file.

    `active_block_types` drives which content-editor cards render: only
    the editors whose block type the active layout actually uses are
    shown. Switching to a layout that doesn't include, say, social
    icons hides the Social icons editor — the data still persists in
    JSON; switching back reveals the editor and its saved values."""
    import json as _json

    from ..blocks import footer_content
    from ..frontend import FOOTER_SURFACE_THEMES, THEMES, all_footer_layouts

    active_key = (s.frontend_footer_template if s else None) or "classic"
    active_layout = CustomLayout.query.filter_by(key=active_key, kind="footer").first()
    active_rows = None
    if active_layout:
        try:
            active_rows = _normalize_footer_blocks(_json.loads(active_layout.blocks_json or "[]"))
        except (ValueError, TypeError):
            active_rows = []
    used_types = _footer_active_block_types(active_key, active_rows)
    from ..builder import site_convert

    built = site_convert.stored(s, "footer")
    if built is not None:
        used_types = site_convert.footer_block_types(built)
    # Pre-defined Meeting Locations from Settings, offered as a checklist
    # in the Locations tab. In-person only: online meetings have no
    # address to show.
    all_locations = Location.query.filter(Location.location_type == "in_person").order_by(Location.name).all()
    layouts = all_footer_layouts()
    theme_key = s.frontend_theme or "classic"
    return render_template(
        "frontend_footer.html",
        site=s,
        footer=footer_content(s),
        footer_layouts=layouts,
        active_key=active_key,
        active_name=next((l.name for l in layouts if l.key == active_key), active_key),
        used_types=used_types,
        off_types=set(),
        all_locations=all_locations,
        theme_name=next((t["name"] for t in THEMES if t["key"] == theme_key), theme_key),
        surface_follows=theme_key in FOOTER_SURFACE_THEMES,
    )


def _marathon_footer(s):
    """The Footer screen while the Marathon website is on: the built-in
    layouts, and that website's own content and parts."""
    from ..builder import marathon_convert, site_convert
    from ..frontend import FOOTER_TEMPLATES

    mx, key = marathon_settings.get(s), s.frontend_footer_template
    tree = site_convert.stored(s, "footer") or marathon_convert.footer_tree(key)
    common, rest = zone_choices(mx["timezone"])
    return render_template(
        "frontend_footer.html",
        site=s,
        mx=mx,
        footer=marathon_footer.content(s),
        footer_layouts=[{**t, "is_prebuilt": True} for t in FOOTER_TEMPLATES],
        active_key=key,
        active_name=next(t["name"] for t in FOOTER_TEMPLATES if t["key"] == key),
        used_types=site_convert.footer_block_types(tree),
        off_types=marathon_footer.off(s),
        giving=donations.get(s),
        zones=common,
        more_zones=rest,
    )


# Block types valid inside a footer custom layout. The footer dispatcher
# (frontend/footers/_custom.html) walks these in order; each renders the
# matching `frontend/footers/blocks/_<type>.html` partial which reads
# from the shared structured content (footer_content(site)).
_FOOTER_BLOCK_TYPES = {
    "brand",
    "link_columns",
    "social_row",
    "secondary_nav",
    "copyright",
    "divider",
    "spacer",
    "meeting_locations",
    "contact_section",
    "powered_by",
    "admin_login",
    "privacy_links",
}


_FOOTER_VALID_COLS = {1, 2, 3, 4}


def _normalize_footer_blocks(raw_list):
    """Validate a footer custom-layout block list. The canonical shape is:
        [{"type": "row", "cols": 1-4,
          "columns": [[{type: <block-type>}, ...], ...]}, ...]
    The auto-migration path: a legacy flat list ([{type: <bt>}, ...]) gets
    wrapped in a single 1-column row so older saves keep rendering after
    the rows+cols upgrade. Block types must be in _FOOTER_BLOCK_TYPES;
    column count clamps to 1-4; columns past `cols` are dropped, missing
    columns are padded with empty arrays."""
    if not raw_list:
        return []
    out = []
    legacy_flat = []  # any top-level non-row entries collected here
    for b in raw_list:
        if not isinstance(b, dict):
            continue
        t = (b.get("type") or "").strip()
        if t == "row":
            try:
                cols = int(b.get("cols") or 1)
            except (TypeError, ValueError):
                cols = 1
            if cols not in _FOOTER_VALID_COLS:
                cols = 1
            raw_columns = b.get("columns") or []
            columns = []
            for col in raw_columns[:cols]:
                if not isinstance(col, list):
                    columns.append([])
                    continue
                clean = []
                for bb in col:
                    if isinstance(bb, dict) and bb.get("type") in _FOOTER_BLOCK_TYPES:
                        clean.append({"type": bb["type"]})
                columns.append(clean)
            while len(columns) < cols:
                columns.append([])
            out.append({"type": "row", "cols": cols, "columns": columns})
        elif t in _FOOTER_BLOCK_TYPES:
            legacy_flat.append({"type": t})
    # Wrap any top-level legacy blocks as one 1-col row so the saved
    # layout still renders.
    if legacy_flat:
        out.insert(0 if not out else len(out), {"type": "row", "cols": 1, "columns": [legacy_flat]})
    return out


@bp.route("/frontend/footer-save", methods=["POST"])
@admin_required
def frontend_footer_save():
    """Save the footer's content (the tabs on the Footer page), the chosen
    layout and, for a custom layout, its rows. How the footer looks
    (background, width, height, text size) is saved from Design → Footer."""
    s = _get_site_setting()
    if s.is_marathon:
        marathon_footer.save(s, request.form)
    else:
        _apply_footer_form(s, request.form, request.files)
    db.session.commit()
    flash("Footer saved", "success")
    return redirect(url_for("main.frontend_footer"))


def _apply_footer_form(s, form, files):
    """Apply the Footer page's form to ``s``: layout choice, content, and
    the rows of a custom layout. The caller commits."""
    import json as _json

    from ..blocks import footer_content, parse_footer
    from ..frontend import FOOTER_TEMPLATES

    # Layout choice: a prebuilt key or a footer CustomLayout.
    key = (form.get("frontend_footer_template") or "").strip()
    if key and (
        key in {t["key"] for t in FOOTER_TEMPLATES}
        or CustomLayout.query.filter_by(key=key, kind="footer").first()
    ):
        s.frontend_footer_template = key
    # Older posts (and the Design page before it moved) carried the
    # footer's size settings; they are only written when present.
    if "frontend_footer_width_mode" in form:
        _save_footer_size(s, form)
    # Brand block's own logo. `clear_brand_logo` forgets the file name;
    # the file itself is left for cleanup.
    if "footer_brand_present" in form:
        if form.get("clear_brand_logo") == "1":
            s.frontend_brand_logo_filename = None
        upload = files.get("frontend_brand_logo") if files else None
        if upload and upload.filename:
            import os
            from uuid import uuid4

            from werkzeug.utils import secure_filename

            safe = secure_filename(upload.filename) or "brand-logo"
            stored = f"{uuid4().hex}_{safe}"
            upload.save(os.path.join(current_app.config["UPLOAD_FOLDER"], stored))
            s.frontend_brand_logo_filename = stored
            imgcache.note_image_change()  # bust cached brand-logo URL
    # Content: parse_footer keeps each section whose editor didn't post.
    if "footer_blocks_present" in form:
        content = parse_footer(form, existing=footer_content(s))
        s.frontend_footer_blocks_json = _json.dumps(content)


def _save_footer_size(s, form):
    """Footer width, minimum height and text size (Design → Footer)."""
    from ..widths import normalize_width_mode

    def _int(name, lo, hi, default):
        try:
            v = int(form.get(name) or default)
        except (TypeError, ValueError):
            v = default
        return max(lo, min(v, hi))

    s.frontend_footer_width_mode = normalize_width_mode(
        form.get("frontend_footer_width_mode"), s.frontend_footer_width_mode or "boxed"
    )
    s.frontend_footer_max_width = _int("frontend_footer_max_width", 600, 2400, 1160)
    s.frontend_footer_padding_pct = _int("frontend_footer_padding_pct", 0, 20, 5)
    s.frontend_footer_min_height_vh = _int("frontend_footer_min_height_vh", 0, 100, 0)
    s.frontend_footer_font_scale = _int("frontend_footer_font_scale", 50, 200, 100)


def _save_footer_appearance(s, form):
    """Design → Footer: size, the always-dark or follow-page mode, and the
    background (style, its settings, particles). The caller commits."""
    import json as _json

    from ..blocks import footer_content, parse_footer_bg

    _save_footer_size(s, form)
    mode = (form.get("frontend_footer_bg_mode") or "").strip().lower()
    if mode in ("light", "dark"):
        s.frontend_footer_bg_mode = mode
    bg = parse_footer_bg(form)
    if bg is not None:
        # The Dynamic style's picker posts the shared dynbg fields, which
        # only this module knows how to bundle.
        from .. import dynbg as _dynbg

        bg["dynamic_key"] = _dynbg.normalize(form.get("footer_bg_dynamic_key"))
        bg["dynbg_config"] = _dynbg_config_from_form(form, "footer_bg_dynbg_config_json")
        content = footer_content(s)
        content["bg"] = bg
        s.frontend_footer_blocks_json = _json.dumps(content)
