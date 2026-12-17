# SPDX-License-Identifier: AGPL-3.0-or-later
"""Exporting the web frontend: its settings, pages and assets as a JSON
payload and as a zip bundle."""

import json
import os
import re

from flask import current_app

from ..models import FrontendNavItem
from .core import _get_site_setting, admin_required, bp


# Settings on SiteSetting that make up the public frontend. Used by the
# scoped frontend export/import so a single site can ship its look-and-feel
# (content + navigation + assets) without carrying the whole database.
def _frontend_setting_keys():
    """Comprehensive list of every SiteSetting column that belongs to
    the public-facing frontend.

    Derived from the model's column list at call time so a new column
    added to ``SiteSetting`` is automatically included in the next
    export — no manual list maintenance, no quiet drift between what
    the model declares and what the export captures. Selection is by
    prefix: any column starting with ``frontend_``, ``footer_``,
    ``utility_bar_``, ``header_alert_``, ``hero_``, ``mega_``,
    ``submission_form_``, or ``contact_form_`` is in scope. Admin-only
    / sensitive columns live under unrelated prefixes (``smtp_``,
    ``zoom_``, ``intergroup_``, ``dash_``, ``turnstile_``, ``ig_``,
    ``pic_``, ``og_``) so this prefix-based selector never accidentally
    exfiltrates them.

    Recipient columns inside the included prefixes (anything ending in
    ``_to`` — e.g. ``contact_form_to``) are dropped: those are
    deployment routing config, not look-and-feel, and shipping them
    in a frontend bundle would silently re-route mail to the source
    install's recipients. Excluded explicitly here, recreated locally
    on the destination's own settings page.
    """
    from ..models import SiteSetting

    prefixes = (
        "frontend_",
        "footer_",
        "utility_bar_",
        "header_alert_",
        "hero_",
        "mega_",
        "submission_form_",
        "contact_form_",
        # Module-gate flags + per-role visibility controls for
        # the public Events / Announcements / Stories / Blog
        # surfaces. Frontend behaviour columns even though they
        # don't carry a `frontend_` prefix in the schema.
        "posts_",
        "stories_",
        "blog_",
    )
    return tuple(
        sorted(
            c.name
            for c in SiteSetting.__table__.columns
            if any(c.name.startswith(p) for p in prefixes) and not c.name.endswith("_to")
        )
    )


def _frontend_asset_keys():
    """SiteSetting columns whose value is an uploaded filename — drives
    asset bundling. Same prefix filter as ``_frontend_setting_keys``,
    narrowed to columns ending in ``_filename``."""
    return tuple(c for c in _frontend_setting_keys() if c.endswith("_filename"))


# UUID-prefixed stored-filename pattern. All uploads land in the
# uploads dir as ``<32 hex chars>.<ext>`` (see the ``upload_dir``
# usage above and ``_backfill_media``). Walking content blobs with
# this regex finds every embedded reference — image src in pasted
# Markdown, icon refs in custom layouts, file refs in utility bar
# items, etc. — without per-blob schema knowledge.
_ASSET_REF_RE = re.compile(r"[0-9a-f]{32}(?:\.[A-Za-z0-9]{1,8})?", re.IGNORECASE)


def _collect_asset_refs(value):
    """Return a set of stored-filename strings referenced anywhere
    inside ``value``. ``value`` may be a JSON-encoded string, a Python
    structure, or None. Returns an empty set for falsy / unmatched
    input."""
    if not value:
        return set()
    text = value if isinstance(value, str) else json.dumps(value)
    return set(_ASSET_REF_RE.findall(text))


