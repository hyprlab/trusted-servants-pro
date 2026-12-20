# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stories and the blog: their lists, detail pages and category and tag
views.
"""

from flask import abort, redirect, render_template, request, url_for
from flask_login import current_user

from ..models import BlogCategory, BlogPost, BlogTag, Story
from ..widths import normalize_width_mode, resolve_width
from .blueprint import bp, public_section
from .context import _frontend_context, _frontend_gate, _page_og, _site
from .layouts import (
    BLOG_LIST_TEMPLATES,
    BLOG_POST_TEMPLATES,
    STORIES_LIST_TEMPLATES,
    STORY_TEMPLATES,
    _template_meta,
)
from .template_settings import template_css_vars, template_settings


def _resolve_form_link(identifier):
    """Turn a stored form identifier into a public ``(url, label_default)``
    pair. ``identifier`` is the canonical string the admin dropdown
    writes: registry key (``submission`` / ``contact``) for built-in
    forms, ``custom:<id>`` for an admin-authored CustomForm. Returns
    ``(None, None)`` when the identifier is empty / unrecognised /
    points at a deleted form so the caller can hide the CTA without
    crashing the page. ``label_default`` is the form's own title —
    used when the operator hasn't typed a custom button label."""
    if not identifier:
        return None, None
    from ..forms_registry import form_by_key
    from ..models import CustomForm as _CF

    if identifier.startswith("custom:"):
        try:
            cf_id = int(identifier.split(":", 1)[1])
        except (ValueError, IndexError):
            return None, None
        cf = _CF.query.filter_by(id=cf_id, enabled=True).first()
        if cf is None:
            return None, None
        # ``custom_form_submit`` is POST-only; the public GET URL is the
        # catch-all ``page_detail`` route which falls through to
        # CustomForm when no Page matches the slug.
        return url_for("frontend.page_detail", slug=cf.slug), cf.title
    entry = form_by_key(identifier)
    if entry is None:
        return None, None
    endpoint = entry.get("public_url_endpoint")
    if not endpoint:
        return None, None
    # Prefer the admin-customised slug when set — the canonical
    # path keeps working too, but URL surfaces (CTAs, nav links)
    # should read the operator's chosen URL so the public site
    # matches what they picked. ``identifier`` is the registry
    # key (``submission`` / ``story`` / ``contact``); the matching
    # SiteSetting slug column lives under
    # ``<key>_form_slug`` (or just ``contact_form_slug`` etc).
    site = _site()
    slug_overrides = {
        "submission": getattr(site, "submission_form_slug", None) if site else None,
        "story": getattr(site, "story_form_slug", None) if site else None,
        "contact": getattr(site, "contact_form_slug", None) if site else None,
    }
    custom_slug = (slug_overrides.get(identifier) or "").strip()
    if custom_slug:
        try:
            return url_for("frontend.page_detail", slug=custom_slug), entry.get("name") or "Submit"
        except Exception:  # noqa: BLE001
            pass
    try:
        return url_for(endpoint), entry.get("name") or "Submit"
    except Exception:  # noqa: BLE001 — endpoint missing / module disabled
        return None, None


