# SPDX-License-Identifier: AGPL-3.0-or-later
"""Custom layouts and theme saves: the block types a layout allows and
normalizing a posted block list."""

import re as _re

from flask import abort, flash, jsonify, redirect, request, url_for

from ..models import CustomLayout, db
from .core import _get_site_setting, _safe_referrer, admin_required, bp
from .footer import _normalize_footer_blocks

_CUSTOM_LAYOUT_BLOCK_TYPES = {
    "hero",
    "quick_links",
    "meetings",
    "events",
    "about",
    "contact",
    "features",
    "cta",
    "stats",
    "testimonials",
    "faq",
    "inclusion",
    "split",
}

# Block types valid inside a Page custom layout. Mirrors the keys of
# `_PAGE_BLOCK_CATALOG` plus `split` (which the page route expands into
# a real two-column container at preset-apply time). Distinct from the
# homepage set since pages compose generic content blocks (paragraphs,
# headings, images, …) rather than the homepage's site-section blocks.
_PAGE_LAYOUT_BLOCK_TYPES = {
    "split",
    "container",
    "heading",
    "paragraph",
    "image",
    "button",
    "list",
    "callout",
    "video",
    "code",
    "separator",
    "toc_sidebar",
    "icon",
    # Homepage section blocks made available to content pages too.
    # `hero` embeds the site-wide hero (Settings → Frontend → Hero
    # drives every instance). `meetings` / `events` carry their own
    # per-instance config (same defaults as the homepage's section
    # blocks) and the page route pre-fetches the matching rows.
    # `features` is a self-contained cards block — heading / subheading
    # plus an inline list of {icon, title, body, href, …} items.
    # `faq` is a list of {question, answer, icon, icon_size} accordion
    # items; the public render's section heading is hardcoded (same as
    # the homepage's behaviour).
    "hero",
    "meetings",
    "events",
    "features",
    "faq",
}


_SPLIT_VALID_WIDTHS = {"boxed", "full"}
_SPLIT_VALID_SPACING = {"none", "tight", "default", "loose"}
_SPLIT_HEX_RE = _re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")


def _normalize_blocks(raw_list, allowed_types=None):
    """Recursively walk a list of {type,...} dicts from the builder.
    Drops unknown block types. For 'split' blocks, recurses into
    `left` / `right` AND round-trips the split's spacing + appearance
    settings (width, padding, top/bottom gap, inner gap, bg color) so
    editing the layout structure in the builder doesn't blow them away.
    The legacy `margin` field — which used to control top + bottom gap
    together — is migrated into `gap_top` + `gap_bottom` on read so old
    layouts upgrade transparently.

    `allowed_types` defaults to the homepage whitelist; pass
    `_PAGE_LAYOUT_BLOCK_TYPES` for the page admin's builder."""
    if allowed_types is None:
        allowed_types = _CUSTOM_LAYOUT_BLOCK_TYPES
    out = []
    for b in raw_list or []:
        t = ""
        left = right = None
        if isinstance(b, dict):
            t = (b.get("type") or "").strip()
            left = b.get("left")
            right = b.get("right")
        else:
            t = str(b).strip()
        if t not in allowed_types:
            continue
        if t == "split":
            norm = {
                "type": "split",
                "left": _normalize_blocks(left or [], allowed_types),
                "right": _normalize_blocks(right or [], allowed_types),
            }
            if isinstance(b, dict):
                w = (b.get("width") or "").strip().lower()
                p = (b.get("padding") or "").strip().lower()
                gt = (b.get("gap_top") or "").strip().lower()
                gb = (b.get("gap_bottom") or "").strip().lower()
                gp = (b.get("gap") or "").strip().lower()
                bg = (b.get("bg_color") or "").strip()
                # Legacy migration: pre-existing layouts stored a single
                # `margin` field; copy it forward into both new fields if
                # the new ones aren't explicitly set.
                legacy_m = (b.get("margin") or "").strip().lower()
                if legacy_m in _SPLIT_VALID_SPACING:
                    if not gt:
                        gt = legacy_m
                    if not gb:
                        gb = legacy_m

                if w in _SPLIT_VALID_WIDTHS:
                    norm["width"] = w
                if p in _SPLIT_VALID_SPACING:
                    norm["padding"] = p
                if gt in _SPLIT_VALID_SPACING:
                    norm["gap_top"] = gt
                if gb in _SPLIT_VALID_SPACING:
                    norm["gap_bottom"] = gb
                if gp in _SPLIT_VALID_SPACING:
                    norm["gap"] = gp
                for pk in ("pad_left_pct", "pad_right_pct"):
                    try:
                        n = int(b.get(pk) or 0)
                    except (TypeError, ValueError):
                        n = 0
                    n = max(0, min(50, n))
                    if n:
                        norm[pk] = n
                if bg and _SPLIT_HEX_RE.match(bg):
                    norm["bg_color"] = bg
                bg_l = (b.get("bg_color_left") or "").strip()
                bg_r = (b.get("bg_color_right") or "").strip()
                if bg_l and _SPLIT_HEX_RE.match(bg_l):
                    norm["bg_color_left"] = bg_l
                if bg_r and _SPLIT_HEX_RE.match(bg_r):
                    norm["bg_color_right"] = bg_r
                if b.get("bg_dark_mode"):
                    norm["bg_dark_mode"] = True
            out.append(norm)
        elif t == "container":
            # Container blocks recurse into a `blocks` array — same
            # whitelist as the parent, so nested containers are allowed
            # but disallowed types (e.g. split inside container, which
            # the builder UI also blocks) get dropped.
            inner = b.get("blocks") if isinstance(b, dict) else None
            cont = {
                "type": "container",
                "blocks": _normalize_blocks(inner or [], allowed_types),
            }
            # Preserve container-level dynbg state on layout-template
            # saves so a layout that ships a textured container makes
            # it through the normalizer with its picks intact. Each
            # value gates through the dynbg helpers so the layout
            # JSON can never carry an unknown overlay key or invalid
            # hex colour.
            from .. import dynbg as _dynbg

            if isinstance(b, dict):
                _bk = _dynbg.normalize(b.get("bg_dynamic_key"))
                if _bk:
                    cont["bg_dynamic_key"] = _bk
                _bo = _dynbg.normalize_overlay(b.get("bg_dynbg_overlay"))
                if _bo:
                    cont["bg_dynbg_overlay"] = _bo
                _bcols = [c for c in _dynbg.normalize_colors(b.get("bg_dynbg_colors") or []) if c]
                if _bcols:
                    cont["bg_dynbg_colors"] = _bcols
                _bsc = _dynbg.normalize_scope(b.get("bg_dynbg_overlay_scope"))
                if _bsc and _bsc != "all":
                    cont["bg_dynbg_overlay_scope"] = _bsc
                _bsz = _dynbg.normalize_float(
                    b.get("bg_dynbg_overlay_size"), _dynbg.NOISE_SIZE_MIN, _dynbg.NOISE_SIZE_MAX, None
                )
                if _bsz is not None and abs(_bsz - _dynbg.NOISE_SIZE_DEFAULT) > 1e-6:
                    cont["bg_dynbg_overlay_size"] = round(_bsz, 3)
                _bin = _dynbg.normalize_float(
                    b.get("bg_dynbg_overlay_intensity"),
                    _dynbg.NOISE_INTENSITY_MIN,
                    _dynbg.NOISE_INTENSITY_MAX,
                    None,
                )
                if _bin is not None and abs(_bin - _dynbg.NOISE_INTENSITY_DEFAULT) > 1e-6:
                    cont["bg_dynbg_overlay_intensity"] = round(_bin, 4)
                if b.get("bg_dynbg_randomize"):
                    cont["bg_dynbg_randomize"] = True
            out.append(cont)
        else:
            out.append({"type": t})
    return out


