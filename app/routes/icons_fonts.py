# SPDX-License-Identifier: AGPL-3.0-or-later
"""Custom icons and fonts: icon name, size and color checks, uploads,
Google fonts and the public routes that serve them."""

import os
import re as _re
import uuid

from flask import abort, current_app, flash, jsonify, redirect, request, send_from_directory, url_for
from flask_login import current_user
from werkzeug.utils import secure_filename

from .. import imgcache
from ..icons import icon_names as _icon_names
from ..models import CustomFont, CustomIcon, FrontendNavLink, db
from .core import _get_site_setting, admin_required, bp, public_bp
from .uploads import _delete_upload, _normalize_svg_dimensions, _sanitize_svg

# ---- Mega menu block values (the frontend import) ----

_NAV_LINK_SIZES = {"small", "large"}
_HEX_COLOR_RE = _re.compile(r"^#[0-9a-fA-F]{3,8}$")
_CUSTOM_ICON_RE = _re.compile(r"^custom:(\d+)$")
_ICON_SIZE_MIN = 12
_ICON_SIZE_MAX = 64


def _sanitize_icon_color(raw):
    if not raw:
        return None
    s = raw.strip()
    if not s:
        return None
    return s if _HEX_COLOR_RE.match(s) else None


def _sanitize_icon_name(raw):
    if not raw:
        return None
    s = raw.strip()
    if not s:
        return None
    m = _CUSTOM_ICON_RE.match(s)
    if m:
        cid = int(m.group(1))
        if db.session.get(CustomIcon, cid):
            return s
        return None
    return s if s in _icon_names() else None


def _sanitize_icon_size(raw):
    if raw in (None, ""):
        return None
    try:
        n = int(raw)
    except (TypeError, ValueError):
        return None
    if n < _ICON_SIZE_MIN or n > _ICON_SIZE_MAX:
        return None
    return n


# ---- Custom icon uploads (mega-menu icon picker) ----
_CUSTOM_ICON_MAX_BYTES = 512 * 1024  # 512 KB per icon
_CUSTOM_ICON_EXT_MIME = {".svg": "image/svg+xml", ".png": "image/png"}


def _custom_icon_json(ci):
    return {
        "id": ci.id,
        "name": ci.name,
        "mime_type": ci.mime_type,
        "url": f"/pub/icon/{ci.id}",
        "ref": f"custom:{ci.id}",
    }


@bp.route("/frontend/custom-icons.json")
@admin_required
def frontend_custom_icons_list():
    rows = CustomIcon.query.order_by(CustomIcon.created_at.desc()).all()
    return jsonify(icons=[_custom_icon_json(ci) for ci in rows])


@bp.route("/frontend/custom-icon/upload", methods=["POST"])
@admin_required
def frontend_custom_icon_upload():
    uploaded = request.files.get("icon")
    if not uploaded or not uploaded.filename:
        return jsonify(ok=False, error="No file uploaded"), 400
    original = secure_filename(uploaded.filename) or "icon"
    ext = os.path.splitext(original)[1].lower()
    if ext not in _CUSTOM_ICON_EXT_MIME:
        return jsonify(ok=False, error="Only SVG and PNG icons are allowed"), 400
    data = uploaded.read(_CUSTOM_ICON_MAX_BYTES + 1)
    if len(data) > _CUSTOM_ICON_MAX_BYTES:
        return jsonify(ok=False, error="Icon is larger than 512 KB"), 400
    if ext == ".svg":
        data = _sanitize_svg(data)
        data = _normalize_svg_dimensions(data)
    stored = f"{uuid.uuid4().hex}{ext}"
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], stored)
    with open(path, "wb") as f:
        f.write(data)
    name = os.path.splitext(original)[0][:120] or "icon"
    ci = CustomIcon(
        name=name,
        stored_filename=stored,
        mime_type=_CUSTOM_ICON_EXT_MIME[ext],
        size_bytes=len(data),
        uploaded_by=getattr(current_user, "id", None),
    )
    db.session.add(ci)
    imgcache.note_image_change()  # bust cached icon URLs
    db.session.commit()
    return jsonify(ok=True, icon=_custom_icon_json(ci))


@bp.route("/frontend/custom-icon/<int:cid>/delete", methods=["POST"])
@admin_required
def frontend_custom_icon_delete(cid):
    ci = db.session.get(CustomIcon, cid) or abort(404)
    ref = f"custom:{cid}"
    # Clear any nav-link references so we don't leave dangling pointers.
    FrontendNavLink.query.filter_by(icon_before=ref).update(
        {"icon_before": None, "icon_before_color": None, "icon_before_size": None}
    )
    FrontendNavLink.query.filter_by(icon_after=ref).update(
        {"icon_after": None, "icon_after_color": None, "icon_after_size": None}
    )
    _delete_upload(ci.stored_filename)
    db.session.delete(ci)
    db.session.commit()
    return jsonify(ok=True)