@bp.route("/stories")
@public_section("Stories", gate=lambda s: bool(getattr(s, "stories_enabled", False)))
def stories_list():
    """Public list of every published recovery story. Layout selected
    via SiteSetting.frontend_stories_list_template; defaults to the
    paper-stack layout. Drafts and archives are filtered out."""
    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "stories_enabled", False):
        abort(404)
    ctx = _frontend_context(site)
    rows = (
        Story.query.filter(Story.is_archived.is_(False), Story.is_draft.is_(False))
        .order_by(Story.is_featured.desc(), Story.story_date.desc().nulls_last(), Story.created_at.desc())
        .all()
    )
    tpl = _template_meta(
        STORIES_LIST_TEMPLATES, (site.frontend_stories_list_template if site else None) or "paper-stack"
    )
    width_mode = (site.frontend_stories_list_width_mode if site else None) or "boxed"
    width_mode = normalize_width_mode(width_mode, "boxed")
    try:
        max_width = int(site.frontend_stories_list_max_width) if site else 1160
    except (TypeError, ValueError):
        max_width = 1160
    max_width = max(640, min(2400, max_width))
    try:
        pad_pct = int(site.frontend_stories_list_padding_pct) if site else 5
    except (TypeError, ValueError):
        pad_pct = 5
    pad_pct = max(0, min(20, pad_pct))
    list_heading = (site.frontend_stories_list_heading if site else None) or ""
    list_subheading = (site.frontend_stories_list_subheading if site else None) or ""
    # Optional "Submit a story" CTA. Resolver returns (None, None) for
    # empty / deleted / disabled targets so the template can hide the
    # button cleanly. Operator's custom label wins; falls back to the
    # form's own title when blank.
    submit_url, default_label = _resolve_form_link(site.frontend_stories_list_submit_form if site else None)
    submit_label = (site.frontend_stories_list_submit_label if site else None) or default_label
    return render_template(
        "frontend/stories_list.html",
        list_partial=tpl["partial"],
        list_template_key=tpl["key"],
        list_width_mode=resolve_width(site, width_mode, max_width)[0],
        list_max_width=resolve_width(site, width_mode, max_width)[1],
        list_padding_pct=pad_pct,
        list_heading=list_heading,
        list_subheading=list_subheading,
        submit_url=submit_url,
        submit_label=submit_label,
        all_stories=rows,
        **ctx,
    )


@bp.route("/stories/<slug>")
def story_detail(slug):
    """Public story detail page. The slug is the story title with
    non-alphanumerics collapsed to hyphens (or the explicit slug an
    editor set on the admin form). Drafts + archives are not viewable.
    Old slugs 301-redirect to the current one via EntitySlugHistory."""
    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "stories_enabled", False):
        abort(404)
    candidates = (
        Story.query.filter(Story.is_archived.is_(False), Story.is_draft.is_(False)).order_by(Story.id).all()
    )
    story = next((s for s in candidates if s.public_slug == slug), None)
    if story is None:
        from ..models import EntitySlugHistory

        hist = (
            EntitySlugHistory.query.filter_by(entity_type="story", old_slug=slug)
            .order_by(EntitySlugHistory.changed_at.desc())
            .first()
        )
        if hist:
            target = next((s for s in candidates if s.id == hist.entity_id), None)
            if target:
                return redirect(url_for("frontend.story_detail", slug=target.public_slug), code=301)
        abort(404)
    ctx = _frontend_context(site)
    tpl = _template_meta(STORY_TEMPLATES, (site.frontend_story_template if site else None) or "paper")
    _tpl_settings = template_settings(site, "story", tpl["key"])
    tpl_style = template_css_vars(_tpl_settings)
    # Story-detail dynbg lives on a flat SiteSetting field (`frontend_
    # story_bg_dynamic_key`) since the Templates admin's Story-detail
    # section uses a flat picker rather than the per-template-settings
    # JSON path. Per-template settings could still carry one as a
    # fallback (no admin UI today, but the plumbing supports it) so we
    # check the flat field first and fall through if absent.
    tpl_dynbg_key = getattr(site, "frontend_story_bg_dynamic_key", None) or _tpl_settings.get(
        "bg_dynamic_key"
    )
    # Overlay + colours travel via the flat SiteSetting JSON column
    # (matches the Templates admin's flat picker for Story detail).
    from .. import dynbg as _dynbg

    _story_cfg = _dynbg.decode_config(getattr(site, "frontend_story_bg_dynbg_config_json", None))
    tpl_dynbg_overlay = _story_cfg["overlay"] or _tpl_settings.get("bg_dynbg_overlay")
    tpl_dynbg_colors = _story_cfg["colors"] or _tpl_settings.get("bg_dynbg_colors") or []
    # Full per-template dynbg config — carries every dimension the
    # apply-partial / story templates read (overlay scope + size +
    # intensity, randomize flags, animate state) so the noise / motion
    # knobs the admin saved on the flat picker actually take effect on
    # the public render. Flat SiteSetting JSON wins; falls through to
    # the per-template-settings leaf keys for anything not set.
    tpl_dynbg_config = {
        "overlay": tpl_dynbg_overlay,
        "colors": tpl_dynbg_colors,
        "overlay_scope": (_story_cfg["overlay_scope"] or _tpl_settings.get("bg_dynbg_overlay_scope")),
        "overlay_size": (
            _story_cfg["overlay_size"]
            if _story_cfg["overlay_size"] is not None
            else _tpl_settings.get("bg_dynbg_overlay_size")
        ),
        "overlay_intensity": (
            _story_cfg["overlay_intensity"]
            if _story_cfg["overlay_intensity"] is not None
            else _tpl_settings.get("bg_dynbg_overlay_intensity")
        ),
        "randomize_colors": (
            _story_cfg["randomize_colors"] or _tpl_settings.get("bg_dynbg_randomize_colors", False)
        ),
        "randomize_positions": (
            _story_cfg["randomize_positions"] or _tpl_settings.get("bg_dynbg_randomize_positions", False)
        ),
        "animate": (
            _tpl_settings.get("bg_dynbg_animate", True)
            if _story_cfg["animate"] is True
            else _story_cfg["animate"]
        ),
        "tone": _tpl_settings.get("bg_dynbg_tone"),
        # `v` marks a config written since the light/dark rework and
        # `pastel_light` is the retired light-mode wash; both are read
        # only by the classic-recipe fallback (see dynbg.render_key).
        "v": _tpl_settings.get("bg_dynbg_v"),
        "pastel_light": _tpl_settings.get("bg_dynbg_pastel_light"),
        "modes": _tpl_settings.get("bg_dynbg_modes"),
        "knobs": _tpl_settings.get("bg_dynbg_knobs", {}),
    }
    og = _page_og(
        site,
        title=story.title,
        description=story.summary or story.body,
        image_url=(
            url_for("public.story_featured_image", sid=story.id, _external=True)
            if story.featured_image_filename
            else None
        ),
    )
    return render_template(
        tpl["partial"],
        story=story,
        tpl_style=tpl_style,
        tpl_dynbg_key=tpl_dynbg_key,
        tpl_dynbg_overlay=tpl_dynbg_overlay,
        tpl_dynbg_colors=tpl_dynbg_colors,
        tpl_dynbg_config=tpl_dynbg_config,
        **og,
        **ctx,
    )


