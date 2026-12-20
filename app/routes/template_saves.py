# SPDX-License-Identifier: AGPL-3.0-or-later
"""The save routes for each frontend list and detail template."""

from flask import flash, redirect, request, url_for

from ..models import CustomForm, db
from ..widths import WIDTH_MODES as _WIDTH_MODES
from .core import _get_site_setting, _safe_referrer, admin_required, bp
from .frontend_helpers import _dynbg_config_from_form


@bp.route("/frontend/events-list-template", methods=["POST"])
@admin_required
def frontend_events_list_template_save():
    """Persist the events-list template + container-width + page heading
    selections from the admin Templates page in one POST. Mirrors the
    meetings-list save endpoint exactly."""
    from ..frontend import EVENTS_LIST_TEMPLATES

    s = _get_site_setting()
    key = (request.form.get("frontend_events_list_template") or "").strip()
    if key in {t["key"] for t in EVENTS_LIST_TEMPLATES}:
        s.frontend_events_list_template = key
    width = (request.form.get("frontend_events_list_width_mode") or "").strip()
    if width in _WIDTH_MODES:
        s.frontend_events_list_width_mode = width
    if "frontend_events_list_max_width" in request.form:
        try:
            max_w = int(request.form.get("frontend_events_list_max_width") or 1160)
        except ValueError:
            max_w = 1160
        s.frontend_events_list_max_width = max(640, min(2400, max_w))
    if "frontend_events_list_padding_pct" in request.form:
        try:
            pad = int(request.form.get("frontend_events_list_padding_pct") or 5)
        except ValueError:
            pad = 5
        s.frontend_events_list_padding_pct = max(0, min(20, pad))
    if "frontend_events_list_heading" in request.form:
        heading = (request.form.get("frontend_events_list_heading") or "").strip()
        s.frontend_events_list_heading = heading[:200] or None
    if "frontend_events_list_subheading" in request.form:
        subheading = (request.form.get("frontend_events_list_subheading") or "").strip()
        s.frontend_events_list_subheading = subheading[:500] or None
    if "frontend_events_list_bg_dynamic_key" in request.form:
        from .. import dynbg as _dynbg

        s.frontend_events_list_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_events_list_bg_dynamic_key")
        )
        s.frontend_events_list_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_events_list_bg_dynbg_config_json"
        )
    db.session.commit()
    flash("Events list settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/announcements-list-template", methods=["POST"])
@admin_required
def frontend_announcements_list_template_save():
    """Persist the announcements-list template + container-width + page
    heading selections from the admin Templates page in one POST. Mirrors
    the events-list save endpoint exactly."""
    from ..frontend import ANNOUNCEMENTS_LIST_TEMPLATES

    s = _get_site_setting()
    key = (request.form.get("frontend_announcements_list_template") or "").strip()
    if key in {t["key"] for t in ANNOUNCEMENTS_LIST_TEMPLATES}:
        s.frontend_announcements_list_template = key
    width = (request.form.get("frontend_announcements_list_width_mode") or "").strip()
    if width in _WIDTH_MODES:
        s.frontend_announcements_list_width_mode = width
    if "frontend_announcements_list_max_width" in request.form:
        try:
            max_w = int(request.form.get("frontend_announcements_list_max_width") or 1160)
        except ValueError:
            max_w = 1160
        s.frontend_announcements_list_max_width = max(640, min(2400, max_w))
    if "frontend_announcements_list_padding_pct" in request.form:
        try:
            pad = int(request.form.get("frontend_announcements_list_padding_pct") or 5)
        except ValueError:
            pad = 5
        s.frontend_announcements_list_padding_pct = max(0, min(20, pad))
    if "frontend_announcements_list_heading" in request.form:
        heading = (request.form.get("frontend_announcements_list_heading") or "").strip()
        s.frontend_announcements_list_heading = heading[:200] or None
    if "frontend_announcements_list_subheading" in request.form:
        subheading = (request.form.get("frontend_announcements_list_subheading") or "").strip()
        s.frontend_announcements_list_subheading = subheading[:500] or None
    if "frontend_announcements_list_submit_url" in request.form:
        submit_url = (request.form.get("frontend_announcements_list_submit_url") or "").strip()
        s.frontend_announcements_list_submit_url = submit_url[:500] or None
    if "frontend_announcements_list_bg_dynamic_key" in request.form:
        from .. import dynbg as _dynbg

        s.frontend_announcements_list_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_announcements_list_bg_dynamic_key")
        )
        s.frontend_announcements_list_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_announcements_list_bg_dynbg_config_json"
        )
    db.session.commit()
    flash("Announcements list settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/archive-template", methods=["POST"])
