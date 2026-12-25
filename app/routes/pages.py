# SPDX-License-Identifier: AGPL-3.0-or-later
"""Frontend pages: the list, creating, editing and the layout save, with
slugs and revisions."""

from flask import flash, redirect, render_template, request, session, url_for
from flask_login import current_user

from .. import page_look
from ..marathons import page_templates
from ..models import db
from .core import _get_site_setting, admin_required, bp
from .form_studio import _picker_pages
from .page_blocks import (
    _PAGE_BLOCK_CATALOG,
    _block_has_content,
    _instantiate_preset_entry,
    _page_active_layout,
    _page_is_customized,
    _page_layouts_for_picker,
    _slugify_page,
    _uuid_short,
)


@bp.route("/frontend/page-builder")
@admin_required
def frontend_builder_about():
    """What the "(alpha)" after the page builder's name means. Both websites
    have it in their menu."""
    from ..updates import SOURCE_URL

    return render_template("frontend_builder_about.html", issues_url=f"{SOURCE_URL}/issues")


@bp.route("/frontend/pages")
@admin_required
def frontend_pages():
    """Every page, the homepage first, as cards or a list; each opens the
    page editor, where the selector menu moves between pages."""
    from ..content_index import page_groups

    s = _get_site_setting()
    return render_template(
        "frontend_content_index.html",
        site=s,
        kind="page",
        groups=page_groups(s),
        page_layouts=_page_layouts_for_picker(),
    )


@bp.route("/frontend/pages/new")
@admin_required
def frontend_page_new():
    # Legacy URL — the New-page flow now lives in a modal on the
    # pages list. Anyone reaching this URL directly (bookmark or
    # stale link) is bounced back so they hit the modal.
    return redirect(url_for("main.frontend_pages"))


@bp.route("/frontend/pages/create", methods=["POST"])
@admin_required
def frontend_page_create():
    """Create a new page from the New-page modal: just a title +
    layout choice. Stamps the chosen layout's blocks (so the admin
    drops into a ready-shaped editor) and routes straight into the
    edit screen for the freshly-created row. The full block / page-
    settings editor lives there — this endpoint deliberately accepts
    only the minimum fields needed to mint the row."""
    import json as _json

    from ..models import Page

    title = (request.form.get("title") or "").strip()
    if not title:
        flash("Page title required", "danger")
        return redirect(url_for("main.frontend_pages"))
    raw_key = (request.form.get("layout_key") or "custom").strip() or "custom"
    layouts = _page_layouts_for_picker()
    valid_keys = {l.key for l in layouts} | {"custom"}
    if raw_key not in valid_keys:
        raw_key = "custom"

    # Stamp the chosen preset's blocks into untitled shell sections.
    # Mirrors `frontend_page_layout_save` (no preserved/orphan logic
    # since this is a fresh page). 'custom' starts blank so the admin
    # can drag freely in the editor.
    blocks_payload = "[]"
    if raw_key != "custom":
        chosen = next((l for l in layouts if l.key == raw_key), None)
        if chosen:
            try:
                preset = _json.loads(chosen.blocks_json or "[]") or []
            except (ValueError, TypeError):
                preset = []
            shell_sections = []
            for entry in preset:
                b = _instantiate_preset_entry(entry)
                if b:
                    shell_sections.append(
                        {
                            "id": _uuid_short(),
                            "title": "",
                            "blocks": [b],
                        }
                    )
            blocks_payload = _json.dumps(shell_sections or [])

    # Slug uniqueness — shared with the save + rename routes, so the
    # modal can't create a row that would later conflict with a public
    # frontend route.
    slug = _unique_page_slug(_slugify_page(title))

    # Initial publish state: the modal posts a `status` of draft / published
    # / private. Default to draft so the admin lands on the editor with the
    # page hidden until they explicitly publish.
    raw_status = (request.form.get("status") or "draft").strip().lower()
    if raw_status not in ("draft", "published", "private"):
        raw_status = "draft"
    is_published = raw_status in ("published", "private")
    is_private = raw_status == "private"
    page = Page(
        title=title,
        slug=slug,
        site_kind=_get_site_setting().site_kind,
        layout_key=raw_key,
        blocks_json=blocks_payload,
        template="standard",
        is_published=is_published,
        is_private=is_private,
    )
    if page.site_kind == "marathon":
        page_templates.fill(page, raw_key)
    db.session.add(page)
    db.session.commit()
    # A new page opens in the builder, where its blocks are made.
    return redirect(url_for("main.frontend_page_edit", page_id=page.id) + "#builder")