# ─────────────────────────────────────────────────────────────────────
# Blog — long-form editorial posts. The same data table can serve many
# distinct frontend "blogs" by filtering on category or tag (driven by
# the page-block when embedded in a custom Page; via ?category=<slug>
# or ?tag=<slug> on /blog itself for the canonical list view).
# ─────────────────────────────────────────────────────────────────────
def _blog_visible_query():
    """Base BlogPost query for public consumption — drafts and archived
    rows are filtered out, pinned posts surface first, then by
    published_at descending."""
    return BlogPost.query.filter(BlogPost.is_archived.is_(False), BlogPost.is_draft.is_(False)).order_by(
        BlogPost.is_pinned.desc(), BlogPost.published_at.desc().nulls_last(), BlogPost.created_at.desc()
    )


@bp.route("/blog")
@public_section("Blog", gate=lambda s: bool(getattr(s, "blog_enabled", False)))
def blog_list():
    """Public list of every published blog post. Layout selected via
    SiteSetting.frontend_blog_list_template; defaults to magazine.
    Optional ?category=<slug> / ?tag=<slug> scopes the list — the
    matching category / tag is also passed in so the active-filter UI
    can reflect the choice."""
    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "blog_enabled", False):
        abort(404)
    ctx = _frontend_context(site)

    cat_slug = (request.args.get("category") or "").strip()
    tag_slug = (request.args.get("tag") or "").strip()
    active_category = BlogCategory.query.filter_by(slug=cat_slug).first() if cat_slug else None
    active_tag = BlogTag.query.filter_by(slug=tag_slug).first() if tag_slug else None

    q = _blog_visible_query()
    if active_category:
        q = q.filter(BlogPost.categories.any(BlogCategory.id == active_category.id))
    if active_tag:
        q = q.filter(BlogPost.tags.any(BlogTag.id == active_tag.id))
    rows = q.all()

    all_categories = BlogCategory.query.order_by(BlogCategory.position, BlogCategory.name).all()
    all_tags = BlogTag.query.order_by(BlogTag.name).all()

    tpl = _template_meta(
        BLOG_LIST_TEMPLATES, (site.frontend_blog_list_template if site else None) or "magazine"
    )
    width_mode = (site.frontend_blog_list_width_mode if site else None) or "boxed"
    width_mode = normalize_width_mode(width_mode, "boxed")
    try:
        max_width = int(site.frontend_blog_list_max_width) if site else 1160
    except (TypeError, ValueError):
        max_width = 1160
    max_width = max(640, min(2400, max_width))
    try:
        pad_pct = int(site.frontend_blog_list_padding_pct) if site else 5
    except (TypeError, ValueError):
        pad_pct = 5
    pad_pct = max(0, min(20, pad_pct))
    list_heading = (site.frontend_blog_list_heading if site else None) or ""
    list_subheading = (site.frontend_blog_list_subheading if site else None) or ""
    return render_template(
        "frontend/blog_list.html",
        list_partial=tpl["partial"],
        list_template_key=tpl["key"],
        list_width_mode=resolve_width(site, width_mode, max_width)[0],
        list_max_width=resolve_width(site, width_mode, max_width)[1],
        list_padding_pct=pad_pct,
        list_heading=list_heading,
        list_subheading=list_subheading,
        all_posts=rows,
        all_categories=all_categories,
        all_tags=all_tags,
        active_category=active_category,
        active_tag=active_tag,
        **ctx,
    )


