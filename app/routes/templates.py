# SPDX-License-Identifier: AGPL-3.0-or-later
"""The frontend templates screen and the generic template settings save."""

from flask import abort, flash, redirect, render_template, request, url_for

from ..models import CustomForm, db
from .core import _get_site_setting, _safe_referrer, admin_required, bp

_HOMEPAGE_BLOCK_CATALOG = [
    {
        "key": "hero",
        "name": "Hero",
        "icon": "panel-top",
        "desc": "Headline, subheading, and call-to-action buttons. Required as the first block on most layouts.",
    },
    {
        "key": "split",
        "name": "Two-panel row",
        "icon": "columns",
        "desc": "Full-width row with two side-by-side drop zones. Drag any other block into either panel.",
    },
    {
        "key": "quick_links",
        "name": "Quick links",
        "icon": "layout-grid",
        "desc": "Four navigation cards for the most-used destinations.",
    },
    {
        "key": "features",
        "name": "Features",
        "icon": "star",
        "desc": "Three-up feature columns with icons and short copy.",
    },
    {
        "key": "stats",
        "name": "Stats",
        "icon": "bar-chart",
        "desc": "Number-driven metrics row for credibility cues.",
    },
    {
        "key": "testimonials",
        "name": "Testimonials",
        "icon": "message-circle",
        "desc": "Member quotes — adds social proof.",
    },
    {
        "key": "cta",
        "name": "Call to action",
        "icon": "megaphone",
        "desc": "Bold full-width banner with primary + ghost buttons.",
    },
    {
        "key": "inclusion",
        "name": "Inclusion",
        "icon": "heart-handshake",
        "desc": "Statement of inclusion — heading, prose, optional welcome chips, and a call-to-action.",
    },
    {
        "key": "meetings",
        "name": "Meetings list",
        "icon": "calendar",
        "desc": "Live meetings preview pulled from the admin database. Filter + animation are configured under the meetings card.",
    },
    {
        "key": "events",
        "name": "Upcoming Events",
        "icon": "calendar",
        "desc": "Stacked rows for upcoming events from the Announcements & Events module. Past events drop off automatically.",
    },
    {
        "key": "about",
        "name": "About",
        "icon": "info",
        "desc": "About-the-fellowship copy with the three numbered pillars.",
    },
    {
        "key": "faq",
        "name": "FAQ",
        "icon": "help-circle",
        "desc": "Accordion list of common newcomer questions.",
    },
    {
        "key": "contact",
        "name": "Contact",
        "icon": "phone",
        "desc": "Contact-and-help section, optionally including the PIC card.",
    },
]