@public_bp.route("/pub/icon/<int:cid>")
def public_custom_icon(cid):
    ci = db.session.get(CustomIcon, cid)
    if not ci:
        abort(404)
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    path = os.path.join(upload_dir, ci.stored_filename)
    if not os.path.isfile(path):
        abort(404)
    response = send_from_directory(upload_dir, ci.stored_filename, mimetype=ci.mime_type)
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response


# ---- Custom fonts (uploaded files + Google Fonts links) ----

_CUSTOM_FONT_MAX_BYTES = 4 * 1024 * 1024  # 4 MB
_CUSTOM_FONT_EXT_MIME = {
    ".ttf": "font/ttf",
    ".otf": "font/otf",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
}


def _clear_font_overrides_for(fid):
    """Remove any heading/body role override that pointed at this font so a
    deleted font doesn't leave the public site rendering an unknown family."""
    import json as _json

    s = _get_site_setting()
    raw = (s.frontend_fonts_json or "").strip()
    if not raw:
        return
    try:
        ov = _json.loads(raw)
    except (ValueError, TypeError):
        return
    ref = f"custom:{fid}"
    changed = False
    for role in list(ov.keys()):
        if ov[role] == ref:
            del ov[role]
            changed = True
    if changed:
        s.frontend_fonts_json = _json.dumps(ov) if ov else None


@bp.route("/frontend/custom-font/upload", methods=["POST"])
@admin_required
def frontend_custom_font_upload():
    uploaded = request.files.get("font")
    if not uploaded or not uploaded.filename:
        flash("No font file uploaded", "error")
        return redirect(url_for("main.frontend_fonts_icons"))
    original = secure_filename(uploaded.filename) or "font"
    ext = os.path.splitext(original)[1].lower()
    if ext not in _CUSTOM_FONT_EXT_MIME:
        flash("Only TTF, OTF, WOFF, and WOFF2 fonts are allowed", "error")
        return redirect(url_for("main.frontend_fonts_icons"))
    data = uploaded.read(_CUSTOM_FONT_MAX_BYTES + 1)
    if len(data) > _CUSTOM_FONT_MAX_BYTES:
        flash("Font is larger than 4 MB", "error")
        return redirect(url_for("main.frontend_fonts_icons"))
    stored = f"{uuid.uuid4().hex}{ext}"
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], stored)
    with open(path, "wb") as f:
        f.write(data)
    base = os.path.splitext(original)[0][:120] or "Font"
    name = (request.form.get("name") or "").strip()[:120] or base
    family = (request.form.get("family") or "").strip()[:120] or base
    cf = CustomFont(
        name=name,
        family=family,
        source="upload",
        stored_filename=stored,
        mime_type=_CUSTOM_FONT_EXT_MIME[ext],
        size_bytes=len(data),
        uploaded_by=getattr(current_user, "id", None),
    )
    db.session.add(cf)
    db.session.commit()
    flash(f"Font '{name}' uploaded", "success")
    return redirect(url_for("main.frontend_fonts_icons"))


@bp.route("/frontend/custom-font/google", methods=["POST"])
@admin_required
def frontend_custom_font_google():
    """Add a font from a Google Fonts CSS URL. We do NOT serve anything
    from Google at runtime — we fetch the CSS, download every referenced
    woff2 binary to local storage, rewrite the @font-face src URLs to
    point at our own /site-branding/font-asset/<name> route, and persist
    the rewritten CSS as the CustomFont's stored file."""
    import json as _json

    import requests as _requests

    url = (request.form.get("google_url") or "").strip()
    if not url.startswith("https://fonts.googleapis.com/"):
        flash("Paste a Google Fonts CSS URL (https://fonts.googleapis.com/…)", "error")
        return redirect(url_for("main.frontend_fonts_icons"))
    if len(url) > 500:
        flash("Google Fonts URL is too long (max 500 chars)", "error")
        return redirect(url_for("main.frontend_fonts_icons"))
    m = _re.search(r"family=([^&:]+)", url)
    if not m:
        flash("Couldn't parse a font family from that URL", "error")
        return redirect(url_for("main.frontend_fonts_icons"))
    family = m.group(1).replace("+", " ").strip()[:120] or "Font"
    name = (request.form.get("name") or "").strip()[:120] or family

    # Pretend to be a modern browser so Google's CSS endpoint serves the
    # woff2 variant rather than the ttf-fallback for ancient browsers.
    ua = "Mozilla/5.0 (X11; Linux x86_64; rv:120.0) Gecko/20100101 Firefox/120.0"
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    try:
        css_resp = _requests.get(url, headers={"User-Agent": ua}, timeout=15)
        css_resp.raise_for_status()
        css_text = css_resp.text
    except Exception as e:  # noqa: BLE001
        flash(f"Couldn't fetch the Google Fonts CSS: {e}", "error")
        return redirect(url_for("main.frontend_fonts_icons"))

    # Find every gstatic font URL referenced by the CSS. There's typically
    # one per @font-face block; multi-weight families produce several.
    font_urls = list(dict.fromkeys(_re.findall(r"url\((https://fonts\.gstatic\.com/[^)\s]+)\)", css_text)))
    if not font_urls:
        flash("Google Fonts CSS didn't reference any font files — try a different URL.", "error")
        return redirect(url_for("main.frontend_fonts_icons"))

    asset_files = []
    total_bytes = 0
    try:
        for furl in font_urls:
            ext = os.path.splitext(furl.split("?", 1)[0])[1].lower() or ".woff2"
            if ext not in (".woff2", ".woff", ".ttf", ".otf"):
                ext = ".woff2"
            stored = f"{uuid.uuid4().hex}{ext}"
            r = _requests.get(furl, headers={"User-Agent": ua}, timeout=20)
            r.raise_for_status()
            data = r.content
            if len(data) > _CUSTOM_FONT_MAX_BYTES:
                raise ValueError(f"font file from {furl} exceeds 4 MB limit")
            with open(os.path.join(upload_dir, stored), "wb") as f:
                f.write(data)
            asset_files.append({"url": furl, "stored": stored})
            total_bytes += len(data)
            css_text = css_text.replace(
                furl,
                url_for("public.site_custom_font_asset", asset=stored, _external=False),
            )
    except Exception as e:  # noqa: BLE001
        # Roll back any partially-saved binaries before bailing.
        for af in asset_files:
            _delete_upload(af["stored"])
        flash(f"Couldn't download a font file: {e}", "error")
        return redirect(url_for("main.frontend_fonts_icons"))

    # Persist the rewritten CSS as the CustomFont's primary stored file.
    css_stored = f"{uuid.uuid4().hex}.css"
    with open(os.path.join(upload_dir, css_stored), "w", encoding="utf-8") as f:
        f.write(css_text)
    total_bytes += len(css_text.encode("utf-8"))

    cf = CustomFont(
        name=name,
        family=family,
        source="google",
        google_url=url,
        stored_filename=css_stored,
        asset_files_json=_json.dumps([af["stored"] for af in asset_files]),
        mime_type="text/css",
        size_bytes=total_bytes,
        uploaded_by=getattr(current_user, "id", None),
    )
    db.session.add(cf)
    db.session.commit()
    flash(
        f"Font '{name}' downloaded and installed locally ({len(asset_files)} file{'s' if len(asset_files) != 1 else ''}, {round(total_bytes / 1024)} KB).",
        "success",
    )
    return redirect(url_for("main.frontend_fonts_icons"))


