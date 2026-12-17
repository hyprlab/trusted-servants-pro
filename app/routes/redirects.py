# SPDX-License-Identifier: AGPL-3.0-or-later
"""The 404 page settings, URL redirects and slug history."""

from flask import abort, flash, redirect, render_template, request, url_for

from ..models import BlogPost, EntitySlugHistory, Meeting, Page, Post, Story, UrlRedirect, db
from .core import _get_site_setting, admin_required, bp
from .slugs import _normalize_slug
from .uploads import _cleanup_retired_asset, _save_upload


@bp.route("/frontend/404")
@admin_required
def frontend_404():
    """Customize the public 404 page (heading, subheading, CTA, illustration).
    Sensible defaults render when fields are blank — see frontend/404.html."""
    s = _get_site_setting()
    return render_template("frontend_404.html", site=s)


@bp.route("/frontend/404/save", methods=["POST"])
@admin_required
def frontend_404_save():
    s = _get_site_setting()
    s.frontend_404_heading = (request.form.get("frontend_404_heading") or "").strip()[:200] or None
    s.frontend_404_subheading = (request.form.get("frontend_404_subheading") or "").strip() or None
    s.frontend_404_cta_label = (request.form.get("frontend_404_cta_label") or "").strip()[:120] or None
    s.frontend_404_cta_url = (request.form.get("frontend_404_cta_url") or "").strip()[:500] or None
    if "frontend_404_switches" in request.form:
        s.frontend_404_show_sub = request.form.get("frontend_404_show_sub") == "1"
        s.frontend_404_show_art = request.form.get("frontend_404_show_art") == "1"
        s.frontend_404_show_home = request.form.get("frontend_404_show_home") == "1"
    if request.form.get("clear_404_image") == "1":
        old = s.frontend_404_image_filename
        s.frontend_404_image_filename = None
        _cleanup_retired_asset(old)
    uploaded = request.files.get("frontend_404_image")
    if uploaded and uploaded.filename:
        old = s.frontend_404_image_filename
        stored, _original = _save_upload(uploaded)
        s.frontend_404_image_filename = stored
        if old and old != stored:
            _cleanup_retired_asset(old)
    db.session.commit()
    flash("404 page saved", "success")
    return redirect(url_for("main.frontend_404"))


@bp.route("/frontend/redirects")
@admin_required
def frontend_redirects():
    """Central redirects control panel. Two sections:

    1. **Manual redirects** (`UrlRedirect`) — admin-curated path → URL
       mappings; the public `_url_redirect_handler` (in `app/setup/request_hooks.py`)
       walks this table on every incoming request and 301s on match.
    2. **Auto-logged slug renames** (`EntitySlugHistory`) — appended
       whenever a published post / story / blog / meeting / page slug
       changes. The detail-page routes use `(entity_type, old_slug)`
       to look up the entity and redirect to its current canonical
       URL. Editable + deletable from this panel so admins don't
       have to hop into each entity's edit page just to tweak a
       legacy URL alias.
    """
    s = _get_site_setting()
    rows = UrlRedirect.query.order_by(UrlRedirect.source_path.asc()).all()
    history = EntitySlugHistory.query.order_by(
        EntitySlugHistory.changed_at.desc(), EntitySlugHistory.id.desc()
    ).all()
    # Resolve entity titles + current canonical slugs in batch so the
    # template doesn't trigger N queries inside the loop. For each
    # entity_type we collect the referenced ids, fetch them in one
    # round-trip, and stash a simple {(type, id): {title, slug}} map.
    by_type = {}
    for h in history:
        by_type.setdefault(h.entity_type, set()).add(h.entity_id)
    entity_lookup = {}
    type_models = {
        "meeting": (Meeting, "name"),
        "post": (Post, "title"),
        "story": (Story, "title"),
        "blog": (BlogPost, "title"),
        "page": (Page, "title"),
    }
    for ent_type, ids in by_type.items():
        model_label = type_models.get(ent_type)
        if not model_label:
            continue
        Model, title_attr = model_label
        rows_q = Model.query.filter(Model.id.in_(ids)).all()
        for r in rows_q:
            slug = getattr(r, "public_slug", None) or getattr(r, "slug", None)
            entity_lookup[(ent_type, r.id)] = {
                "title": getattr(r, title_attr, "") or f"#{r.id}",
                "slug": slug,
                "url": _history_entity_url(ent_type, r, slug),
            }
    return render_template(
        "frontend_redirects.html", site=s, redirects=rows, slug_history=history, entity_lookup=entity_lookup
    )


def _history_entity_url(ent_type, obj, slug):
    """Current public address of a renamed item; its old slug works
    under the same section, so the Redirects page shows both there."""
    if not slug:
        return ""
    if ent_type == "post":
        from ..frontend import _post_url

        return _post_url(obj)
    prefix = {"meeting": "/meetings/", "story": "/stories/", "blog": "/blog/"}.get(ent_type, "/")
    return prefix + slug