# ---------------------------------------------------------------------------
# Templates admin — single page that hosts pickers for every reusable
# entity-detail template (Meeting Detail, Event Detail, and any future
# content types). Different from layouts: a layout is a block sequence
# bound to a specific page slug, while a template here applies to every
# page rendered for a content type.
# ---------------------------------------------------------------------------
@bp.route("/frontend/templates")
@admin_required
def frontend_templates():
    """Page templates: an index of every generated public page, grouped
    by the part of the site it belongs to (page_templates.GROUPS), and a
    studio for the one chosen with ``?kind=``: Layout, Appearance and
    Page tabs beside a live preview of the real page."""
    from .. import frontend as _fe
    from .. import page_templates as PT
    from ..fonts import all_fonts

    s = _get_site_setting()
    defaults = {
        "meeting": "classic",
        "event": "classic",
        "meetings_list": "sidebar",
        "events_list": "cards",
        "announcements_list": "omni",
        "archive": "year-sidebar",
        "stories_list": "paper-stack",
        "story": "paper",
        "blog_list": "magazine",
        "blog_post": "modern",
        "literature_library": "classic",
        "site_index": "grouped",
        "fellowships_list": "sidebar",
        "submission_form": "classic",
    }

    def catalog(meta):
        cat = getattr(_fe, meta["catalog"]) if meta.get("catalog") else []
        return sorted(cat, key=lambda t: (t.get("name") or "").lower())

    def active_key(k, meta):
        if not meta.get("catalog"):
            return meta.get("fixed_key")
        return getattr(s, meta["field"], None) or defaults.get(k)

    rail = []
    for group, keys in PT.GROUPS:
        items = []
        for k in keys:
            meta = PT.KINDS[k]
            ak = active_key(k, meta)
            name = next((t["name"] for t in catalog(meta) if t["key"] == ak), None)
            off = bool(meta.get("module")) and not getattr(s, meta["module"], False)
            items.append({"key": k, "label": meta["label"], "layout": name, "off": off})
        rail.append((group, items))
    kind = request.args.get("kind")
    if not kind:
        from ..content_index import template_groups

        return render_template(
            "frontend_content_index.html", site=s, kind="template", groups=template_groups(rail)
        )
    first = next(it["key"] for _g, its in rail for it in its if not it["off"])
    if kind not in PT.KINDS:
        kind = first
    meta = PT.KINDS[kind]
    cat = catalog(meta)
    ak = active_key(kind, meta)
    layout = next((t for t in cat if t["key"] == ak), None)
    support = PT.appearance_support(kind, layout)
    layout_support = {t["key"]: sorted(PT.appearance_support(kind, t)) for t in cat}
    path = meta.get("path") or PT.sample_path(kind)
    from ..widths import site_container_max

    return render_template(
        "frontend_templates.html",
        site=s,
        rail=rail,
        kind=kind,
        meta=meta,
        catalog=cat,
        active_key=ak,
        layout=layout,
        settings=_fe.template_settings(s, kind, ak) if ak else {},
        support=support,
        layout_support=layout_support,
        unsupported=[v for k, v in PT.APPEARANCE_LABELS.items() if k not in support],
        appearance_labels=PT.APPEARANCE_LABELS,
        preview_path=path,
        site_px=site_container_max(s),
        meetings_list_protips=_fe.meetings_list_protips_resolved(s),
        meetings_list_sidebar_links=_fe.meetings_list_sidebar_links_resolved(s),
        form_picker_options=_form_picker_options(),
        font_options=all_fonts(),
        type_choices=_fe.TPL_TYPE_CHOICES,
    )


def _form_picker_options():
    """Combined list of every form an admin can link to from the public
    site. Used by the stories-list submit-CTA dropdown today; future
    surfaces (events list, etc.) can reuse the same shape."""
    from ..forms_registry import all_forms as _all_forms

    out = []
    for f in _all_forms():
        out.append(
            {
                "value": f["key"],
                "label": f["name"],
                "group": "Built-in",
            }
        )
    for cf in CustomForm.query.order_by(CustomForm.title).all():
        out.append(
            {
                "value": f"custom:{cf.id}",
                "label": cf.title + (" (disabled)" if not cf.enabled else ""),
                "group": "Custom",
            }
        )
    return out


# Every kind that frontend_template_settings_save accepts. Each must
# resolve a catalog (or a one-key sentinel like printlist_default) so
# the form's `key` URL segment can be validated. Keeping this in one
# place means adding a future section is a single edit.
_TEMPLATE_KINDS = (
    "meeting",
    "event",
    "story",
    "blog_post",
    "meetings_list",
    "events_list",
    "announcements_list",
    "archive",
    "stories_list",
    "blog_list",
    "literature_library",
    "printlist",
    "contact",
    "recovery_contacts",
    "site_index",
    "fellowships_list",
    "submission_form",
)