@admin_required
def frontend_archive_template_save():
    """Persist the /archive layout, pagination strategy, initial page
    size, and per-page dynamic-background selection from the admin
    Templates page. The archive reuses the events-list width/padding
    settings; everything else lives on `frontend_archive_*` columns."""
    from ..frontend import ARCHIVE_TEMPLATES

    s = _get_site_setting()
    key = (request.form.get("frontend_archive_template") or "").strip()
    if key in {t["key"] for t in ARCHIVE_TEMPLATES}:
        s.frontend_archive_template = key
    mode = (request.form.get("frontend_archive_pagination_mode") or "").strip()
    if mode in ("infinite", "numbered"):
        s.frontend_archive_pagination_mode = mode
    if "frontend_archive_page_size" in request.form:
        try:
            size = int(request.form.get("frontend_archive_page_size") or 20)
        except ValueError:
            size = 20
        s.frontend_archive_page_size = max(1, min(200, size))
    if "frontend_archive_bg_dynamic_key" in request.form:
        from .. import dynbg as _dynbg

        s.frontend_archive_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_archive_bg_dynamic_key")
        )
        s.frontend_archive_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_archive_bg_dynbg_config_json"
        )
    db.session.commit()
    flash("Archive settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/stories-list-template", methods=["POST"])
@admin_required
def frontend_stories_list_template_save():
    """Persist the stories-list template + container-width + page heading
    selections from the admin Templates page in one POST. Mirrors the
    announcements-list save endpoint."""
    from ..frontend import STORIES_LIST_TEMPLATES

    s = _get_site_setting()
    key = (request.form.get("frontend_stories_list_template") or "").strip()
    if key in {t["key"] for t in STORIES_LIST_TEMPLATES}:
        s.frontend_stories_list_template = key
    width = (request.form.get("frontend_stories_list_width_mode") or "").strip()
    if width in _WIDTH_MODES:
        s.frontend_stories_list_width_mode = width
    if "frontend_stories_list_max_width" in request.form:
        try:
            max_w = int(request.form.get("frontend_stories_list_max_width") or 1160)
        except ValueError:
            max_w = 1160
        s.frontend_stories_list_max_width = max(640, min(2400, max_w))
    if "frontend_stories_list_padding_pct" in request.form:
        try:
            pad = int(request.form.get("frontend_stories_list_padding_pct") or 5)
        except ValueError:
            pad = 5
        s.frontend_stories_list_padding_pct = max(0, min(20, pad))
    if "frontend_stories_list_heading" in request.form:
        heading = (request.form.get("frontend_stories_list_heading") or "").strip()
        s.frontend_stories_list_heading = heading[:200] or None
    if "frontend_stories_list_subheading" in request.form:
        subheading = (request.form.get("frontend_stories_list_subheading") or "").strip()
        s.frontend_stories_list_subheading = subheading[:500] or None
    if "frontend_stories_list_submit_form" in request.form:
        # Identifier validation: registry key OR ``custom:<id>`` where
        # the id matches an existing CustomForm row. Anything else (an
        # operator-edited curl payload, a stale dropdown value pointing
        # at a deleted form) is normalised back to NULL so the renderer
        # hides the button cleanly.
        from ..forms_registry import form_by_key as _form_by_key

        raw = (request.form.get("frontend_stories_list_submit_form") or "").strip()
        valid = None
        if raw.startswith("custom:"):
            try:
                cf_id = int(raw.split(":", 1)[1])
                if CustomForm.query.get(cf_id):
                    valid = f"custom:{cf_id}"
            except (ValueError, IndexError):
                valid = None
        elif raw and _form_by_key(raw):
            valid = raw
        s.frontend_stories_list_submit_form = valid
    if "frontend_stories_list_submit_label" in request.form:
        label = (request.form.get("frontend_stories_list_submit_label") or "").strip()
        s.frontend_stories_list_submit_label = label[:100] or None
    if "frontend_stories_list_bg_dynamic_key" in request.form:
        from .. import dynbg as _dynbg

        s.frontend_stories_list_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_stories_list_bg_dynamic_key")
        )
        s.frontend_stories_list_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_stories_list_bg_dynbg_config_json"
        )
    db.session.commit()
    flash("Stories list settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/story-template", methods=["POST"])
