# SPDX-License-Identifier: AGPL-3.0-or-later
"""Files the public blueprint serves: uploads, page and form images,
public files, branding images, the 404 preview and post, story, meeting and
blog images."""

import os

from flask import abort, current_app, render_template, request, send_from_directory
from flask_login import current_user, login_required

from .. import login_bg
from ..models import BlogPost, CustomForm, MediaItem, Meeting, Post, SiteSetting, Story, db
from .core import _get_site_setting, bp, public_bp


@bp.route("/uploads/<path:stored>")
@login_required
def upload_raw(stored):
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], stored)


# Back-compat alias for content saved before the admin moved under
# /tspro in 1.6.0 — Zoom Tech blocks (and any other rich-content area)
# stored image src values like "/uploads/<stored>" that resolved at the
# root when the admin lived there. Without this shim those URLs 404.
# Same login_required guard as /tspro/uploads/<stored> so anonymous
# visitors can't probe upload filenames.
@public_bp.route("/uploads/<path:stored>")
@login_required
def upload_raw_root(stored):
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], stored)


@public_bp.route("/pub/page-bg/<int:page_id>")
def public_page_bg(page_id):
    """Serve the configured background image for a Page. The bg is
    stored as a UUID-prefixed filename in UPLOAD_FOLDER; this route
    fronts it on a public path so the rendered <style> rule on /<slug>
    can reference it."""
    from ..models import Page

    page = Page.query.get(page_id)
    if not page or not page.bg_image_filename or not page.is_published:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], page.bg_image_filename)


@public_bp.route("/pub/form-og-image/<int:form_id>")
def custom_form_og_image(form_id):
    """Serve a CustomForm's Open Graph preview image. Crawlers (Slack /
    iMessage / Facebook) fetch it anonymously so a shared form link gets a
    per-form preview. 404s when the form is disabled or has no OG image —
    the public form route then advertises the site-wide frontend OG image
    instead."""
    cf = CustomForm.query.get(form_id)
    if not cf or not cf.og_image_filename or not cf.enabled:
        abort(404)
    response = send_from_directory(current_app.config["UPLOAD_FOLDER"], cf.og_image_filename)
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response


@public_bp.route("/pub/page-og-image/<int:page_id>")
def public_page_og_image(page_id):
    """Serve a Page's per-page Open Graph preview image. The page edit
    screen uploads it as a UUID-prefixed filename in UPLOAD_FOLDER;
    crawlers (Slack / iMessage / Facebook) fetch it anonymously through
    this route so visitors get a per-page link preview before they
    sign in. Falls back to a 404 when the page is unpublished or has
    no OG image set — the public detail route then renders the
    site-wide ``frontend_og_image_filename`` instead."""
    from ..models import Page

    page = Page.query.get(page_id)
    if not page or not page.og_image_filename or not page.is_published:
        abort(404)
    response = send_from_directory(current_app.config["UPLOAD_FOLDER"], page.og_image_filename)
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response


# Active content types that must never be served inline on the public
# origin: when opened directly, an inline text/html or image/svg+xml
# response executes any embedded script with the portal's cookies/CSRF
# token. Current uploads can't produce these (BLOCKED_UPLOAD_EXTENSIONS /
# admin-only sanitized SVG), but rows uploaded before the guard — or via
# any path that misses it (e.g. imports) — still exist in the DB.
# Content-Disposition: attachment only affects top-level navigation;
# <img src> embeds of SVG logos keep rendering.
PUBLIC_INLINE_BLOCKED_EXTENSIONS = {".html", ".htm", ".xhtml", ".xml", ".svg"}


@public_bp.route("/pub/<path:filename>")
def public_file(filename):
    if ".." in filename or filename.startswith("/"):
        abort(404)
    m = MediaItem.query.filter_by(original_filename=filename).order_by(MediaItem.created_at.desc()).first()
    if not m:
        abort(404)
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], m.stored_filename)
    if not os.path.isfile(path):
        abort(404)
    ext = os.path.splitext(m.stored_filename)[1].lower()
    resp = send_from_directory(
        current_app.config["UPLOAD_FOLDER"],
        m.stored_filename,
        download_name=m.original_filename,
        as_attachment=ext in PUBLIC_INLINE_BLOCKED_EXTENSIONS,
    )
    if ext in PUBLIC_INLINE_BLOCKED_EXTENSIONS:
        # Belt-and-braces for clients that ignore Content-Disposition:
        # no script execution whatever the content claims to be.
        resp.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'"
    return resp


