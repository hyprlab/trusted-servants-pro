# SPDX-License-Identifier: AGPL-3.0-or-later
"""Builder pages at /<slug> and their previews, the /siteindex listing, and
the site-search index API.
"""

from flask import abort, g, render_template, request, url_for
from flask_login import current_user

from .. import page_cache
from .blueprint import _PUBLIC_SECTIONS, bp
from .context import (
    _frontend_context,
    _frontend_gate,
    _post_in_archive,
    _post_live_clause,
    _post_url,
    _render_page,
    _site,
)
from .layouts import SITE_INDEX_TEMPLATES, _template_meta
from .template_settings import template_css_vars, template_settings
from .views_forms import _render_custom_form, contact
from .views_submissions import story_submission_form, submission_form


@bp.route("/api/search-index")
def api_search_index():
    """JSON feed for the frontend-wide search modal: every public
    surface the site exposes (meetings, events, announcements, archive,
    stories, blog posts, libraries, pages, sections) flattened into
    search-blob form by the registered sources in ``app/search.py``.
    Cached one-shot per page load on the client (modal fetches once on
    first open).

    Response is gzip-compressed when the client's ``Accept-Encoding``
    advertises gzip — every modern browser does, so the payload lands
    at roughly a fifth of its raw size on the wire. The handler
    short-circuits to plain JSON when gzip isn't accepted so curl /
    older clients still work.
    """
    import gzip

    from flask import jsonify, make_response

    from ..search import build_search_index

    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    payload = jsonify({"items": build_search_index(site)})
    accept_enc = (request.headers.get("Accept-Encoding") or "").lower()
    if "gzip" not in accept_enc:
        return payload
    body = gzip.compress(payload.get_data(), compresslevel=6)
    resp = make_response(body)
    resp.headers["Content-Encoding"] = "gzip"
    resp.headers["Content-Type"] = "application/json"
    resp.headers["Content-Length"] = str(len(body))
    # Tell caches (browser, future CDN) that the response varies by
    # Accept-Encoding so an identity-cached copy is never served to a
    # gzip-asking client (and vice versa).
    resp.headers["Vary"] = "Accept-Encoding"
    return resp


@bp.route("/siteindex")
def site_index():
    """Auto-populated index of every public surface on the site.

    Pulls from each content model the admin opted into (Pages,
    Meetings, Events, Announcements, Stories, Library) and hands the
    chosen layout partial a unified ``groups`` structure: a list of
    ``{kind, label, items: [{title, url, kind, subtitle?, date?}]}``
    dicts. The 'grouped' layout iterates over groups; the 'alphabet'
    layout flattens everything into one alphabetical list and tags
    each row with its kind chip.

    Honors the ``frontend_site_index_enabled`` toggle (404s when off,
    matching every other admin-controlled public surface), the
    ``frontend_site_index_show_*`` per-kind toggles, and the
    ``frontend_site_index_sort_mode`` (``grouped`` or ``alpha``).
    """
    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "frontend_site_index_enabled", False):
        abort(404)

    groups = _site_index_groups(site)

    tpl = _template_meta(
        SITE_INDEX_TEMPLATES, (site.frontend_site_index_template if site else None) or "grouped"
    )
    _tpl_settings = template_settings(site, "site_index", tpl["key"])
    tpl_style = template_css_vars(_tpl_settings)
    tpl_dynbg_key = _tpl_settings.get("bg_dynamic_key") or (
        site.frontend_site_index_bg_dynamic_key if site else None
    )
    tpl_dynbg_overlay = _tpl_settings.get("bg_dynbg_overlay")
    tpl_dynbg_colors = _tpl_settings.get("bg_dynbg_colors") or []
    tpl_dynbg_config = {
        "overlay": tpl_dynbg_overlay,
        "colors": tpl_dynbg_colors,
        "overlay_scope": _tpl_settings.get("bg_dynbg_overlay_scope"),
        "overlay_size": _tpl_settings.get("bg_dynbg_overlay_size"),
        "overlay_intensity": _tpl_settings.get("bg_dynbg_overlay_intensity"),
        "randomize_colors": _tpl_settings.get("bg_dynbg_randomize_colors", False),
        "randomize_positions": _tpl_settings.get("bg_dynbg_randomize_positions", False),
        "animate": _tpl_settings.get("bg_dynbg_animate", True),
        "tone": _tpl_settings.get("bg_dynbg_tone"),
        # `v` marks a config written since the light/dark rework and
        # `pastel_light` is the retired light-mode wash; both are read
        # only by the classic-recipe fallback (see dynbg.render_key).
        "v": _tpl_settings.get("bg_dynbg_v"),
        "pastel_light": _tpl_settings.get("bg_dynbg_pastel_light"),
        "modes": _tpl_settings.get("bg_dynbg_modes"),
        "knobs": _tpl_settings.get("bg_dynbg_knobs", {}),
    }
    sort_mode = (site.frontend_site_index_sort_mode or "grouped") if site else "grouped"
    heading = (site.frontend_site_index_heading if site else None) or "Site index"
    subheading = (
        site.frontend_site_index_subheading if site else None
    ) or "Every public page on the site, automatically updated."
    ctx = _frontend_context(site)
    return render_template(
        "frontend/site_index.html",
        groups=groups,
        sort_mode=sort_mode,
        heading=heading,
        subheading=subheading,
        list_partial=tpl["partial"],
        list_template_key=tpl["key"],
        tpl_style=tpl_style,
        tpl_dynbg_key=tpl_dynbg_key,
        tpl_dynbg_config=tpl_dynbg_config,
        **ctx,
    )