@admin_required
def frontend_story_template_save():
    """Persist the per-story detail template selection."""
    from ..frontend import STORY_TEMPLATES

    s = _get_site_setting()
    key = (request.form.get("frontend_story_template") or "").strip()
    if key in {t["key"] for t in STORY_TEMPLATES}:
        s.frontend_story_template = key
    if "frontend_story_bg_dynamic_key" in request.form:
        from .. import dynbg as _dynbg

        s.frontend_story_bg_dynamic_key = _dynbg.normalize(request.form.get("frontend_story_bg_dynamic_key"))
        s.frontend_story_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_story_bg_dynbg_config_json"
        )
    db.session.commit()
    flash("Story template settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/blog-list-template", methods=["POST"])
@admin_required
def frontend_blog_list_template_save():
    """Persist the blog-list template + container width + page heading
    selections from the admin Templates page. Mirrors the announcements-
    list save endpoint."""
    from ..frontend import BLOG_LIST_TEMPLATES

    s = _get_site_setting()
    key = (request.form.get("frontend_blog_list_template") or "").strip()
    if key in {t["key"] for t in BLOG_LIST_TEMPLATES}:
        s.frontend_blog_list_template = key
    width = (request.form.get("frontend_blog_list_width_mode") or "").strip()
    if width in _WIDTH_MODES:
        s.frontend_blog_list_width_mode = width
    if "frontend_blog_list_max_width" in request.form:
        try:
            max_w = int(request.form.get("frontend_blog_list_max_width") or 1160)
        except ValueError:
            max_w = 1160
        s.frontend_blog_list_max_width = max(640, min(2400, max_w))
    if "frontend_blog_list_padding_pct" in request.form:
        try:
            pad = int(request.form.get("frontend_blog_list_padding_pct") or 5)
        except ValueError:
            pad = 5
        s.frontend_blog_list_padding_pct = max(0, min(20, pad))
    if "frontend_blog_list_heading" in request.form:
        heading = (request.form.get("frontend_blog_list_heading") or "").strip()
        s.frontend_blog_list_heading = heading[:200] or None
    if "frontend_blog_list_subheading" in request.form:
        subheading = (request.form.get("frontend_blog_list_subheading") or "").strip()
        s.frontend_blog_list_subheading = subheading[:500] or None
    if "frontend_blog_list_bg_dynamic_key" in request.form:
        from .. import dynbg as _dynbg

        s.frontend_blog_list_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_blog_list_bg_dynamic_key")
        )
        s.frontend_blog_list_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_blog_list_bg_dynbg_config_json"
        )
    db.session.commit()
    flash("Blog list settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/blog-post-template", methods=["POST"])