@public_bp.route("/site-branding/footer-logo")
def site_footer_logo():
    s = _get_site_setting()
    if not s.footer_logo_filename:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], s.footer_logo_filename)


@public_bp.route("/site-branding/login-image")
def site_login_image():
    """The picture behind the sign-in screen (Settings > Login Screen)."""
    name = login_bg.image_file(_get_site_setting())
    if not name:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], name)


@public_bp.route("/site-branding/footer-logo.png")
def site_footer_logo_png():
    """Raster (PNG) version of the footer logo for HTML emails — email
    clients don't render SVG. Serves the original when it's already a
    raster, otherwise a same-stem ``.png`` sibling generated alongside an
    uploaded SVG (see scripts/gen_email_logos.py / the upload handler)."""
    s = _get_site_setting()
    fn = s.footer_logo_filename
    if not fn:
        abort(404)
    folder = current_app.config["UPLOAD_FOLDER"]
    ext = fn.rsplit(".", 1)[-1].lower() if "." in fn else ""
    if ext in ("png", "jpg", "jpeg", "gif", "webp"):
        return send_from_directory(folder, fn)
    stem = fn.rsplit(".", 1)[0] if "." in fn else fn
    png = stem + ".png"
    if os.path.isfile(os.path.join(folder, png)):
        return send_from_directory(folder, png)
    abort(404)


@public_bp.route("/site-branding/frontend-404-image")
def frontend_404_image():
    s = SiteSetting.query.first()
    if not s or not s.frontend_404_image_filename:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], s.frontend_404_image_filename)


@public_bp.route("/preview-404")
def frontend_404_preview():
    """Render the public 404 template directly so admins can preview their
    customizations without having to actually 404 a URL. Returns 200, not
    404, so it's clearly a preview render."""
    from ..frontend import _frontend_context

    s = SiteSetting.query.first()
    return render_template("frontend/404.html", **_frontend_context(s))


@public_bp.route("/preview-maintenance")
def maintenance_preview():
    """The maintenance page for the people who can turn it on."""
    from .. import maintenance

    if not (current_user.is_authenticated and current_user.can_edit_frontend()):
        abort(404)
    return maintenance.page(SiteSetting.query.first())


@public_bp.route("/site-branding/frontend-logo")
def site_frontend_logo():
    s = SiteSetting.query.first()
    if not s or not s.frontend_logo_filename:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], s.frontend_logo_filename)


@public_bp.route("/site-branding/frontend-logo.png")
def site_frontend_logo_png():
    """Raster (PNG) version of the header logo (Website → Branding) for
    HTML emails — email clients don't render SVG. Serves the original when
    it's already a raster, otherwise a same-stem ``.png`` twin. The twin is
    auto-generated on upload (see ``_save_upload``); we also rasterize it
    on demand here so logos uploaded before that twin existed still work."""
    s = SiteSetting.query.first()
    fn = s.frontend_logo_filename if s else None
    if not fn:
        abort(404)
    folder = current_app.config["UPLOAD_FOLDER"]
    ext = fn.rsplit(".", 1)[-1].lower() if "." in fn else ""
    if ext in ("png", "jpg", "jpeg", "gif", "webp"):
        return send_from_directory(folder, fn)
    stem = fn.rsplit(".", 1)[0] if "." in fn else fn
    png = stem + ".png"
    png_path = os.path.join(folder, png)
    if not os.path.isfile(png_path) and ext == "svg":
        # Best-effort one-time rasterization for older SVG uploads with no
        # twin on disk; a missing rasterizer just leaves no PNG → 404.
        from ..svg_raster import svg_file_to_png

        svg_file_to_png(os.path.join(folder, fn), png_path, output_width=640)
    if os.path.isfile(png_path):
        return send_from_directory(folder, png)
    abort(404)