def _site_index_groups(site):
    """Collect every public surface the admin opted into (per the
    ``frontend_site_index_show_*`` toggles) and return them as a list
    of group dicts. Each item carries (title, url, kind, subtitle,
    date) so the layouts can render flexibly. Items default to
    alphabetical-by-title within each group so the layouts can
    render straight without re-sorting.
    """
    from ..models import Library, LibraryItem, Meeting, Page, Post, Story

    groups = []

    # Sections — top-level template pages that make up the public
    # site's primary navigation (Home, Meetings, Hyperlist, Events,
    # Archive, Announcements, Stories, Blog, Library, Print list,
    # Submit, Contact). Discovered automatically from the
    # ``@public_section`` decorator on each route, so any new top-level
    # page registers here just by carrying the decorator. Each entry
    # is gated by the same predicate the route enforces, so the index
    # never advertises a page that would 404.
    if getattr(site, "frontend_site_index_show_pages", True):
        items = []
        seen_endpoints = set()
        for entry in _PUBLIC_SECTIONS:
            if entry["endpoint"] in seen_endpoints:
                continue
            seen_endpoints.add(entry["endpoint"])
            try:
                if not entry["gate"](site):
                    continue
                url_ = url_for(entry["endpoint"])
            except Exception:
                # A registered endpoint that can't currently build
                # (missing args, removed route) is silently skipped
                # rather than 500ing the whole index.
                continue
            items.append(
                {"title": entry["title"], "url": url_, "kind": "section", "subtitle": url_, "date": None}
            )
        items.sort(key=lambda i: (i["title"] or "").lower())
        if items:
            groups.append({"kind": "section", "label": "Sections", "items": items})

    # Custom Pages — every admin-authored row that's published.
    if getattr(site, "frontend_site_index_show_pages", True):
        items = []
        for p in (
            Page.for_site(site).filter_by(is_published=True, is_private=False).order_by(Page.title.asc())
        ):
            items.append(
                {
                    "title": p.title,
                    "url": url_for("frontend.page_detail", slug=p.slug),
                    "kind": "page",
                    "subtitle": "/" + p.slug,
                    "date": p.updated_at,
                }
            )
        items.sort(key=lambda i: (i["title"] or "").lower())
        if items:
            groups.append({"kind": "page", "label": "Pages", "items": items})

    # Meetings — active rows only.
    if getattr(site, "frontend_site_index_show_meetings", True):
        items = []
        for m in Meeting.query.filter(Meeting.archived_at.is_(None)).order_by(Meeting.name.asc()).all():
            items.append(
                {
                    "title": m.name,
                    "url": url_for("frontend.meeting_detail", slug=m.public_slug),
                    "kind": "meeting",
                    "subtitle": (m.location or "").strip()[:80] or None,
                    "date": None,
                }
            )
        if items:
            groups.append({"kind": "meeting", "label": "Meetings", "items": items})

    # Events — published, non-archived event posts.
    if getattr(site, "frontend_site_index_show_events", True):
        items = []
        q = (
            Post.query.filter_by(is_event=True)
            .filter(_post_live_clause())
            .filter(Post.is_archived.is_(False))
            .order_by(Post.title.asc())
        )
        for ev in q.all():
            if _post_in_archive(ev):
                continue
            items.append(
                {
                    "title": ev.title,
                    "url": _post_url(ev),
                    "kind": "event",
                    "subtitle": (ev.event_starts_at.strftime("%b %d, %Y") if ev.event_starts_at else None),
                    "date": ev.event_starts_at,
                }
            )
        if items:
            groups.append({"kind": "event", "label": "Events", "items": items})

    # Announcements — published, non-archived announcement posts.
    if getattr(site, "frontend_site_index_show_announcements", True):
        items = []
        q = (
            Post.query.filter_by(is_announcement=True)
            .filter(_post_live_clause())
            .filter(Post.is_archived.is_(False))
            .order_by(Post.title.asc())
        )
        for an in q.all():
            if _post_in_archive(an):
                continue
            items.append(
                {
                    "title": an.title,
                    "url": _post_url(an),
                    "kind": "announcement",
                    "subtitle": None,
                    "date": an.created_at,
                }
            )
        if items:
            groups.append({"kind": "announcement", "label": "Announcements", "items": items})

    # Stories — published rows, when the module is on.
    if getattr(site, "frontend_site_index_show_stories", True) and getattr(site, "stories_enabled", False):
        items = []
        for st in (
            Story.query.filter(Story.is_archived.is_(False), Story.is_draft.is_(False))
            .order_by(Story.title.asc())
            .all()
        ):
            items.append(
                {
                    "title": st.title,
                    "url": url_for("frontend.story_detail", slug=st.public_slug),
                    "kind": "story",
                    "subtitle": (st.author_name or "").strip() or None,
                    "date": st.created_at,
                }
            )
        if items:
            groups.append({"kind": "story", "label": "Stories", "items": items})

    # Library — public-flagged libraries + items.
    if getattr(site, "frontend_site_index_show_library", True):
        items = []
        for lib in (
            Library.query.filter_by(public_visible=True)
            .filter(Library.archived_at.is_(None))
            .order_by(Library.name.asc())
            .all()
        ):
            items.append(
                {
                    "title": lib.name,
                    "url": url_for("frontend.literature_library") + "#lib-" + str(lib.id),
                    "kind": "library",
                    "subtitle": "Library",
                    "date": None,
                }
            )
            for it in (
                LibraryItem.query.filter_by(library_id=lib.id, public_visible=True)
                .order_by(LibraryItem.title.asc())
                .all()
            ):
                items.append(
                    {
                        "title": it.title,
                        "url": url_for("frontend.literature_library") + "#item-" + str(it.id),
                        "kind": "library",
                        "subtitle": lib.name,
                        "date": None,
                    }
                )
        if items:
            groups.append({"kind": "library", "label": "Library", "items": items})

    return groups