@admin_required
def frontend_blog_post_template_save():
    """Persist the per-blog-post detail template selection AND its
    container-width controls (same shape as the blog-list save)."""
    from ..frontend import BLOG_POST_TEMPLATES

    s = _get_site_setting()
    key = (request.form.get("frontend_blog_post_template") or "").strip()
    if key in {t["key"] for t in BLOG_POST_TEMPLATES}:
        s.frontend_blog_post_template = key
    width = (request.form.get("frontend_blog_post_width_mode") or "").strip()
    if width in _WIDTH_MODES:
        s.frontend_blog_post_width_mode = width
    if "frontend_blog_post_max_width" in request.form:
        try:
            max_w = int(request.form.get("frontend_blog_post_max_width") or 1160)
        except ValueError:
            max_w = 1160
        s.frontend_blog_post_max_width = max(640, min(2400, max_w))
    if "frontend_blog_post_padding_pct" in request.form:
        try:
            pad = int(request.form.get("frontend_blog_post_padding_pct") or 5)
        except ValueError:
            pad = 5
        s.frontend_blog_post_padding_pct = max(0, min(20, pad))
    if "frontend_blog_post_bg_dynamic_key" in request.form:
        from .. import dynbg as _dynbg

        s.frontend_blog_post_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_blog_post_bg_dynamic_key")
        )
        s.frontend_blog_post_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_blog_post_bg_dynbg_config_json"
        )
    db.session.commit()
    flash("Blog post template settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/meetings-list-template", methods=["POST"])