@bp.route("/frontend/template-settings/<kind>/<key>", methods=["POST"])
@admin_required
def frontend_template_settings_save(kind, key):
    """Persist per-template appearance overrides (background, font choices,
    size scales) into SiteSetting.frontend_template_settings_json. Empty or
    default values are stripped so the template falls through to the site's
    design tokens."""
    import json as _json
    import re as _re

    from ..fonts import font_by_key
    from ..frontend import (
        ANNOUNCEMENTS_LIST_TEMPLATES,
        ARCHIVE_TEMPLATES,
        BLOG_LIST_TEMPLATES,
        BLOG_POST_TEMPLATES,
        EVENT_TEMPLATES,
        EVENTS_LIST_TEMPLATES,
        FELLOWSHIPS_LIST_TEMPLATES,
        LITERATURE_LIBRARY_TEMPLATES,
        MEETING_TEMPLATES,
        MEETINGS_LIST_TEMPLATES,
        SITE_INDEX_TEMPLATES,
        STORIES_LIST_TEMPLATES,
        STORY_TEMPLATES,
        SUBMISSION_FORM_TEMPLATES,
    )

    if kind not in _TEMPLATE_KINDS:
        abort(404)
    # One-place dispatch: every kind resolves to either a catalog
    # of variants OR a one-key sentinel (printlist / contact have a
    # single rendering, but still get a customize panel for UI
    # uniformity, so they validate against a fixed 'default' or
    # 'split' key).
    catalog_map = {
        "meeting": MEETING_TEMPLATES,
        "event": EVENT_TEMPLATES,
        "story": STORY_TEMPLATES,
        "blog_post": BLOG_POST_TEMPLATES,
        "meetings_list": MEETINGS_LIST_TEMPLATES,
        "events_list": EVENTS_LIST_TEMPLATES,
        "announcements_list": ANNOUNCEMENTS_LIST_TEMPLATES,
        "archive": ARCHIVE_TEMPLATES,
        "stories_list": STORIES_LIST_TEMPLATES,
        "blog_list": BLOG_LIST_TEMPLATES,
        "literature_library": LITERATURE_LIBRARY_TEMPLATES,
        "site_index": SITE_INDEX_TEMPLATES,
        "fellowships_list": FELLOWSHIPS_LIST_TEMPLATES,
        "submission_form": SUBMISSION_FORM_TEMPLATES,
    }
    if kind in catalog_map:
        if key not in {t["key"] for t in catalog_map[kind]}:
            abort(404)
    elif kind == "printlist":
        if key != "default":
            abort(404)
    elif kind == "contact":
        if key != "split":
            abort(404)
    elif kind == "recovery_contacts":
        if key != "default":
            abort(404)
    s = _get_site_setting()
    raw = (s.frontend_template_settings_json or "").strip()
    try:
        data = _json.loads(raw) if raw else {}
        if not isinstance(data, dict):
            data = {}
    except (ValueError, TypeError):
        data = {}
    bucket = data.setdefault(kind, {})
    leaf = {}
    bg = (request.form.get("bg") or "").strip()
    if _re.match(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$", bg) and request.form.get("bg_enabled") == "1":
        leaf["bg"] = bg
        # Dark-mode behaviour for the override. 'same' is the implicit
        # default and is dropped from JSON to keep the leaf lean.
        bg_dm_mode = (request.form.get("bg_dark_mode") or "same").strip()
        if bg_dm_mode in ("auto", "manual"):
            leaf["bg_dark_mode"] = bg_dm_mode
        if bg_dm_mode == "manual":
            bg_dark = (request.form.get("bg_dark") or "").strip()
            if _re.match(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$", bg_dark):
                leaf["bg_dark"] = bg_dark
    # Per-template dynamic-background. Stored alongside the colour
    # override so a template can carry its own backdrop without
    # touching the site-wide hero / page settings. Coerced through
    # the catalog so a tampered POST can only land on a known key.
    from .. import dynbg as _dynbg

    dyn_key = _dynbg.normalize(request.form.get("bg_dynamic_key"))
    if dyn_key:
        leaf["bg_dynamic_key"] = dyn_key
    elif kind in ("contact", "recovery_contacts") and "bg_dynamic_key" in request.form:
        # These two pages default to the aurora-blobs backdrop when no key
        # is stored, so "no dynamic background" needs its own value.
        leaf["bg_dynamic_key"] = "none"
    # Overlay + custom-colour config — round-trips through the same
    # encode_config gate the per-surface columns use, so a tampered
    # POST can only land on known overlay keys / valid hex colours /
    # in-range noise knobs.
    # Per-preset knobs arrive as one JSON blob; parse defensively.
    import json as _json

    _knobs_raw = request.form.get("bg_dynbg_config_json__knobs")
    try:
        _knobs = _json.loads(_knobs_raw) if _knobs_raw else None
        if not isinstance(_knobs, dict):
            _knobs = None
    except (ValueError, TypeError):
        _knobs = None
    dynbg_cfg = _dynbg.encode_config(
        modes=request.form.get("bg_dynbg_config_json__modes"),
        randomize_positions=request.form.get("bg_dynbg_config_json__randomize_positions") == "1",
        animate=False if request.form.get("bg_dynbg_config_json__animate_off") == "1" else True,
        knobs=_knobs,
        preset_key=dyn_key,
    )
    # Per-mode block (colours / randomise / saturation / intensity /
    # texture for light AND dark). The template dict builders pass it
    # straight through to decode_config.
    if dynbg_cfg.get("modes"):
        leaf["bg_dynbg_modes"] = dynbg_cfg["modes"]
        # Legacy "any texture configured?" marker — the list templates
        # gate on `bg_dynamic_key or bg_dynbg_overlay` to decide whether
        # the per-template settings drive the surface, so keep it set
        # when either mode carries an overlay.
        _any_ov = next((m.get("overlay") for m in dynbg_cfg["modes"].values() if m.get("overlay")), None)
        if _any_ov:
            leaf["bg_dynbg_overlay"] = _any_ov
    if dynbg_cfg.get("animate") is False:
        leaf["bg_dynbg_animate"] = False
    if dynbg_cfg.get("knobs"):
        leaf["bg_dynbg_knobs"] = dynbg_cfg["knobs"]
    # Version stamp — the per-template leaves store their dynbg settings
    # as discrete keys rather than one JSON blob, so `encode_config`'s
    # own `v` has to be carried across by hand. Without it this surface
    # would keep resolving to the classic recipe (see dynbg.render_key)
    # even after an admin deliberately picked a current preset.
    if dyn_key:
        leaf["bg_dynbg_v"] = dynbg_cfg.get("v", _dynbg.CONFIG_VERSION)
    # Classic blog detail toggles for the right-side rail. Stored
    # only as explicit `False` so the JSON stays lean — missing keys
    # mean "show the widget" (the default). When the user unchecks
    # the box the form omits the field, so we record the False
    # state; checking it again drops the key back out.
    if kind == "blog_post" and key == "classic":
        if request.form.get("show_related_widget") != "1":
            leaf["show_related_widget"] = False
        if request.form.get("show_categories_widget") != "1":
            leaf["show_categories_widget"] = False
    # Per-card body preview — applies to the announcements list cards
    # (controls `Post.body` display) and the events list cards
    # (controls `Post.body` display, distinct from the always-shown
    # `Post.summary`). Two modes:
    #   • full      — render the entire body via markdown_block.
    #   • truncated — slice the raw body to `card_body_max_chars`
    #                 (clamped 50..2000) before rendering.
    # Both keys only persist when the admin actively chose them so a
    # missing-leaf surface still picks up the template-default render
    # path in the card partial.
    if kind in ("announcements_list", "events_list"):
        body_mode = (request.form.get("card_body_mode") or "").strip().lower()
        if body_mode in ("full", "truncated"):
            leaf["card_body_mode"] = body_mode
            if body_mode == "truncated":
                try:
                    chars = int(request.form.get("card_body_max_chars") or 200)
                except (TypeError, ValueError):
                    chars = 200
                leaf["card_body_max_chars"] = max(50, min(chars, 2000))
    for fkey in ("heading_font", "body_font"):
        v = (request.form.get(fkey) or "").strip()
        if v and font_by_key(v):
            leaf[fkey] = v
    from ..frontend import TPL_TYPE_CHOICES

    for tkey, (_var, choices) in TPL_TYPE_CHOICES.items():
        v = (request.form.get(tkey) or "").strip()
        if v in {c[0] for c in choices}:
            leaf[tkey] = v
    for skey in ("heading_size", "body_size"):
        # Each size has an accompanying "<key>_enabled" checkbox: skip when
        # absent so leaving "Use template default" off clears the override.
        if request.form.get(f"{skey}_enabled") != "1":
            continue
        try:
            v = float(request.form.get(skey) or "0")
            if 0.5 <= v <= 4.0:
                leaf[skey] = round(v, 1)
        except ValueError:
            pass
    if leaf:
        bucket[key] = leaf
    else:
        bucket.pop(key, None)
    if not bucket:
        data.pop(kind, None)
    s.frontend_template_settings_json = _json.dumps(data) if data else None
    db.session.commit()
    flash(f"{kind.capitalize()} template settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/meeting-template", methods=["POST"])
@admin_required
def frontend_meeting_template_save():
    from ..frontend import MEETING_TEMPLATES

    s = _get_site_setting()
    key = (request.form.get("frontend_meeting_template") or "").strip()
    if key in {t["key"] for t in MEETING_TEMPLATES}:
        s.frontend_meeting_template = key
        db.session.commit()
        flash(f"Meeting template set to {key}", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))