@bp.route("/frontend/custom-layout/save", methods=["POST"])
@admin_required
def frontend_custom_layout_save():
    """Persist a user-created layout from the drag-and-drop builder.
    Returns JSON {ok, key, layout} so the picker can re-render and
    auto-select the new entry. The optional `kind` field on the JSON
    payload lets the same endpoint serve homepage AND footer (and any
    future structural layout). Defaults to 'homepage' for backwards
    compat with existing builder calls."""
    import json as _json

    payload = request.get_json(silent=True) or {}
    kind = (payload.get("kind") or "homepage").strip().lower()
    if kind == "footer":
        blocks = _normalize_footer_blocks(payload.get("blocks") or [])
    elif kind == "homepage":
        blocks = _normalize_blocks(payload.get("blocks") or [])
    elif kind == "page":
        blocks = _normalize_blocks(payload.get("blocks") or [], allowed_types=_PAGE_LAYOUT_BLOCK_TYPES)
    else:
        return jsonify(ok=False, error=f"Unknown layout kind: {kind}"), 400
    if not blocks:
        return jsonify(ok=False, error="At least one block is required"), 400
    raw_name = (payload.get("name") or "").strip()[:120] or "Custom layout"
    # Generate a unique key from the name + a numeric suffix.
    base = _re.sub(r"[^a-z0-9]+", "-", raw_name.lower()).strip("-") or "custom"
    candidate = base
    i = 1
    while CustomLayout.query.filter_by(key=candidate).first() is not None:
        i += 1
        candidate = f"{base}-{i}"
    row = CustomLayout(
        key=candidate,
        name=raw_name,
        description=f"Custom layout · {len(blocks)} block{'' if len(blocks) == 1 else 's'}",
        blocks_json=_json.dumps(blocks),
        kind=kind,
        is_prebuilt=False,
    )
    db.session.add(row)
    db.session.commit()
    return jsonify(ok=True, key=row.key, name=row.name)