@bp.route("/frontend/custom-font/<int:fid>/delete", methods=["POST"])
@admin_required
def frontend_custom_font_delete(fid):
    import json as _json

    cf = db.session.get(CustomFont, fid) or abort(404)
    _clear_font_overrides_for(fid)
    if cf.stored_filename:
        _delete_upload(cf.stored_filename)
    if cf.asset_files_json:
        try:
            for stored in _json.loads(cf.asset_files_json):
                if stored:
                    _delete_upload(stored)
        except (ValueError, TypeError):
            pass
    db.session.delete(cf)
    db.session.commit()
    flash("Font deleted", "success")
    return redirect(url_for("main.frontend_fonts_icons"))


_FONT_ASSET_EXTS = {".woff2", ".woff", ".ttf", ".otf", ".css"}


@public_bp.route("/pub/font/<int:fid>")
def public_custom_font(fid):
    """Serves the primary stored file for a CustomFont:
    - source=upload: the font binary (TTF/OTF/WOFF/WOFF2)
    - source=google: the rewritten CSS file with @font-face blocks
      referencing locally-stored binaries (served by site_custom_font_asset)
    """
    cf = db.session.get(CustomFont, fid)
    if not cf or not cf.stored_filename:
        abort(404)
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    path = os.path.join(upload_dir, cf.stored_filename)
    if not os.path.isfile(path):
        abort(404)
    mimetype = cf.mime_type or ("text/css" if cf.source == "google" else None)
    response = send_from_directory(upload_dir, cf.stored_filename, mimetype=mimetype)
    response.headers["Cache-Control"] = "public, max-age=86400"
    response.headers["Access-Control-Allow-Origin"] = "*"
    return response


@public_bp.route("/site-branding/font-asset/<asset>")
def site_custom_font_asset(asset):
    """Serves the locally-cached font binaries that Google-Fonts CustomFonts
    point at. We validate the filename extension and check that the asset
    is referenced by some CustomFont.asset_files_json so this can't be
    used to read arbitrary files out of the uploads directory."""
    import json as _json

    name = secure_filename(asset)
    if not name or os.path.splitext(name)[1].lower() not in _FONT_ASSET_EXTS:
        abort(404)
    # Confirm this filename was registered as a font asset by some CustomFont.
    rows = CustomFont.query.filter(CustomFont.asset_files_json.isnot(None)).all()
    referenced = False
    for cf in rows:
        try:
            if name in (_json.loads(cf.asset_files_json) or []):
                referenced = True
                break
        except (ValueError, TypeError):
            continue
    if not referenced:
        abort(404)
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    path = os.path.join(upload_dir, name)
    if not os.path.isfile(path):
        abort(404)
    response = send_from_directory(upload_dir, name)
    response.headers["Cache-Control"] = "public, max-age=86400"
    response.headers["Access-Control-Allow-Origin"] = "*"
    return response