@admin_required
def frontend_meetings_list_template_save():
    from ..frontend import MEETINGS_LIST_TEMPLATES

    s = _get_site_setting()
    key = (request.form.get("frontend_meetings_list_template") or "").strip()
    if key in {t["key"] for t in MEETINGS_LIST_TEMPLATES}:
        s.frontend_meetings_list_template = key
    width = (request.form.get("frontend_meetings_list_width_mode") or "").strip()
    if width in _WIDTH_MODES:
        s.frontend_meetings_list_width_mode = width
    if "frontend_meetings_list_max_width" in request.form:
        try:
            max_w = int(request.form.get("frontend_meetings_list_max_width") or 1160)
        except ValueError:
            max_w = 1160
        s.frontend_meetings_list_max_width = max(640, min(2400, max_w))
    if "frontend_meetings_list_padding_pct" in request.form:
        try:
            pad = int(request.form.get("frontend_meetings_list_padding_pct") or 5)
        except ValueError:
            pad = 5
        s.frontend_meetings_list_padding_pct = max(0, min(20, pad))
    if "frontend_meetings_list_heading" in request.form:
        heading = (request.form.get("frontend_meetings_list_heading") or "").strip()
        s.frontend_meetings_list_heading = heading[:200] or None
    if "frontend_meetings_list_subheading" in request.form:
        subheading = (request.form.get("frontend_meetings_list_subheading") or "").strip()
        s.frontend_meetings_list_subheading = subheading[:500] or None
    # Pro Tips section — collect form fields into a JSON blob layered
    # over the defaults. Items default to the baked list when the admin
    # hasn't supplied a JSON override; we accept either a structured
    # JSON paste in `protips_items_json` or the form-array shape used
    # by the per-item editor (parsed via parse_faq with a custom
    # prefix). The empty / unparseable case stores NULL so the
    # frontend resolver falls back wholesale to defaults.
    import json as _json_pt
    import re as _re_pt

    _hex_re = _re_pt.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")

    def _hex_or_blank(v):
        v = (v or "").strip()
        return v if _hex_re.match(v) else ""

    # The layout grid posts to this route on its own, without the Pro
    # Tips or sidebar-link fields; only rewrite a section when its
    # marker says the post carries it, or a layout switch wipes both.
    if "protips_section" in request.form:
        pt_cfg = {
            "enabled": request.form.get("protips_enabled") == "1",
            "heading": (request.form.get("protips_heading") or "").strip()[:200],
            "subheading": (request.form.get("protips_subheading") or "").strip()[:500],
            "icon": (request.form.get("protips_icon") or "").strip()[:64],
            "icon_color": _hex_or_blank(request.form.get("protips_icon_color")),
        }
        # Per-item form-array editor — same shape as the homepage FAQ
        # parser, but with a `protip_item_*` prefix. Items keyed by the
        # `protip_item_present` markers so submission order = render order.
        pt_items = []
        for raw_idx in request.form.getlist("protip_item_present"):
            try:
                i = int(raw_idx)
            except (TypeError, ValueError):
                continue
            question = (request.form.get(f"protip_item_{i}_question") or "").strip()
            answer = (request.form.get(f"protip_item_{i}_answer") or "").strip()
            ic = (request.form.get(f"protip_item_{i}_icon") or "").strip()
            ic_size = (request.form.get(f"protip_item_{i}_icon_size") or "").strip()
            if not (question or answer):
                continue
            try:
                sz = int(ic_size) if ic_size else 0
            except (TypeError, ValueError):
                sz = 0
            size_out = str(sz) if 12 <= sz <= 200 else ""
            pt_items.append(
                {
                    "icon": ic[:64],
                    "icon_size": size_out,
                    "question": question[:300],
                    "answer": answer[:4000],
                }
            )
        # When the editor submits any rows, that's the canonical list.
        # An entirely empty submission (admin removed every row) saves an
        # empty list so the section hides via the items-empty gate. No
        # JSON-textarea fallback path — the GUI is the source of truth.
        if request.form.getlist("protip_item_present"):
            pt_cfg["items"] = pt_items
        s.frontend_meetings_list_protips_json = _json_pt.dumps(pt_cfg)

    if "sidebar_links_section" in request.form:
        # Sidebar custom-links editor — same form-array pattern as protips,
        # keyed off `sidebar_link_present` so admin row order = render
        # order. Empty rows (missing label OR url) are silently dropped;
        # an entirely empty submission saves an empty list so the section
        # auto-hides via the `if list_sidebar_links` gate in the partial.
        sidebar_links = []
        for raw_idx in request.form.getlist("sidebar_link_present"):
            try:
                i = int(raw_idx)
            except (TypeError, ValueError):
                continue
            label = (request.form.get(f"sidebar_link_{i}_label") or "").strip()
            url = (request.form.get(f"sidebar_link_{i}_url") or "").strip()
            if not (label and url):
                continue
            link_type = (request.form.get(f"sidebar_link_{i}_type") or "internal").strip().lower()
            if link_type not in ("internal", "external"):
                link_type = "internal"
            sidebar_links.append(
                {
                    "label": label[:200],
                    "url": url[:600],
                    "link_type": link_type,
                    "open_in_new_tab": request.form.get(f"sidebar_link_{i}_new_tab") == "1",
                }
            )
        s.frontend_meetings_list_sidebar_links_json = _json_pt.dumps(sidebar_links)

    if "frontend_meetings_list_bg_dynamic_key" in request.form:
        from .. import dynbg as _dynbg

        s.frontend_meetings_list_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_meetings_list_bg_dynamic_key")
        )
        s.frontend_meetings_list_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_meetings_list_bg_dynbg_config_json"
        )
    db.session.commit()
    flash("Meetings list settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/literature-library-template", methods=["POST"])
@admin_required
def frontend_literature_library_template_save():
    """Persist the Literature Library template selection. Today there's
    a single layout; the catalog gives the picker a place to land if
    a second one's added later. The bigger work — flipping individual
    libraries / items public — happens on each Library's own edit
    modal, not here."""
    from ..frontend import LITERATURE_LIBRARY_TEMPLATES

    s = _get_site_setting()
    key = (request.form.get("frontend_literature_library_template") or "").strip()
    if key in {t["key"] for t in LITERATURE_LIBRARY_TEMPLATES}:
        s.frontend_literature_library_template = key
    if "frontend_literature_library_bg_dynamic_key" in request.form:
        from .. import dynbg as _dynbg

        s.frontend_literature_library_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_literature_library_bg_dynamic_key")
        )
        s.frontend_literature_library_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_literature_library_bg_dynbg_config_json"
        )
    db.session.commit()
    flash("Literature Library settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/printlist-template", methods=["POST"])