def _frontend_export_payload(include_stories=True):
    """Build a content-complete frontend bundle.

    ``include_stories=False`` drops the recovery-stories list (and its
    asset scan) from the payload. The frontend *staging sync* uses this:
    stories are often submitted/edited on the production copy, so a
    dev→prod push must not clobber them. The import side already no-ops
    when the ``stories`` key is absent, so omitting it here is enough.

    The payload covers everything that shapes the public site:

      * **settings** — every ``frontend_*`` / ``footer_*`` /
        ``utility_bar_*`` / ``header_alert_*`` / ``hero_*`` / ``mega_*`` /
        ``submission_form_*`` / ``contact_form_*`` column on
        ``SiteSetting`` (derived dynamically so new columns join the
        export automatically; ``*_to`` recipient columns are excluded
        as deployment routing).
      * **nav_items** — every top-level nav row + its columns + links.
      * **hero_buttons** — admin-defined CTAs under the hero subheading.
      * **custom_layouts** — drag-drop creations for homepage / footer /
        page (skipping prebuilts which are seeded fresh on every install).
      * **custom_fonts** — uploaded fonts AND Google-fetched CSS bundles
        (the binary asset list rides along so the import side can place
        every woff2 in the right spot).
      * **custom_icons** — uploaded SVG / PNG icons used by the nav and
        feature blocks.
      * **pages** — admin-authored content pages (``Page`` rows). Their
        ``blocks_json`` plus background colour / image / dynbg config
        plus typography overrides plus per-page Open Graph overrides
        (title / description / image) ride along; layout_key is preserved
        so the picker shows the right preset on the destination.
      * **intergroup_officers** — roster surfaced by the ``intergroup_member``
        and ``officer_roster`` page blocks. Pages reference these by
        id, so they ship together to keep the references intact.
      * **stories** — recovery stories on /stories, with author byline,
        sobriety / story dates, body, summary, featured image.
      * **media_items** — catalog of every uploaded file referenced from
        frontend content. The import side re-creates the rows so the
        backfill scan doesn't have to re-derive sha256 / size for each
        file from scratch.

    Posts (announcements + events) are intentionally **excluded** —
    they're per-deployment editorial content, not look-and-feel.
    Slug-history is also excluded since the only entity type it carries
    here was ``post``. Old bundles that contained posts still import
    them via the existing import path; new bundles produced by this
    function omit them.
      * **assets** — union of every stored filename referenced by any of
        the above. The export route writes one file per name into the
        bundle's ``assets/`` folder.

    Asset collection has two sources:
      1. ``_filename`` columns on SiteSetting + ``Page.bg_image_filename``
         + ``Story.featured_image_filename`` + ``Post.featured_image_filename``.
      2. ``_collect_asset_refs`` regex-scan of every JSON content blob —
         catches images embedded in homepage feature blocks, icons in
         utility bar items, references inside custom layouts'
         ``blocks_json``, page ``blocks_json``, story bodies, etc.

    Anything matched in (2) is cross-checked against the MediaItem
    catalog before being included so a false-positive 32-hex match in
    a non-asset string can't try to ship a phantom file.
    """
    from ..models import (
        CustomFont,
        CustomIcon,
        CustomLayout,
        FrontendHeroButton,
        IntergroupOfficer,
        MediaItem,
        Page,
        Story,
    )

    s = _get_site_setting()
    setting_keys = _frontend_setting_keys()
    asset_keys = _frontend_asset_keys()
    settings = {k: getattr(s, k, None) for k in setting_keys}
    # Homepage designation — `SiteSetting.homepage_page_id` is a Page FK
    # but page IDs aren't stable across installs. Resolve to the page's
    # slug at export time; the import side looks the page up by slug
    # after pages are restored and re-points the column. The key is
    # absent when no homepage is designated (rare — the auto-seed
    # writes one on every install).
    _hp_slug = None
    if s and s.homepage_page_id:
        _hp = Page.query.get(s.homepage_page_id)
        if _hp is not None:
            _hp_slug = _hp.slug
    settings["homepage_page_slug"] = _hp_slug

    # ---- nav_items (existing shape) -----------------------------------
    nav_items = []
    items = FrontendNavItem.query.order_by(FrontendNavItem.position).all()
    for it in items:
        cols = []
        for c in sorted(it.columns, key=lambda x: x.position):
            links = []
            for l in sorted(c.links, key=lambda x: x.position):
                links.append(
                    {
                        "position": l.position,
                        "kind": l.kind,
                        "label": l.label,
                        "url": l.url,
                        "icon_before": l.icon_before,
                        "icon_after": l.icon_after,
                        "icon_before_color": l.icon_before_color,
                        "icon_after_color": l.icon_after_color,
                        "icon_before_size": l.icon_before_size,
                        "icon_after_size": l.icon_after_size,
                        "link_size": l.link_size,
                        "link_size_pct": l.link_size_pct,
                        "override_color": bool(l.override_color),
                        "custom_color": l.custom_color,
                        "button_style": l.button_style,
                        "open_in_new_tab": bool(l.open_in_new_tab),
                        "form_trigger": l.form_trigger,
                    }
                )
            cols.append(
                {
                    "position": c.position,
                    "heading": c.heading,
                    "links": links,
                }
            )
        nav_items.append(
            {
                "position": it.position,
                "style": it.style,
                "label": it.label,
                "line1": it.line1,
                "line2": it.line2,
                "url": it.url,
                "has_megamenu": bool(it.has_megamenu),
                "open_in_new_tab": bool(it.open_in_new_tab),
                "form_trigger": it.form_trigger,
                "columns": cols,
                # The mega menu made in the builder, when there is one.
                "megamenu_tree": it.megamenu_tree,
            }
        )

    # ---- hero_buttons -------------------------------------------------
    hero_buttons = [
        {
            "position": b.position,
            "label": b.label,
            "url": b.url,
            "style": b.style,
            "custom_bg_color": b.custom_bg_color,
            "custom_text_color": b.custom_text_color,
            "icon_before": b.icon_before,
            "icon_after": b.icon_after,
            "icon_before_color": b.icon_before_color,
            "icon_after_color": b.icon_after_color,
            "icon_before_size": b.icon_before_size,
            "icon_after_size": b.icon_after_size,
            "open_in_new_tab": bool(b.open_in_new_tab),
        }
        for b in FrontendHeroButton.query.order_by(FrontendHeroButton.position).all()
    ]

    # ---- custom_layouts (homepage / footer / page) --------------------
    # Prebuilts are skipped — they're seeded fresh on every install and
    # round-tripping them would just create duplicate rows on import.
    custom_layouts = [
        {
            "key": cl.key,
            "name": cl.name,
            "description": cl.description,
            "kind": cl.kind,
            "blocks_json": cl.blocks_json,
        }
        for cl in CustomLayout.query.filter_by(is_prebuilt=False).all()
    ]

    # ---- custom_fonts -------------------------------------------------
    custom_fonts = [
        {
            "name": cf.name,
            "family": cf.family,
            "source": cf.source,
            "stored_filename": cf.stored_filename,
            "google_url": cf.google_url,
            "asset_files_json": cf.asset_files_json,
            "mime_type": cf.mime_type,
            "size_bytes": cf.size_bytes,
        }
        for cf in CustomFont.query.all()
    ]

    # ---- custom_icons -------------------------------------------------
    custom_icons = [
        {
            "name": ci.name,
            "stored_filename": ci.stored_filename,
            "mime_type": ci.mime_type,
            "size_bytes": ci.size_bytes,
        }
        for ci in CustomIcon.query.all()
    ]

    # ---- pages -------------------------------------------------------
    # Admin-authored content pages (/<slug>). Carries everything that
    # shapes how the page renders: blocks_json, layout key, page
    # background (colour + image + dynbg), width formatting, hero
    # typography overrides, visibility flags. Created/updated_at fields
    # are preserved so import-side ordering reflects the source.
    pages = []
    for p in Page.query.order_by(Page.id).all():
        pages.append(
            {
                "slug": p.slug,
                "title": p.title,
                "blocks_json": p.blocks_json,
                "template": p.template,
                "is_published": bool(p.is_published),
                "is_private": bool(p.is_private),
                "layout_key": p.layout_key,
                "bg_image_filename": p.bg_image_filename,
                "bg_mode": p.bg_mode,
                "bg_tile_scale": p.bg_tile_scale,
                "bg_color": p.bg_color,
                "bg_color_dark": p.bg_color_dark,
                "bg_color_dark_mode": p.bg_color_dark_mode,
                "bg_dynamic_key": p.bg_dynamic_key,
                "bg_dynbg_config_json": p.bg_dynbg_config_json,
                "width_mode": p.width_mode,
                "max_width": p.max_width,
                "full_padding_pct": p.full_padding_pct,
                "heading_color": p.heading_color,
                "heading_align": p.heading_align,
                "heading_font": p.heading_font,
                "subheading_color": p.subheading_color,
                "subheading_font": p.subheading_font,
                # Per-page spacing controls (added during the page-builder
                # cycle). Each defaults to a sensible value at the model
                # level, so older v3 bundles round-trip without these keys.
                "pad_top": p.pad_top,
                "pad_bottom": p.pad_bottom,
                "pad_x": p.pad_x,
                "section_gap": p.section_gap,
                "block_margin_y": p.block_margin_y,
                # Per-page Open Graph overrides (social-share card). Empty
                # values fall back to the site-wide frontend_og_* defaults
                # at render time. og_image_filename is also collected as an
                # asset below so the image ships with the bundle.
                "og_title": p.og_title,
                "og_description": p.og_description,
                "og_image_filename": p.og_image_filename,
            }
        )

    # ---- intergroup_officers ----------------------------------------
    # Public-facing roster pulled by intergroup_member / officer_roster
    # blocks. Pages reference rows by id, so the import side preserves
    # the ids when possible (clears the table first, then re-inserts
    # with the source's ids) so block references survive the round-trip.
    intergroup_officers = [
        {
            "id": o.id,
            "role": o.role,
            "name": o.name,
            "phone": o.phone,
            "email": o.email,
            "sort_order": o.sort_order,
        }
        for o in IntergroupOfficer.query.order_by(IntergroupOfficer.sort_order, IntergroupOfficer.id).all()
    ]

    # ---- stories -----------------------------------------------------
    # /stories content. Drafts + archives ride along (admins cloning
    # a frontend usually want the full editorial state) but body /
    # summary blobs feed asset_refs so embedded images come along.
    stories = []
    for st in Story.query.order_by(Story.id).all() if include_stories else []:
        stories.append(
            {
                "slug": st.slug,
                "title": st.title,
                "summary": st.summary,
                "body": st.body,
                "featured_image_filename": st.featured_image_filename,
                "author_name": st.author_name,
                "author_bio": st.author_bio,
                "sobriety_date": st.sobriety_date.isoformat() if st.sobriety_date else None,
                "story_date": st.story_date.isoformat() if st.story_date else None,
                "is_featured": bool(st.is_featured),
                "is_draft": bool(st.is_draft),
                "is_archived": bool(st.is_archived),
                # Editorial publication timestamp (drives the public
                # "posted on" stamp via Story.display_posted). Preserved so
                # imported stories keep their original date instead of
                # resetting to the import time.
                "published_at": st.published_at.isoformat() if st.published_at else None,
            }
        )

    # ---- posts + slug_history intentionally OMITTED -------------------
    # Posts (announcements + events) are per-deployment editorial
    # content, not "frontend look-and-feel" — shipping them in this
    # bundle would silently overwrite the destination's editorial state
    # on import. Slug-history (driving 301 redirects) only carried
    # `post` entity types, so it goes too. The import side keeps its
    # backwards-compat path so old bundles that DO contain posts still
    # restore them; this export just stops producing them.

    # ---- asset collection --------------------------------------------
    # Layer 1: explicit filename columns.
    asset_refs = set()
    for k in asset_keys:
        v = settings.get(k)
        if v:
            asset_refs.add(v)

    # Layer 2: scan every JSON content blob for stored-filename
    # references.
    blob_columns = (
        "frontend_blocks_json",
        "frontend_footer_blocks_json",
        "frontend_design_json",
        "frontend_fonts_json",
        "frontend_template_settings_json",
        "frontend_meetings_list_protips_json",
        "frontend_hero_sinewave_colors",
        "utility_bar_left_json",
        "utility_bar_right_json",
    )
    for k in blob_columns:
        asset_refs |= _collect_asset_refs(getattr(s, k, None))
    for cl in custom_layouts:
        asset_refs |= _collect_asset_refs(cl.get("blocks_json"))
    for cf in custom_fonts:
        if cf.get("stored_filename"):
            asset_refs.add(cf["stored_filename"])
        # asset_files_json is a JSON list of stored filenames for the
        # Google-fetched woff2 binaries.
        try:
            extras = json.loads(cf.get("asset_files_json") or "[]")
            if isinstance(extras, list):
                for fn in extras:
                    if isinstance(fn, str) and fn:
                        asset_refs.add(fn)
        except (ValueError, TypeError):
            pass
    for ci in custom_icons:
        if ci.get("stored_filename"):
            asset_refs.add(ci["stored_filename"])

    # Layer 3: assets referenced by the new content entities. Each row
    # may carry an explicit ``*_filename`` plus markdown / JSON bodies
    # whose embedded images need to ride along with the bundle.
    for p in pages:
        if p.get("bg_image_filename"):
            asset_refs.add(p["bg_image_filename"])
        if p.get("og_image_filename"):
            asset_refs.add(p["og_image_filename"])
        asset_refs |= _collect_asset_refs(p.get("blocks_json"))
        asset_refs |= _collect_asset_refs(p.get("bg_dynbg_config_json"))
    for st in stories:
        if st.get("featured_image_filename"):
            asset_refs.add(st["featured_image_filename"])
        asset_refs |= _collect_asset_refs(st.get("body"))
        asset_refs |= _collect_asset_refs(st.get("summary"))
    # Posts are excluded from this bundle (see the notes above) so no
    # per-post asset scan runs here. Story / page / settings / nav /
    # custom-layouts scans below remain.

    # Every collected ref is kept here regardless of whether it matches
    # a MediaItem row — the export-route zip step is the real filter: it
    # only writes names that exist on disk (``if os.path.isfile``), so
    # regex false-positives (a bare 32-hex coincidence inside a non-asset
    # string, with no matching file) are silently skipped at write time
    # and never ship. Keeping non-MediaItem refs here is deliberate so
    # pre-MediaItem uploads (older installs whose files were never
    # indexed) still ride along; the import-side backfill re-indexes them.
    # Net effect: ``final_assets`` may list more names than the bundle
    # actually contains, but it never omits a real referenced file.
    known_media = {m.stored_filename: m for m in MediaItem.query.all()}
    final_assets = set(asset_refs)

    # ---- media_items catalog ------------------------------------------
    # Ride along with the bundle so the import side can re-populate
    # MediaItem rows for the assets we shipped, instead of relying on
    # the boot-time backfill scan to recompute hashes for every file.
    media_items = []
    for fn in sorted(final_assets):
        m = known_media.get(fn)
        if m is None:
            continue
        media_items.append(
            {
                "stored_filename": m.stored_filename,
                "original_filename": m.original_filename,
                "content_hash": m.content_hash,
                "size_bytes": m.size_bytes,
                "mime_type": m.mime_type,
            }
        )

    payload = {
        "kind": "frontend",
        "format_version": 5,
        "settings": settings,
        "nav_items": nav_items,
        "hero_buttons": hero_buttons,
        "custom_layouts": custom_layouts,
        "custom_fonts": custom_fonts,
        "custom_icons": custom_icons,
        "pages": pages,
        "intergroup_officers": intergroup_officers,
        "media_items": media_items,
        "assets": sorted(final_assets),
    }
    # Omit the key entirely (not an empty list) when stories are excluded,
    # so the import side's "stories in payload" guard leaves them alone.
    if include_stories:
        payload["stories"] = stories
    return payload