@public_bp.route("/site-branding/frontend-brand-logo")
def site_frontend_brand_logo():
    """Custom logo for the public footer's Brand block. Distinct from
    `frontend-logo` (the header logo) so admins can show one mark up
    top and a different mark down below if they want."""
    s = SiteSetting.query.first()
    if not s or not s.frontend_brand_logo_filename:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], s.frontend_brand_logo_filename)


@public_bp.route("/site-branding/og-image")
def site_og_image():
    s = _get_site_setting()
    if not s.og_image_filename:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], s.og_image_filename)


@public_bp.route("/site-branding/frontend-og-image")
def site_frontend_og_image():
    """Serves the frontend-specific OG image (set on the website's
    Branding page). Distinct from /site-branding/og-image which
    serves the backend OG image used on /tspro pages."""
    s = _get_site_setting()
    if not s.frontend_og_image_filename:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], s.frontend_og_image_filename)


@public_bp.route("/site-branding/favicon")
def site_favicon():
    """Serves the TS Pro admin favicon when one was uploaded. Public so
    the sign-in screen and the browser's anonymous fetch can reach it;
    templates fall back to the bundled static favicon.png otherwise."""
    s = _get_site_setting()
    if not s.favicon_filename:
        abort(404)
    response = send_from_directory(current_app.config["UPLOAD_FOLDER"], s.favicon_filename)
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response


@public_bp.route("/site-branding/frontend-favicon")
def site_frontend_favicon():
    """Serves the frontend-specific favicon if one was uploaded. The
    template falls back to the bundled static favicon.png when this
    column is empty."""
    s = _get_site_setting()
    if not s.frontend_favicon_filename:
        abort(404)
    response = send_from_directory(current_app.config["UPLOAD_FOLDER"], s.frontend_favicon_filename)
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response


@public_bp.route("/site-branding/apple-touch-icon")
def site_apple_touch_icon():
    """Serves the admin /tspro home-screen icon when one was uploaded.
    The template falls back to the bundled static asset otherwise. Kept
    on the public blueprint so iOS — which fetches the icon anonymously
    when a visitor taps "Add to Home Screen" — can reach it without an
    auth bounce."""
    s = _get_site_setting()
    if not s.apple_touch_icon_filename:
        abort(404)
    response = send_from_directory(current_app.config["UPLOAD_FOLDER"], s.apple_touch_icon_filename)
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response


@public_bp.route("/site-branding/frontend-apple-touch-icon")
def site_frontend_apple_touch_icon():
    """Serves the public website home-screen icon when one was
    uploaded. Falls back to the bundled static asset otherwise."""
    s = _get_site_setting()
    if not s.frontend_apple_touch_icon_filename:
        abort(404)
    response = send_from_directory(current_app.config["UPLOAD_FOLDER"], s.frontend_apple_touch_icon_filename)
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response


def _public_image_visible(obj):
    """Anonymous visitors may only fetch images belonging to content
    that is actually live on the public site — draft, pending-review,
    and archived items would otherwise be enumerable by walking the
    integer ids of these image routes. Signed-in portal users bypass
    (admins/editors preview pending items in the review UIs).

    Rows that publish their own ``is_publicly_visible`` rule (Post) are
    asked directly, so the answer always matches what the public site
    actually renders. That matters for posts specifically: archiving a
    post moves it to the public /archive rather than hiding it, so the
    blanket is_archived test below used to 404 the featured image of
    every archived post — a broken image on a page the public can read.
    Stories / blog posts have no public archive, so they keep the
    is_archived rule."""
    if getattr(current_user, "is_authenticated", False):
        return True
    own_rule = getattr(obj, "is_publicly_visible", None)
    if own_rule is not None:
        return bool(own_rule)
    return not (
        getattr(obj, "is_draft", False)
        or getattr(obj, "is_archived", False)
        or getattr(obj, "is_pending_review", False)
    )


@public_bp.route("/post-image/<int:pid>")
def post_featured_image(pid):
    """Serve a post's featured image. Public so the public website
    can render link previews even before a visitor signs in."""
    p = db.session.get(Post, pid)
    if not p or not p.featured_image_filename or not _public_image_visible(p):
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], p.featured_image_filename)