@bp.route("/frontend/pages/<int:page_id>/edit")
@admin_required
def frontend_page_edit(page_id):
    from ..builder.legacy import dump_sections
    from ..models import Page

    s = _get_site_setting()
    row = Page.query.get_or_404(page_id)
    layouts = _page_layouts_for_picker()
    # A published page's pending draft is what the screen shows, laid over
    # the row so the live values can't be changed by looking at it.
    page = page_look.draft_view(row)
    draft_active = bool(page_look.draft_values(row))
    active_layout = _page_active_layout(page, layouts)
    if row.id != s.current_homepage_id:
        session["fe_last_page"] = row.id
    # The content as a list of sections (app/builder/legacy.py): what the
    # MCP tools read and write; the builder writes its tree here instead.
    return render_template(
        "frontend_page_edit.html",
        site=s,
        page=page,
        look=page_look.form_values(page),
        look_ranges=page_look.RANGES,
        look_effects=[(e, e.capitalize()) for e in page_look.PARTICLE_EFFECTS],
        picker_groups=_picker_pages(row.id),
        blocks_json=dump_sections(page.blocks_json or "[]"),
        page_layouts=layouts,
        active_layout=active_layout,
        active_layout_key=(page.layout_key or "custom"),
        active_layout_customized=_page_is_customized(page, active_layout),
        page_block_catalog=_PAGE_BLOCK_CATALOG,
        draft_active=draft_active,
        draft_saved_at=row.draft_saved_at if draft_active else None,
    )