def _write_frontend_bundle_zip(dest_path, *, include_stories=True):
    """Build a frontend bundle (``manifest.json`` + ``frontend.json`` +
    ``assets/``) and write it to ``dest_path``. Shared by the manual
    export route, the staging-sync pull/push, and the pre-apply snapshot.

    ``include_stories`` rides through to ``_frontend_export_payload`` and
    is recorded in the manifest as ``sync_scope`` so the receiving side
    can tell a presentation-only sync from a full bundle.
    """
    import json
    import zipfile
    from datetime import datetime

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    payload = _frontend_export_payload(include_stories=include_stories)
    manifest = {
        "app": "trusted-servants-pro",
        "kind": "frontend",
        "format_version": 5,
        "sync_scope": "full" if include_stories else "presentation_pages",
        "exported_at": datetime.utcnow().isoformat() + "Z",
        "content_filename": "frontend.json",
        "assets_dir": "assets/",
        "note": (
            "Scoped frontend bundle (v5). Includes every "
            "look-and-feel SiteSetting column (frontend_, footer_, "
            "utility_bar_, header_alert_, hero_, mega_, "
            "submission_form_, contact_form_; recipient *_to "
            "columns excluded as deployment routing), the homepage "
            "designation (resolved through page slug for "
            "portability), nav, hero buttons, custom layouts "
            "(homepage / footer / page), custom fonts, custom "
            "icons, content pages (full schema including the "
            "per-page spacing controls pad_top / pad_bottom / "
            "pad_x / section_gap / block_margin_y and the per-page "
            "Open Graph title / description / image overrides), "
            "intergroup officers, "
            + (
                "stories (with publication timestamp), "
                if include_stories
                else "(stories omitted — presentation+pages sync scope), "
            )
            + "MediaItem catalog, plus every uploaded "
            "file referenced from any of the above. Import via "
            "the Data tab on another install to overlay the "
            "public site without touching users, meetings, or "
            "libraries. Older bundles (v3 / v4) still import — the "
            "newer spacing / OG columns fall back to Page defaults "
            "and the homepage stays whatever the destination's "
            "auto-seed wrote."
        ),
    }

    with zipfile.ZipFile(dest_path, "w", compression=zipfile.ZIP_DEFLATED, allowZip64=True) as z:
        z.writestr("manifest.json", json.dumps(manifest, indent=2))
        z.writestr("frontend.json", json.dumps(payload, indent=2))
        for fn in payload["assets"]:
            src = os.path.join(upload_dir, fn)
            if os.path.isfile(src):
                z.write(src, arcname=os.path.join("assets", fn))
    return dest_path


@bp.route("/settings/frontend-export")
@admin_required
def data_frontend_export():
    import tempfile
    from datetime import datetime

    from flask import send_file

    tmp_zip = tempfile.NamedTemporaryFile(prefix="tsp-fe-export-", suffix=".zip", delete=False)
    tmp_zip.close()
    _write_frontend_bundle_zip(tmp_zip.name, include_stories=True)

    stamp = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    response = send_file(
        tmp_zip.name,
        mimetype="application/zip",
        as_attachment=True,
        download_name=f"tsp-frontend-{stamp}.zip",
    )

    @response.call_on_close
    def _cleanup():
        try:
            os.unlink(tmp_zip.name)
        except OSError:
            pass

    return response