def _module_form(site, slug):
    """The view of the built-in form an admin gave this address, if any.

    Looked at before the pages and custom forms, so a slug such as
    ``/submit-an-event`` opens the real form. The forms' own paths
    (``/submissionform``, ``/storyform``, ``/contact``) keep working through
    their dedicated routes. The website of a
    module has none of them."""
    wanted = (slug or "").strip().lower()
    if not wanted or not site or not site.website.is_built_in:
        return None
    for chosen, view in (
        (site.submission_form_slug, submission_form),
        (site.story_form_slug, story_submission_form),
        (site.contact_form_slug, contact),
    ):
        if wanted == (chosen or "").strip().lower():
            return view
    return None


@bp.route("/<slug>")
def page_detail(slug):
    """Public catch-all for admin-authored content pages.

    Werkzeug picks more specific routes first, so /meetings, /events,
    /library etc. still resolve to their dedicated handlers — only
    single-segment URLs that don't match anything else fall through here.
    """
    from ..models import Page

    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    form = _module_form(site, slug)
    if form is not None:
        page_cache.personal()  # what someone typed doesn't come back
        return form()
    q = Page.for_site(site).filter_by(slug=slug, is_published=True)
    # Private pages are visible only to signed-in editors / admins; anon
    # visitors get the same 404 they'd see for an unpublished slug so the
    # page's existence isn't leaked.
    if not (current_user.is_authenticated and current_user.can_edit()):
        q = q.filter_by(is_private=False)
    page = q.first()
    if page is None:
        # Fall through to admin-authored custom forms. The form-builder
        # admin already rejects slugs that collide with existing Page
        # slugs (and the reserved-routes set), so this two-tier lookup
        # is unambiguous: either a Page owns the slug or a CustomForm
        # does, never both.
        if site and not site.website.is_built_in:
            abort(404)
        from ..models import CustomForm as _CF

        cf = _CF.query.filter_by(slug=slug, enabled=True).first()
        if cf is not None:
            page_cache.personal()
            return _render_custom_form(cf, ctx=_frontend_context(site))
        abort(404)
    return _render_page(page, site)