@bp.route("/frontend/pages/<int:page_id>/layout", methods=["POST"])
@admin_required
def frontend_page_layout_save(page_id):
    """Apply a layout preset (or the 'custom' sentinel) to a page.
    Selecting a preset overwrites the page's blocks_json with fresh
    blank instances of the layout's block types, dropping the admin
    into a pre-shaped editor; selecting 'custom' just records the key
    without touching content."""
    import json as _json

    from ..models import Page

    page = Page.query.get_or_404(page_id)
    raw_key = (request.form.get("layout_key") or "").strip()
    if not raw_key:
        flash("Layout key required", "danger")
        return redirect(url_for("main.frontend_page_edit", page_id=page.id))
    layouts = _page_layouts_for_picker()
    valid_keys = {l.key for l in layouts} | {"custom"}
    if raw_key not in valid_keys:
        flash(f"Unknown page layout '{raw_key}'", "danger")
        return redirect(url_for("main.frontend_page_edit", page_id=page.id))
    if _get_site_setting().is_marathon:
        return _apply_marathon_template(page, raw_key)
    page.layout_key = raw_key
    if raw_key != "custom":
        # Apply preset, idempotently AND non-destructively:
        #   • Each top-level layout entry stamps as its OWN untitled
        #     section in the page (so a layout `[split, container]`
        #     produces two sections — a 2-column hero and a single-
        #     column block area). `split` entries expand into a real
        #     2-column container at stamp time.
        #   • TITLED sections are always preserved verbatim (admin's
        #     own content like "Chat Conduct Policy").
        #   • UNTITLED sections (structural shells) get replaced —
        #     but blocks they contained are NOT lost. Existing leaf
        #     blocks (anything that isn't a container itself, plus
        #     containers that already hold meaningful content) get
        #     swept into an "orphan bin" section (`_orphans=true`,
        #     unrendered on the public side) so the admin can drag
        #     them back into the new layout from the editor's
        #     Unplaced-blocks card. Re-applying the same layout is
        #     still idempotent because untitled-shell stamping yields
        #     the same shape, and orphan content is the admin's
        #     prior edits — those stay in the bin until placed.
        chosen = next((l for l in layouts if l.key == raw_key), None)
        if chosen:
            try:
                preset = _json.loads(chosen.blocks_json or "[]") or []
            except (ValueError, TypeError):
                preset = []
            shell_sections = []
            for entry in preset:
                b = _instantiate_preset_entry(entry)
                if b:
                    shell_sections.append(
                        {
                            "id": _uuid_short(),
                            "title": "",
                            "blocks": [b],
                        }
                    )
            # A published page's draft (when it has one) is what the
            # editor shows, so the layout is applied to that.
            _draft = None
            if page.draft_json:
                try:
                    _draft = _json.loads(page.draft_json)
                except (ValueError, TypeError):
                    _draft = None
            _base = (_draft or {}).get("blocks_json") or page.blocks_json or "[]"
            # Either shape: a tree from the builder reads as its sections
            # (builder elements included) and goes back as a list.
            from ..builder.legacy import sections_of

            existing_sections = sections_of(_base)
            existing_sections = [s for s in existing_sections if isinstance(s, dict)]
            preserved_titled = [
                s for s in existing_sections if (s.get("title") or "").strip() and not s.get("_orphans")
            ]
            # Existing orphan bin survives across layout switches — its
            # blocks get merged into the new bin alongside whatever the
            # CURRENT untitled-shell sections held that's worth saving.
            existing_orphans = []
            for s in existing_sections:
                if s.get("_orphans"):
                    existing_orphans.extend(s.get("blocks") or [])
            displaced = []
            for s in existing_sections:
                if s.get("_orphans"):
                    continue
                if (s.get("title") or "").strip():
                    continue
                # This was an untitled (structural) section — collect
                # its leaf blocks for the orphan bin. Containers that
                # are essentially-empty placeholders (no children, no
                # text content) are dropped silently; everything else
                # comes along.
                for b in s.get("blocks") or []:
                    if _block_has_content(b):
                        displaced.append(b)
            orphan_blocks = existing_orphans + displaced
            new_sections = list(shell_sections) + preserved_titled
            if orphan_blocks:
                new_sections.append(
                    {
                        "id": _uuid_short(),
                        "title": "Unplaced blocks",
                        "_orphans": True,
                        "blocks": orphan_blocks,
                    }
                )
            if not new_sections:
                new_sections = [{"id": _uuid_short(), "title": "", "blocks": []}]
            if page.is_published:
                # Staged, like any other edit to a published page: the
                # live page changes when the draft is published.
                from datetime import datetime as _dt_now

                _draft = _draft or {}
                _draft["blocks_json"] = _json.dumps(new_sections)
                page.draft_json = _json.dumps(_draft)
                page.draft_saved_at = _dt_now.utcnow()
                _record_page_revision(page, "draft", _draft)
                db.session.commit()
                flash(
                    f"Layout “{raw_key}” applied to the draft. The live page changes when you publish.",
                    "success",
                )
                return redirect(url_for("main.frontend_page_edit", page_id=page.id))
            page.blocks_json = _json.dumps(new_sections)
    db.session.commit()
    flash(f"Layout “{raw_key}” applied", "success")
    return redirect(url_for("main.frontend_page_edit", page_id=page.id))


def _apply_marathon_template(page, key):
    """Replace a Marathon website page with a template. What it held goes
    to its history first, from where it can be put back."""
    import json as _json
    from datetime import datetime as _dt

    if key != "custom":
        before = _page_snapshot_from_row(page)
        before.update(_json.loads(page.draft_json) if page.draft_json else {})
        _record_page_revision(page, "draft", before)
        if page.is_published:
            draft = {**before, **page_templates.LOOK, "layout_key": key}
            draft["blocks_json"] = page_templates.tree_json(page_templates.BY_KEY[key], page.title)
            page.draft_json, page.draft_saved_at = _json.dumps(draft), _dt.utcnow()
        else:
            page_templates.fill(page, key)
    page.layout_key = key
    db.session.commit()
    staged = (
        " to the draft. The live page changes when you publish"
        if page.is_published and key != "custom"
        else ""
    )
    flash(f"Layout applied{staged}. The earlier content is in the page's history.", "success")
    return redirect(url_for("main.frontend_page_edit", page_id=page.id))