@admin_required
def frontend_printlist_template_save():
    """Persist the Printlist subheading, website, and page size. The
    Printlist has a single layout today so there's no template radio —
    the form is purely the configuration fields."""
    s = _get_site_setting()
    sub = (request.form.get("frontend_printlist_subheading") or "").strip()
    s.frontend_printlist_subheading = sub[:500] or None
    web = (request.form.get("frontend_printlist_website") or "").strip()
    s.frontend_printlist_website = web[:200] or None
    size = (request.form.get("frontend_printlist_page_size") or "").strip().lower()
    if size in ("letter", "legal"):
        s.frontend_printlist_page_size = size
    if "frontend_printlist_bg_dynamic_key" in request.form:
        from .. import dynbg as _dynbg

        s.frontend_printlist_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_printlist_bg_dynamic_key")
        )
        s.frontend_printlist_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_printlist_bg_dynbg_config_json"
        )
    db.session.commit()
    flash("Printlist settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/site-index-template", methods=["POST"])
@admin_required
def frontend_site_index_template_save():
    """Persist Site Index settings — layout choice, page heading copy,
    sort mode, per-section visibility toggles, and dynbg key. Each
    block uses field-presence checks so the cards-only layout form
    and the broader settings form can both POST to this URL without
    clobbering each other's fields."""
    from ..frontend import SITE_INDEX_TEMPLATES

    s = _get_site_setting()
    if "frontend_site_index_template" in request.form:
        key = (request.form.get("frontend_site_index_template") or "").strip()
        if key in {t["key"] for t in SITE_INDEX_TEMPLATES}:
            s.frontend_site_index_template = key
    if "frontend_site_index_enabled_present" in request.form:
        s.frontend_site_index_enabled = request.form.get("frontend_site_index_enabled") == "1"
    if "frontend_site_index_heading" in request.form:
        h = (request.form.get("frontend_site_index_heading") or "").strip()
        s.frontend_site_index_heading = h[:200] or None
    if "frontend_site_index_subheading" in request.form:
        sub = (request.form.get("frontend_site_index_subheading") or "").strip()
        s.frontend_site_index_subheading = sub[:500] or None
    if "frontend_site_index_sort_mode" in request.form:
        sort = (request.form.get("frontend_site_index_sort_mode") or "").strip()
        if sort in ("grouped", "alpha"):
            s.frontend_site_index_sort_mode = sort
    # Per-section toggles. We only update when the form carries the
    # `<field>_present` marker so the cards-only POST doesn't blank
    # them all back to False (an unchecked checkbox just doesn't
    # appear in the form data).
    for col in (
        "show_pages",
        "show_meetings",
        "show_events",
        "show_announcements",
        "show_stories",
        "show_library",
    ):
        marker = f"frontend_site_index_{col}_present"
        if marker in request.form:
            on = request.form.get(f"frontend_site_index_{col}") == "1"
            setattr(s, f"frontend_site_index_{col}", on)
    if "frontend_site_index_bg_dynamic_key" in request.form:
        from .. import dynbg as _dynbg

        s.frontend_site_index_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_site_index_bg_dynamic_key")
        )
        s.frontend_site_index_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_site_index_bg_dynbg_config_json"
        )
    db.session.commit()
    flash("Site Index settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/fellowships-list-template", methods=["POST"])