@bp.route("/blog/<slug>")
def blog_post_detail(slug):
    """Public blog post detail. The slug is the post title with non-
    alphanumerics collapsed to hyphens (or the explicit slug an editor
    set on the admin form). Drafts + archives are normally not
    viewable; an authenticated editor can preview them via the same
    URL — a "Draft preview" banner is stamped on top so the previewer
    knows they're looking at unpublished content. Old slugs
    301-redirect to the current one via EntitySlugHistory.

    Reserves the slugs ``category`` and ``tag`` so /blog/category/<slug>
    and /blog/tag/<slug> can serve filtered list views without
    colliding with a post that happened to be slugged "category"."""
    if slug in ("category", "tag"):
        abort(404)
    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "blog_enabled", False):
        abort(404)
    # Authenticated editors get to preview drafts + archived posts;
    # everyone else only sees the published set. The `is_preview`
    # flag rides through to the template so it can stamp a banner.
    can_preview = current_user.is_authenticated and current_user.can_edit()
    if can_preview:
        all_posts = BlogPost.query.order_by(
            BlogPost.is_pinned.desc(), BlogPost.published_at.desc().nulls_last(), BlogPost.created_at.desc()
        ).all()
    else:
        all_posts = _blog_visible_query().all()
    candidates = all_posts
    post = next((p for p in candidates if p.public_slug == slug), None)
    if post is None:
        from ..models import EntitySlugHistory

        hist = (
            EntitySlugHistory.query.filter_by(entity_type="blog", old_slug=slug)
            .order_by(EntitySlugHistory.changed_at.desc())
            .first()
        )
        if hist:
            target = next((p for p in candidates if p.id == hist.entity_id), None)
            if target:
                return redirect(url_for("frontend.blog_post_detail", slug=target.public_slug), code=301)
        abort(404)
    ctx = _frontend_context(site)
    tpl = _template_meta(
        BLOG_POST_TEMPLATES, (site.frontend_blog_post_template if site else None) or "modern"
    )
    _tpl_settings = template_settings(site, "blog_post", tpl["key"])
    tpl_style = template_css_vars(_tpl_settings)
    tpl_dynbg_key = getattr(site, "frontend_blog_post_bg_dynamic_key", None) or _tpl_settings.get(
        "bg_dynamic_key"
    )
    from .. import dynbg as _dynbg

    _post_cfg = _dynbg.decode_config(getattr(site, "frontend_blog_post_bg_dynbg_config_json", None))
    tpl_dynbg_overlay = _post_cfg["overlay"] or _tpl_settings.get("bg_dynbg_overlay")
    tpl_dynbg_colors = _post_cfg["colors"] or _tpl_settings.get("bg_dynbg_colors") or []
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

    # Up to four related posts: prefer ones sharing a category, then
    # any other recent posts. Excludes the post itself + drafts +
    # archives; pinned posts can show up in related too.
    related = []
    if post.categories:
        cat_ids = [c.id for c in post.categories]
        related = (
            _blog_visible_query()
            .filter(BlogPost.id != post.id)
            .filter(BlogPost.categories.any(BlogCategory.id.in_(cat_ids)))
            .limit(4)
            .all()
        )
    if len(related) < 4:
        existing_ids = {r.id for r in related} | {post.id}
        more = _blog_visible_query().filter(~BlogPost.id.in_(existing_ids)).limit(4 - len(related)).all()
        related = related + more
    all_categories = BlogCategory.query.order_by(BlogCategory.position, BlogCategory.name).all()
    og = _page_og(
        site,
        title=post.title,
        description=post.summary or post.body,
        image_url=(
            url_for("public.blog_post_featured_image", bid=post.id, _external=True)
            if post.featured_image_filename
            else None
        ),
    )
    # Classic-blog rail toggles — both default to True. Defined at
    # the dispatcher so every template gets the same context shape
    # even if only `classic` actually consumes them today.
    show_related_widget = bool(_tpl_settings.get("show_related_widget", True))
    show_categories_widget = bool(_tpl_settings.get("show_categories_widget", True))
    # Container width controls — same shape as the blog-list page.
    # Templates render either a boxed shell (max-width: Npx) or a
    # full-bleed shell (padding-left/right: Nvw).
    post_width_mode = (site.frontend_blog_post_width_mode if site else None) or "boxed"
    post_width_mode = normalize_width_mode(post_width_mode, "boxed")
    try:
        post_max_width = int(site.frontend_blog_post_max_width) if site else 1160
    except (TypeError, ValueError):
        post_max_width = 1160
    post_max_width = max(640, min(2400, post_max_width))
    try:
        post_padding_pct = int(site.frontend_blog_post_padding_pct) if site else 5
    except (TypeError, ValueError):
        post_padding_pct = 5
    post_padding_pct = max(0, min(20, post_padding_pct))
    # The preview banner shows on any unpublished state — drafts AND
    # archives — so the editor isn't surprised that an archived post
    # is reachable via the public URL.
    is_preview = can_preview and (post.is_draft or post.is_archived)
    preview_state = "draft" if post.is_draft else ("archived" if post.is_archived else "")
    return render_template(
        tpl["partial"],
        post=post,
        tpl_style=tpl_style,
        tpl_dynbg_key=tpl_dynbg_key,
        tpl_dynbg_overlay=tpl_dynbg_overlay,
        tpl_dynbg_colors=tpl_dynbg_colors,
        tpl_dynbg_config=tpl_dynbg_config,
        related=related,
        all_categories=all_categories,
        show_related_widget=show_related_widget,
        show_categories_widget=show_categories_widget,
        post_width_mode=resolve_width(site, post_width_mode, post_max_width)[0],
        post_max_width=resolve_width(site, post_width_mode, post_max_width)[1],
        post_padding_pct=post_padding_pct,
        is_preview=is_preview,
        preview_state=preview_state,
        **og,
        **ctx,
    )


@bp.route("/blog/category/<slug>")
def blog_category_view(slug):
    """Pretty-URL alternative to /blog?category=<slug>. 302s into the
    canonical list view so existing list templates don't have to
    duplicate logic — the active filter, header, and meta all flow
    through one route."""
    return redirect(url_for("frontend.blog_list", category=slug))


@bp.route("/blog/tag/<slug>")
def blog_tag_view(slug):
    """Pretty-URL alternative to /blog?tag=<slug>."""
    return redirect(url_for("frontend.blog_list", tag=slug))