def _normalize_redirect_pair(src, tgt):
    """Shared validation for both the full Redirects admin page and the
    inline Watchtower 404s modal. Returns ``(src, tgt, error)`` where
    ``error`` is ``None`` on success or a user-facing message on
    failure. Wildcard rules: source may end in ``/*`` (matches any
    path under that prefix and lands them all on the literal target);
    ``*`` is not allowed anywhere else in either field."""
    src = (src or "").strip()
    tgt = (tgt or "").strip()
    if not src or not tgt:
        return src, tgt, "Both source and target are required."
    if not src.startswith("/"):
        src = "/" + src
    src = src[:2000]
    tgt = tgt[:2000]
    # The admin portal, its assets and the public asset paths never
    # redirect: a rule over /tspro could lock every admin out.
    for reserved in ("/tspro", "/static", "/pub"):
        if src == reserved or src.startswith(reserved + "/") or src == reserved + "*":
            return (
                src,
                tgt,
                (f"Paths under {reserved}/ can't be redirected: they belong to TS Pro admin or its files."),
            )
    # Wildcard validation. The only place `*` is allowed is the very
    # end of the source as `/*`. No wildcards in the target — every
    # match lands on the literal URL.
    if "*" in tgt:
        return src, tgt, "Wildcards (*) aren't allowed in the target."
    is_wild = src.endswith("/*")
    if "*" in src and not is_wild:
        return src, tgt, ("Wildcard must be a trailing /*, e.g. /swag/* — * isn't allowed elsewhere.")
    if is_wild:
        prefix = src[:-2]  # strip "/*"
        if not prefix or prefix == "":
            return src, tgt, "Wildcard needs at least one path segment, e.g. /swag/*."
        # A target that falls under the wildcard prefix would create
        # an infinite redirect loop (every retry re-matches).
        if tgt == prefix or tgt.startswith(prefix + "/"):
            return (
                src,
                tgt,
                (f"Target falls under the wildcard prefix ({prefix}/) — that would loop forever."),
            )
    if src == tgt:
        return src, tgt, "Source and target can't be the same path."
    return src, tgt, None


@bp.route("/frontend/redirects/save", methods=["POST"])
@admin_required
def frontend_redirects_save():
    """Create OR update a redirect. The presence of `redirect_id`
    decides which path: empty → create, set → update by id."""
    rid_raw = (request.form.get("redirect_id") or "").strip()
    src, tgt, err = _normalize_redirect_pair(request.form.get("source_path"), request.form.get("target_path"))
    if err:
        flash(err, "danger")
        return redirect(url_for("main.frontend_redirects"))
    if rid_raw:
        try:
            rid = int(rid_raw)
        except ValueError:
            abort(400)
        row = db.session.get(UrlRedirect, rid) or abort(404)
        if row.source_path != src:
            dup = UrlRedirect.query.filter(UrlRedirect.source_path == src, UrlRedirect.id != rid).first()
            if dup:
                flash(f"Source path “{src}” already redirects elsewhere.", "danger")
                return redirect(url_for("main.frontend_redirects"))
        row.source_path = src
        row.target_path = tgt
        flash(f"Updated redirect for {src}", "success")
    else:
        if UrlRedirect.query.filter_by(source_path=src).first():
            flash(f"Source path “{src}” already redirects elsewhere.", "danger")
            return redirect(url_for("main.frontend_redirects"))
        db.session.add(UrlRedirect(source_path=src, target_path=tgt))
        flash(f"Added redirect: {src} → {tgt}", "success")
    db.session.commit()
    return redirect(url_for("main.frontend_redirects"))


@bp.route("/frontend/redirects/<int:rid>/delete", methods=["POST"])
@admin_required
def frontend_redirects_delete(rid):
    row = db.session.get(UrlRedirect, rid) or abort(404)
    src = row.source_path
    db.session.delete(row)
    db.session.commit()
    flash(f"Deleted redirect for {src}", "success")
    return redirect(url_for("main.frontend_redirects"))


@bp.route("/frontend/redirects/slug-history/<int:hid>/save", methods=["POST"])
@admin_required
def frontend_slug_history_save(hid):
    """Edit an auto-logged slug-rename row. Admins can adjust the
    `old_slug` (the legacy URL pattern that should redirect) and the
    `new_slug` (informational, also used as the redirect display).
    Validation: slugs must be non-empty and slug-shaped (lowercase,
    digits, hyphens). Uniqueness within `(entity_type, old_slug)` is
    enforced — an `old_slug` collision would silently shadow the
    other row's redirect."""
    row = db.session.get(EntitySlugHistory, hid) or abort(404)
    old = (request.form.get("old_slug") or "").strip().lower()
    # The new slug is a record of the rename, shown read-only.
    new = (request.form.get("new_slug") or row.new_slug or "").strip().lower()
    if not old or not new:
        flash("The old address is required.", "danger")
        return redirect(url_for("main.frontend_redirects"))
    norm_old = _normalize_slug(old)
    norm_new = _normalize_slug(new)
    if not norm_old or not norm_new:
        flash("Addresses use lowercase letters, digits and hyphens only.", "danger")
        return redirect(url_for("main.frontend_redirects"))
    if norm_old != row.old_slug:
        # Uniqueness check on (entity_type, old_slug) so the redirect
        # lookup stays deterministic.
        dup = EntitySlugHistory.query.filter(
            EntitySlugHistory.entity_type == row.entity_type,
            EntitySlugHistory.old_slug == norm_old,
            EntitySlugHistory.id != row.id,
        ).first()
        if dup:
            flash(f"“{norm_old}” already leads to another item of this kind.", "danger")
            return redirect(url_for("main.frontend_redirects"))
    row.old_slug = norm_old[:255]
    row.new_slug = norm_new[:255]
    db.session.commit()
    flash("Old address updated.", "success")
    return redirect(url_for("main.frontend_redirects"))


@bp.route("/frontend/redirects/slug-history/<int:hid>/delete", methods=["POST"])
@admin_required
def frontend_slug_history_delete(hid):
    """Delete an auto-logged slug-rename row. After deletion, requests
    to the old slug will 404 (or hit a real route if one exists).
    The entity's current canonical slug is unaffected."""
    row = db.session.get(EntitySlugHistory, hid) or abort(404)
    old = row.old_slug
    db.session.delete(row)
    db.session.commit()
    flash(f"The old address {old} no longer redirects.", "success")
    return redirect(url_for("main.frontend_redirects"))