@public_bp.route("/post-gallery-image/<int:pid>/<int:idx>")
def post_gallery_image(pid, idx):
    """Serve the ``idx``-th image of a post's gallery. Public so the
    frontend renders gallery thumbnails / lightbox full-size images
    without authentication.

    Supports ``?thumb=<size>`` for postage-stamp tiles — same
    contract the featured-image / story-image routes use. Without
    the param, the full-resolution source is returned. The ``idx``
    is the position in the gallery list (0-based) so renames /
    deletions inside the array shift indices, but the public URL
    shape stays simple."""
    p = db.session.get(Post, pid)
    if not p or not _public_image_visible(p):
        abort(404)
    filenames = p.gallery_filenames
    if idx < 0 or idx >= len(filenames):
        abort(404)
    stored = filenames[idx]
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    thumb_arg = (request.args.get("thumb") or "").strip()
    if thumb_arg:
        from .. import thumbnails

        try:
            size = int(thumb_arg)
        except ValueError:
            size = None
        if size and size in thumbnails.ALLOWED_SIZES:
            thumb_name = thumbnails.ensure_thumb(stored, size, upload_dir=upload_dir)
            if thumb_name:
                resp = send_from_directory(upload_dir, thumb_name)
                resp.headers["Cache-Control"] = "public, max-age=86400"
                return resp
    return send_from_directory(upload_dir, stored)


@public_bp.route("/story-image/<int:sid>")
def story_featured_image(sid):
    """Serve a story's featured image. Public so the public website
    can render the image on /stories and /stories/<slug> without auth.

    Optional ``?thumb=<size>`` query param (sizes in
    ``thumbnails.ALLOWED_SIZES``) returns a fitted-into-<size>x<size>
    thumbnail instead, generated lazily on first request and cached
    next to the source. Lets the admin list + public list templates
    avoid loading multi-MB hero images for postage-stamp tiles."""
    st = db.session.get(Story, sid)
    if not st or not st.featured_image_filename or not _public_image_visible(st):
        abort(404)
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    thumb_arg = (request.args.get("thumb") or "").strip()
    if thumb_arg:
        from .. import thumbnails

        try:
            size = int(thumb_arg)
        except ValueError:
            size = None
        if size and size in thumbnails.ALLOWED_SIZES:
            thumb_name = thumbnails.ensure_thumb(st.featured_image_filename, size, upload_dir=upload_dir)
            if thumb_name:
                resp = send_from_directory(upload_dir, thumb_name)
                # 1-day public cache — thumbs are content-addressed by
                # the (uuid-prefixed) source filename so a content
                # change rolls the URL anyway.
                resp.headers["Cache-Control"] = "public, max-age=86400"
                return resp
    return send_from_directory(upload_dir, st.featured_image_filename)


@public_bp.route("/meeting-logo/<int:mid>")
def public_meeting_logo(mid):
    """Serve a meeting's uploaded logo to anonymous visitors so the public
    meeting detail page can show it. Mirrors post_featured_image."""
    m = db.session.get(Meeting, mid)
    if not m or not m.logo_filename:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], m.logo_filename)


@public_bp.route("/blog-image/<int:bid>")
def blog_post_featured_image(bid):
    """Serve a blog post's featured image. Public so the frontend can
    render the image without auth. Same ``?thumb=<size>`` semantics as
    ``story_featured_image`` for postage-stamp tiles in lists."""
    post = db.session.get(BlogPost, bid)
    if not post or not post.featured_image_filename or not _public_image_visible(post):
        abort(404)
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    thumb_arg = (request.args.get("thumb") or "").strip()
    if thumb_arg:
        from .. import thumbnails

        try:
            size = int(thumb_arg)
        except ValueError:
            size = None
        if size and size in thumbnails.ALLOWED_SIZES:
            thumb_name = thumbnails.ensure_thumb(post.featured_image_filename, size, upload_dir=upload_dir)
            if thumb_name:
                resp = send_from_directory(upload_dir, thumb_name)
                resp.headers["Cache-Control"] = "public, max-age=86400"
                return resp
    return send_from_directory(upload_dir, post.featured_image_filename)