# Slugs that would collide with existing public frontend routes. The
# catch-all `/<slug>` page route must never shadow these, so every path
# that mints or changes a Page.slug resolves through
# `_unique_page_slug` below.
_RESERVED_PAGE_SLUGS = {
    "meetings",
    "meeting",
    "hyperlist",
    "submissionform",
    "printlist",
    "library",
    "events",
    "archive",
    "announcements",
    "announcement",
    "event",
    "api",
    "tspro",
    "static",
    "uploads",
    "pub",
    "site-branding",
    "request-access",
    "contact",
    "siteindex",
}
# Also taken on the Marathon website (app/marathons/views.py).
_RESERVED_MARATHON_SLUGS = {"marathons", "calendar", "fellowships", "account"}


def _unique_page_slug(slug, exclude_id=None):
    """Resolve ``slug`` to one that's free across pages and not reserved,
    suffix-bumping (``-2``, ``-3``…) until it lands. ``exclude_id`` skips
    a page's own row so re-saving an unchanged slug doesn't bump it.

    Autoflush is disabled for the probe: callers may hold a Page in the
    session whose NOT NULL columns aren't populated yet, and a premature
    flush would crash on them.
    """
    from ..models import Page

    reserved = _RESERVED_PAGE_SLUGS
    if _get_site_setting().is_marathon:
        reserved = reserved | _RESERVED_MARATHON_SLUGS
    base = slug
    n = 2
    with db.session.no_autoflush:
        while True:
            clash = Page.query.filter(Page.slug == slug, Page.id != (exclude_id or -1)).first()
            if not clash and slug not in reserved:
                return slug
            slug = f"{base}-{n}"
            n += 1


PAGE_BG_EXTS = {"png", "jpg", "jpeg", "webp", "gif", "svg"}


# Columns captured in a PageRevision snapshot. Listed explicitly so a
# future Page schema change doesn't accidentally start capturing
# server-internal fields (`id`, `created_at`, `updated_at`, the draft
# columns themselves). Restore walks this list and `setattr`s each key
# present in the saved snapshot back onto the page, so adding a column
# here is the only step needed to extend revision coverage to new
# fields.
_PAGE_SNAPSHOT_FIELDS = (
    "title",
    "slug",
    "template",
    "is_published",
    "is_private",
    "blocks_json",
    "bg_mode",
    "bg_tile_scale",
    "bg_dynamic_key",
    "bg_dynbg_config_json",
    "bg_color",
    "bg_color_dark",
    "bg_color_dark_mode",
    "bg_image_filename",
    *page_look.PARTICLE_FIELDS,
    "width_mode",
    "max_width",
    "full_padding_pct",
    "pad_top",
    "pad_bottom",
    "pad_x",
    "section_gap",
    "block_margin_y",
    "heading_color",
    "subheading_color",
    "heading_font",
    "subheading_font",
    "heading_align",
    "og_title",
    "og_description",
    "og_image_filename",
    "layout_key",
)


def _page_snapshot_from_row(page):
    """Build a snapshot dict from a Page row's current column values.
    Used by the publish branch of `frontend_page_save` to record what
    was just written to the live row. Mirrors the shape `draft_json`
    uses so `restore` can deserialise it into the draft slot."""
    return {f: getattr(page, f, None) for f in _PAGE_SNAPSHOT_FIELDS}


def _record_page_revision(page, action, snapshot):
    """Append a PageRevision row for this save and trim history past
    the per-page cap. Called at the bottom of both the draft branch
    and the publish branch of `frontend_page_save`. Trim keeps the
    most recent `_PAGE_REVISION_LIMIT` entries; older rows are deleted
    in the same transaction so history doesn't grow without bound on a
    page edited many times a day."""
    import json as _json

    from ..models import PageRevision

    rev = PageRevision(
        page_id=page.id,
        action=action,
        snapshot_json=_json.dumps(snapshot),
        created_by_id=(current_user.id if current_user.is_authenticated else None),
    )
    db.session.add(rev)
    # Trim — drop everything past the cap. Subquery picks the ids to
    # delete in one round-trip so we don't load all rows into memory.
    # The newly-added `rev` hasn't been flushed yet, so it can't be
    # selected here; that's fine because the new row never lands in
    # the "older than cap" bucket on the same insert.
    overflow = (
        PageRevision.query.filter_by(page_id=page.id)
        .order_by(PageRevision.created_at.desc())
        .offset(_PAGE_REVISION_LIMIT)
        .all()
    )
    for r in overflow:
        db.session.delete(r)


_PAGE_REVISION_LIMIT = 50