@bp.route("/_preview/page/<int:page_id>", methods=["GET", "POST"])
def page_preview(page_id):
    """Editor-only preview of a content page (or the homepage), rendered
    exactly as the public site would.

    Differs from the public ``page_detail`` in two ways:
      • Visible to signed-in frontend editors ONLY (never the public), so
        DRAFT / unpublished pages can be previewed before publishing.
      • On POST, renders the ``blocks_json`` and the look fields
        (app/page_look.py: width, spacing, background) posted from the
        edit screen — the current, UNSAVED edits — instead of the saved
        ones, so changes can be seen before hitting Save.
    """
    from ..models import Page

    if not (current_user.is_authenticated and getattr(current_user, "can_edit_frontend", lambda: False)()):
        abort(404)
    site = _site()
    if not site or not site.frontend_module_enabled:
        abort(404)
    from ..page_look import PageView, unsaved_view

    page = Page.query.get_or_404(page_id)
    sections = None
    if request.method == "POST" and "width_mode" in request.form:
        page = unsaved_view(page, request.form)
    else:
        page = PageView(page)
    if request.method == "POST":
        raw = request.form.get("blocks_json")
        if raw:
            import json as _json

            try:
                parsed = _json.loads(raw)
                if isinstance(parsed, list) or (isinstance(parsed, dict) and parsed.get("type") == "root"):
                    sections = parsed
            except (ValueError, TypeError):
                sections = None
    return _render_page(page, site, sections=sections, preview=True, unsaved=(sections is not None))


@bp.route("/_preview/popup/<int:popup_id>")
def popup_preview(popup_id):
    """Editor-only preview of a popup, opened on a neutral page and
    forced visible regardless of the popup's enabled / per-device flags
    so admins can preview drafts before enabling them.

    Reuses the same site-wide popup partial as the live site (included
    in ``frontend/base.html``): we override the ``popups`` context with
    just this popup and set ``popup_force_open`` so the trigger JS opens
    it on load. Visible to signed-in frontend editors only."""
    from ..models import Popup

    if not (current_user.is_authenticated and getattr(current_user, "can_edit_frontend", lambda: False)()):
        abort(404)
    site = _site()
    if not site or not site.frontend_module_enabled:
        abort(404)
    popup = Popup.query.get_or_404(popup_id)
    ctx = _frontend_context(site)
    # Override the context-processor's enabled-only list with this single
    # popup (which may be disabled) so the partial renders it.
    ctx["popups"] = [popup]
    # Marks each block so the editor's preview can open it on a click.
    g.pb_marks = True
    return render_template("frontend/popup_preview.html", popup=popup, popup_force_open=popup.name, **ctx)