@admin_required
def frontend_fellowships_list_template_save():
    """Persist the /fellowships layout choice, container width, page
    heading copy, default sort mode, enable toggle, and dynbg config
    from the admin Templates page. Field-presence checks let multiple
    forms (cards-only picker vs the broader settings panel) POST here
    without clobbering each other's columns."""
    from ..frontend import FELLOWSHIPS_LIST_TEMPLATES

    s = _get_site_setting()
    if "frontend_fellowships_list_template" in request.form:
        key = (request.form.get("frontend_fellowships_list_template") or "").strip()
        if key in {t["key"] for t in FELLOWSHIPS_LIST_TEMPLATES}:
            s.frontend_fellowships_list_template = key
    if "frontend_fellowships_enabled_present" in request.form:
        s.frontend_fellowships_enabled = request.form.get("frontend_fellowships_enabled") == "1"
    width = (request.form.get("frontend_fellowships_list_width_mode") or "").strip()
    if width in _WIDTH_MODES:
        s.frontend_fellowships_list_width_mode = width
    if "frontend_fellowships_list_max_width" in request.form:
        try:
            max_w = int(request.form.get("frontend_fellowships_list_max_width") or 1160)
        except ValueError:
            max_w = 1160
        s.frontend_fellowships_list_max_width = max(640, min(2400, max_w))
    if "frontend_fellowships_list_padding_pct" in request.form:
        try:
            pad = int(request.form.get("frontend_fellowships_list_padding_pct") or 5)
        except ValueError:
            pad = 5
        s.frontend_fellowships_list_padding_pct = max(0, min(20, pad))
    if "frontend_fellowships_list_heading" in request.form:
        heading = (request.form.get("frontend_fellowships_list_heading") or "").strip()
        s.frontend_fellowships_list_heading = heading[:200] or None
    if "frontend_fellowships_list_subheading" in request.form:
        subheading = (request.form.get("frontend_fellowships_list_subheading") or "").strip()
        s.frontend_fellowships_list_subheading = subheading[:500] or None
    if "frontend_fellowships_list_sort_mode" in request.form:
        sort = (request.form.get("frontend_fellowships_list_sort_mode") or "").strip()
        if sort in ("name-asc", "name-desc", "country-asc", "newest", "oldest"):
            s.frontend_fellowships_list_sort_mode = sort
    if "frontend_fellowships_list_bg_dynamic_key" in request.form:
        from .. import dynbg as _dynbg

        s.frontend_fellowships_list_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_fellowships_list_bg_dynamic_key")
        )
        s.frontend_fellowships_list_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_fellowships_list_bg_dynbg_config_json"
        )
    db.session.commit()
    flash("Fellowships list settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/submission-form-template", methods=["POST"])
@admin_required
def frontend_submission_form_template_save():
    """Persist the /submissionform layout choice, container width,
    and standalone dynbg config from the admin Templates page. Heading,
    subheading, intro copy, and form behaviour (allowed types, success
    message, submit label) are managed on Forms admin, not here — this
    endpoint only owns the appearance dimensions."""
    from ..frontend import SUBMISSION_FORM_TEMPLATES

    s = _get_site_setting()
    if "frontend_submission_form_template" in request.form:
        key = (request.form.get("frontend_submission_form_template") or "").strip()
        if key in {t["key"] for t in SUBMISSION_FORM_TEMPLATES}:
            s.frontend_submission_form_template = key
    width = (request.form.get("frontend_submission_form_width_mode") or "").strip()
    if width in _WIDTH_MODES:
        s.frontend_submission_form_width_mode = width
    if "frontend_submission_form_max_width" in request.form:
        try:
            max_w = int(request.form.get("frontend_submission_form_max_width") or 720)
        except ValueError:
            max_w = 720
        s.frontend_submission_form_max_width = max(480, min(2400, max_w))
    if "frontend_submission_form_padding_pct" in request.form:
        try:
            pad = int(request.form.get("frontend_submission_form_padding_pct") or 5)
        except ValueError:
            pad = 5
        s.frontend_submission_form_padding_pct = max(0, min(20, pad))
    if "frontend_submission_form_bg_dynamic_key" in request.form:
        from .. import dynbg as _dynbg

        s.frontend_submission_form_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_submission_form_bg_dynamic_key")
        )
        s.frontend_submission_form_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_submission_form_bg_dynbg_config_json"
        )
    db.session.commit()
    flash("Submission form layout saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/event-template", methods=["POST"])
@admin_required
def frontend_event_template_save():
    from ..frontend import EVENT_TEMPLATES

    s = _get_site_setting()
    key = (request.form.get("frontend_event_template") or "").strip()
    if key in {t["key"] for t in EVENT_TEMPLATES}:
        s.frontend_event_template = key
        db.session.commit()
        flash(f"Event template set to {key}", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))