@bp.route("/frontend/custom-layout/<key>/update", methods=["POST"])
@admin_required
def frontend_custom_layout_update(key):
    """Replace a custom layout's name + blocks. Pre-built layouts seeded
    via _seed_custom_layouts are read-only — admins can clone them by
    using "Custom layout" in the picker but not edit the originals.
    Dispatches to the right block-type validator based on row.kind."""
    import json as _json

    row = CustomLayout.query.filter_by(key=key).first() or abort(404)
    if row.is_prebuilt:
        return jsonify(ok=False, error="Built-in layouts can't be edited"), 400
    payload = request.get_json(silent=True) or {}
    if row.kind == "footer":
        blocks = _normalize_footer_blocks(payload.get("blocks") or [])
    elif row.kind == "page":
        blocks = _normalize_blocks(payload.get("blocks") or [], allowed_types=_PAGE_LAYOUT_BLOCK_TYPES)
    else:
        blocks = _normalize_blocks(payload.get("blocks") or [])
    if not blocks:
        return jsonify(ok=False, error="At least one block is required"), 400
    raw_name = (payload.get("name") or "").strip()[:120] or row.name
    row.name = raw_name
    row.description = f"Custom layout · {len(blocks)} block{'' if len(blocks) == 1 else 's'}"
    row.blocks_json = _json.dumps(blocks)
    db.session.commit()
    return jsonify(ok=True, key=row.key, name=row.name)


@bp.route("/frontend/custom-layout/<key>/delete", methods=["POST"])
@admin_required
def frontend_custom_layout_delete(key):
    """Delete a custom layout. If the deleted layout was active on a
    page that uses it, fall back to the default 'classic' layout for
    that kind so the public site doesn't render against a missing key."""
    row = CustomLayout.query.filter_by(key=key).first() or abort(404)
    if row.is_prebuilt:
        return jsonify(ok=False, error="Built-in layouts can't be deleted"), 400
    s = _get_site_setting()
    if row.kind == "homepage" and s.frontend_homepage_template == row.key:
        s.frontend_homepage_template = "classic"
    if row.kind == "footer" and s.frontend_footer_template == row.key:
        s.frontend_footer_template = "classic"
    db.session.delete(row)
    db.session.commit()
    return jsonify(ok=True)


@bp.route("/frontend/theme-save", methods=["POST"])
@admin_required
def frontend_theme_save():
    """Apply a visual theme, with per-theme state persistence.

    Form fields:
      • ``frontend_theme`` — the theme to apply (defaults to the current one,
        so the modal can also re-apply a mode to the active theme).
      • ``restore_mode`` — ``last`` (default) restores the chosen theme's last
        saved state; ``default`` applies its built-in defaults.

    State model: switching AWAY from a theme snapshots its appearance fields
    so it can be returned to later; the current theme is also snapshotted the
    first time the switcher is ever used, so its look is never unrecoverable.
    Restoring a theme that was never customised falls back to its built-in
    defaults (so one theme's overrides never bleed into another).

    Cascades the chosen key to the header + mega-menu, and to the footer /
    homepage only when the theme ships a matching layout. Non-destructive:
    only appearance fields are touched — page/popup ``blocks_json`` and footer
    content are never changed.
    """
    from ..frontend import (
        FOOTER_TEMPLATES,
        HOMEPAGE_TEMPLATES,
        THEME_DEFAULT_MODE,
        THEMES,
        apply_theme_state,
        load_theme_states,
        reset_theme_state,
        save_theme_states,
        snapshot_theme_state,
    )
    from ..models import CustomLayout

    s = _get_site_setting()
    cur = s.frontend_theme or "classic"
    key = (request.form.get("frontend_theme") or "").strip()
    if key not in {t["key"] for t in THEMES}:
        key = cur
    restore_mode = (request.form.get("restore_mode") or "last").strip()
    if restore_mode not in ("last", "default"):
        restore_mode = "last"
    states = load_theme_states(s)
    switching = key != cur

    # Always remember the theme we're leaving (and capture the very first
    # theme we touch) so a "Return to last saved state" later has something
    # to come back to — and a Reset is always undoable.
    if switching or cur not in states:
        states[cur] = snapshot_theme_state(s)

    if switching:
        s.frontend_theme = key
        s.frontend_header_template = key
        s.frontend_megamenu_template = key
        footer_keys = {t["key"] for t in FOOTER_TEMPLATES} | {
            cl.key for cl in CustomLayout.query.filter_by(kind="footer").all()
        }
        if key in footer_keys:
            s.frontend_footer_template = key
        homepage_keys = {t["key"] for t in HOMEPAGE_TEMPLATES} | {
            cl.key for cl in CustomLayout.query.filter_by(kind="homepage").all()
        }
        if key in homepage_keys:
            s.frontend_homepage_template = key
        if key in THEME_DEFAULT_MODE:
            s.frontend_default_theme = THEME_DEFAULT_MODE[key]

    if restore_mode == "default":
        reset_theme_state(s, key)
        flash(f"“{key}” applied with built-in defaults", "success")
    else:  # "last"
        if key in states:
            apply_theme_state(s, states[key])
            flash(f"“{key}” restored to its last saved state", "success")
        else:
            # Never visited → start from defaults so no other theme's
            # overrides bleed in.
            reset_theme_state(s, key)
            flash(f"Theme set to “{key}”", "success")
    save_theme_states(s, states)
    db.session.commit()
    return redirect(_safe_referrer() or url_for("main.frontend_dashboard"))
