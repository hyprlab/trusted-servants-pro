# SPDX-License-Identifier: AGPL-3.0-or-later
"""Frontend settings screens: design, caching, the MCP server and its
tokens, and cookie compliance."""

import json
from datetime import datetime

from flask import abort, flash, redirect, render_template, request, session, url_for
from flask_login import current_user

from .. import imgcache
from ..models import Page, db
from .core import _get_site_setting, admin_required, bp
from .footer import _save_footer_appearance
from .header_nav import (
    _all_fonts_list,
    _font_overrides,
    _font_theme_defaults,
    _save_header_appearance,
    _save_mega_appearance,
)
from .slugs import _normalize_slug


@bp.route("/frontend/design")
@admin_required
def frontend_design():
    """Site-wide design tokens (colors, spacing, buttons, links, text).
    Theme provides defaults; this page lets the admin override any
    subset. Empty inputs fall through to the theme default."""
    from ..design import design_studio_data
    from ..frontend import MEGAMENU_TEMPLATES

    s = _get_site_setting()
    # The mega menu style follows the theme; each style reads a different
    # subset of the panel settings, so the Mega menu tab marks the rest.
    mm_key = s.frontend_megamenu_template or "recovery-blue"
    mm = next((t for t in MEGAMENU_TEMPLATES if t["key"] == mm_key), MEGAMENU_TEMPLATES[1])
    mm_kind = mm["partial"].rsplit("/", 1)[-1].removesuffix(".html")
    from ..frontend import FOOTER_SURFACE_THEMES, HEADER_TEMPLATES, THEMES, UTILITY_BAR_COLOR_MODES
    from ..widths import site_container_max, width_usage

    theme_key = s.frontend_theme or "classic"
    theme_name = next((t["name"] for t in THEMES if t["key"] == theme_key), theme_key)
    hdr_key = s.frontend_header_template or "classic"
    hdr_name = next((t["name"] for t in HEADER_TEMPLATES if t["key"] == hdr_key), hdr_key)
    return render_template(
        "frontend_design.html",
        site=s,
        ds=design_studio_data(s),
        mm_name=mm["name"],
        mm_kind=mm_kind,
        width_usage=width_usage(s),
        site_px=site_container_max(s),
        theme_name=theme_name,
        hdr_name=hdr_name,
        ub_modes=UTILITY_BAR_COLOR_MODES.get(theme_key, ()),
        footer_surface_follows=theme_key in FOOTER_SURFACE_THEMES,
        all_font_options=_all_fonts_list(),
        font_overrides=_font_overrides(s),
        font_theme_defaults=_font_theme_defaults(theme_key),
    )


@bp.route("/frontend/design/save", methods=["POST"])
@admin_required
def frontend_design_save():
    """Persist design overrides as JSON. Each form field is named
    ``design_<token_key>``; invalid or empty inputs are dropped so the
    theme default kicks in for that token."""
    import json as _json

    from ..design import parse_design_form

    s = _get_site_setting()
    overrides = parse_design_form(request.form)
    s.frontend_design_json = _json.dumps(overrides) if overrides else None
    if request.form.get("mega_appearance") == "1":
        _save_mega_appearance(s, request.form)
    if request.form.get("header_appearance") == "1":
        _save_header_appearance(s, request.form)
    if request.form.get("footer_appearance") == "1":
        _save_footer_appearance(s, request.form)
    if request.form.get("fonts_present") == "1":
        from ..fonts import ROLES, font_by_key

        fonts = {}
        for role in ROLES:
            v = (request.form.get("font_" + role) or "").strip().lower()
            if v and font_by_key(v):
                fonts[role] = v
        s.frontend_fonts_json = json.dumps(fonts) if fonts else None
    db.session.commit()
    flash("Design saved", "success")
    return redirect(url_for("main.frontend_design"))


@bp.route("/frontend/default-theme", methods=["POST"])
@admin_required
def frontend_default_theme_save():
    """Persist the public site's default appearance mode for first-time
    visitors. Validation: only 'light' / 'dark' / 'system' accepted; any
    other value coerces to 'system' (matches the column default). A
    returning visitor's localStorage wins over this server default — see
    the bootstrap script in templates/frontend/base.html."""
    s = _get_site_setting()
    raw = (request.form.get("frontend_default_theme") or "").strip().lower()
    s.frontend_default_theme = raw if raw in ("light", "dark", "system") else "system"
    db.session.commit()
    flash("Default theme saved", "success")
    return redirect(url_for("main.frontend_design"))


@bp.route("/frontend/design/reset", methods=["POST"])
@admin_required
def frontend_design_reset():
    """Clear every override so the active theme's defaults take over."""
    s = _get_site_setting()
    s.frontend_design_json = None
    db.session.commit()
    flash("Design reset to theme defaults", "success")
    return redirect(url_for("main.frontend_design"))


# ── Website → Caching ────────────────────────────────────────────
# Cache-lifetime presets offered in the panel (label, seconds). Custom
# values from a tampered POST are clamped, not trusted.
_CACHE_TTL_PRESETS = (
    ("1 hour", 3600),
    ("6 hours", 21600),
    ("12 hours", 43200),
    ("1 day", 86400),
    ("7 days", 604800),
    ("30 days", 2592000),
    ("1 year", 31536000),
)
_CACHE_TTL_MIN = 60
_CACHE_TTL_MAX = 31536000


def _coerce_ttl(raw, default):
    """Parse a max-age form value to a sane integer second count."""
    try:
        v = int(str(raw).strip())
    except (TypeError, ValueError):
        return default
    return max(_CACHE_TTL_MIN, min(_CACHE_TTL_MAX, v))


def _fmt_bytes(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


@bp.route("/frontend/caching")
@admin_required
def frontend_caching():
    """Frontend asset caching control panel. See app/imgcache.py."""
    s = _get_site_setting()
    thumb_count, thumb_bytes = imgcache.thumb_stats()
    return render_template(
        "frontend_caching.html",
        site=s,
        ttl_presets=_CACHE_TTL_PRESETS,
        thumb_count=thumb_count,
        thumb_size=_fmt_bytes(thumb_bytes),
        static_token=imgcache.static_token(),
    )


@bp.route("/frontend/caching/save", methods=["POST"])
@admin_required
def frontend_caching_save():
    """Persist caching toggles/lifetimes. Booleans default off when their
    checkbox is absent from the POST."""
    s = _get_site_setting()
    s.media_cache_enabled = request.form.get("media_cache_enabled") == "1"
    s.media_cache_immutable = request.form.get("media_cache_immutable") == "1"
    s.media_cache_static_assets = request.form.get("media_cache_static_assets") == "1"
    s.media_cache_autobump = request.form.get("media_cache_autobump") == "1"
    s.media_cache_max_age = _coerce_ttl(
        request.form.get("media_cache_max_age"), s.media_cache_max_age or 604800
    )
    s.media_cache_static_max_age = _coerce_ttl(
        request.form.get("media_cache_static_max_age"), s.media_cache_static_max_age or 2592000
    )
    db.session.commit()
    imgcache.invalidate()
    flash("Caching settings saved", "success")
    return redirect(url_for("main.frontend_caching"))


@bp.route("/frontend/caching/clear", methods=["POST"])
@admin_required
def frontend_caching_clear():
    """Force every visitor to refetch images now by advancing the bust
    token (a new ?v= on every image URL)."""
    imgcache.clear_cache()
    flash("Every image has a new address. Visitors download them again on their next visit.", "success")
    return redirect(url_for("main.frontend_caching"))


@bp.route("/frontend/caching/thumbnails/clear", methods=["POST"])
@admin_required
def frontend_caching_thumbnails_clear():
    """Delete generated thumbnail files from disk; they regenerate lazily
    on the next request."""
    removed = imgcache.clear_thumbnails()
    flash(
        f"Deleted {removed} thumbnail{'' if removed == 1 else 's'}. They are made again as pages need them.",
        "success",
    )
    return redirect(url_for("main.frontend_caching"))


# ── Agent access (built-in MCP server, app/mcp/) ─────────────────────


def _mcp_endpoint_url(s):
    base = (s.site_url or "").strip()
    if not base.startswith(("http://", "https://")):
        base = request.host_url
    return base.rstrip("/") + "/tspro/mcp"


@bp.route("/frontend/mcp")
@admin_required
def frontend_mcp():
    """Agent access: turn the MCP server on, make and revoke tokens, and
    see every change agents made."""
    from ..models import ActivityLog, McpToken

    s = _get_site_setting()
    tokens = McpToken.query.order_by(McpToken.revoked_at.isnot(None), McpToken.created_at.desc()).all()
    changes = (
        ActivityLog.query.filter(ActivityLog.action.like("mcp.%"))
        .order_by(ActivityLog.created_at.desc())
        .limit(50)
        .all()
    )
    return render_template(
        "frontend_mcp.html",
        site=s,
        tokens=tokens,
        changes=changes,
        access_levels=McpToken.ACCESS_LEVELS,
        new_token=session.pop("mcp_new_token", None),
        endpoint=_mcp_endpoint_url(s),
    )


@bp.route("/frontend/mcp/save", methods=["POST"])
@admin_required
def frontend_mcp_save():
    from .. import activity

    s = _get_site_setting()
    s.mcp_enabled = request.form.get("mcp_enabled") == "1"
    db.session.commit()
    activity.log("mcp.access", summary="Turned the MCP server " + ("on" if s.mcp_enabled else "off"))
    flash("MCP server turned " + ("on" if s.mcp_enabled else "off"), "success")
    return redirect(url_for("main.frontend_mcp"))


@bp.route("/frontend/mcp/tokens/new", methods=["POST"])
@admin_required
def frontend_mcp_token_new():
    from .. import activity
    from ..models import McpToken

    name = (request.form.get("name") or "").strip()[:120]
    access = (request.form.get("access") or "write").strip()
    if not name:
        flash("Name the token after the agent that will use it.", "danger")
        return redirect(url_for("main.frontend_mcp"))
    if access not in {k for k, _ in McpToken.ACCESS_LEVELS}:
        access = "write"
    row, raw = McpToken.mint(current_user, name, access)
    db.session.add(row)
    db.session.commit()
    activity.log(
        "mcp.access", summary=f"Made MCP token “{name}” ({access})", entity_type="mcp_token", entity_id=row.id
    )
    # Shown once, on the next page load, then gone: only its hash is kept.
    session["mcp_new_token"] = {"id": row.id, "name": name, "token": raw}
    return redirect(url_for("main.frontend_mcp"))


@bp.route("/frontend/mcp/tokens/<int:tid>/revoke", methods=["POST"])
@admin_required
def frontend_mcp_token_revoke(tid):
    from .. import activity
    from ..models import McpToken

    row = db.session.get(McpToken, tid) or abort(404)
    if row.revoked_at is None:
        row.revoked_at = datetime.utcnow()
        db.session.commit()
        activity.log(
            "mcp.access", summary=f"Revoked MCP token “{row.name}”", entity_type="mcp_token", entity_id=row.id
        )
        flash(f"Token “{row.name}” revoked. Agents using it are signed out at once.", "success")
    return redirect(url_for("main.frontend_mcp"))


# ── Cookie & privacy compliance ───────────────────────────────────────

_COOKIE_MODES = ("notice", "consent", "strict")
_COOKIE_POSITIONS = ("bottom-bar", "bottom-left", "bottom-right", "modal")


@bp.route("/frontend/cookie-compliance")
@admin_required
def frontend_cookie_compliance():
    """Admin page for the cookie banner: on/off, what visitors are asked,
    its wording and position, and the privacy policy it links (a Page or
    an external URL). Region presets fill the form client-side.
    See ``app/cookie_compliance.py`` for region inference + presets +
    starter policy templates."""
    from .. import cookie_compliance as cc

    s = _get_site_setting()
    # Only pages the banner can link to (a private page gives no link),
    # plus the linked page itself, which may still be a draft.
    from sqlalchemy import and_ as _and
    from sqlalchemy import or_ as _or

    _linked = s.cookie_compliance_policy_page_id or 0
    pages = (
        Page.for_site(s)
        .filter(_or(_and(Page.is_published.is_(True), Page.is_private.is_(False)), Page.id == _linked))
        .order_by(Page.title.asc())
        .all()
    )
    return render_template(
        "frontend_cookie_compliance.html",
        site=s,
        pages=pages,
        presets=cc.REGION_PRESETS,
        policy_templates=[{"key": k, "label": v[1]} for k, v in cc.POLICY_TEMPLATES.items()],
        modes=_COOKIE_MODES,
        positions=_COOKIE_POSITIONS,
    )


@bp.route("/frontend/cookie-compliance/save", methods=["POST"])
@admin_required
def frontend_cookie_compliance_save():
    """Persist the cookie-compliance settings. Booleans default off when
    their checkbox is absent from the POST. Enum fields are validated
    against the small whitelists above; anything else falls back to the
    current value so a bad form post can't poison the DB."""
    s = _get_site_setting()
    s.cookie_compliance_enabled = request.form.get("cookie_compliance_enabled") == "1"
    mode = (request.form.get("cookie_compliance_mode") or "").strip()
    if mode in _COOKIE_MODES:
        s.cookie_compliance_mode = mode
    s.cookie_compliance_auto_region = request.form.get("cookie_compliance_auto_region") == "1"
    pos = (request.form.get("cookie_compliance_position") or "").strip()
    if pos in _COOKIE_POSITIONS:
        s.cookie_compliance_position = pos
    s.cookie_compliance_title = (request.form.get("cookie_compliance_title") or "").strip()[:200] or None
    s.cookie_compliance_body = (request.form.get("cookie_compliance_body") or "").strip() or None
    s.cookie_compliance_accept_label = (request.form.get("cookie_compliance_accept_label") or "").strip()[
        :60
    ] or None
    s.cookie_compliance_reject_label = (request.form.get("cookie_compliance_reject_label") or "").strip()[
        :60
    ] or None
    s.cookie_compliance_more_label = (request.form.get("cookie_compliance_more_label") or "").strip()[
        :60
    ] or None
    # Privacy policy linkage: either pick an existing Page or paste an
    # external URL. We allow both stored simultaneously (admin might want
    # to switch back) but the banner prefers the internal Page when both
    # are set — internal links survive site moves better.
    page_id_raw = (request.form.get("cookie_compliance_policy_page_id") or "").strip()
    if page_id_raw:
        try:
            pid = int(page_id_raw)
            if Page.query.get(pid):
                s.cookie_compliance_policy_page_id = pid
        except ValueError:
            pass
    else:
        s.cookie_compliance_policy_page_id = None
    ext = (request.form.get("cookie_compliance_policy_external_url") or "").strip()
    s.cookie_compliance_policy_external_url = ext[:500] or None
    # Remember-days. Clamp to sane range — 0 disables persistence (banner
    # re-prompts every page load, useful for testing); 730 (2 years) is
    # the upper limit most regulators consider acceptable.
    try:
        days = int(request.form.get("cookie_compliance_remember_days") or "365")
    except ValueError:
        days = 365
    s.cookie_compliance_remember_days = max(0, min(730, days))
    db.session.commit()
    flash("Privacy and cookie settings saved.", "success")
    return redirect(url_for("main.frontend_cookie_compliance"))


@bp.route("/frontend/cookie-compliance/generate-policy", methods=["POST"])
@admin_required
def frontend_cookie_compliance_generate_policy():
    """Create a new Page seeded with one of the starter policy templates
    and link it as the site's privacy policy. The admin will want to
    edit the placeholders (organisation name, contact email, retention
    periods) afterwards — the flash message says so."""
    from .. import cookie_compliance as cc

    key = (request.form.get("template") or "").strip()
    if key not in cc.POLICY_TEMPLATES:
        flash("Unknown policy template.", "danger")
        return redirect(url_for("main.frontend_cookie_compliance"))
    s = _get_site_setting()
    site_name = (s.frontend_title or "").strip() or None
    title, slug_seed, blocks_json = cc.generate_policy(key, site_name=site_name)
    # Slug uniqueness — bump with -2, -3, ... until no Page owns it.
    base_slug = _normalize_slug(slug_seed) or "privacy-policy"
    slug = base_slug
    n = 2
    while Page.query.filter_by(slug=slug).first():
        slug = f"{base_slug}-{n}"
        n += 1
    page = Page(
        slug=slug,
        title=title,
        site_kind=s.website.kind,
        blocks_json=blocks_json,
        # A draft: the starter text has placeholders to fill in first.
        # The banner links it once it is published.
        is_published=False,
        is_private=False,
    )
    db.session.add(page)
    db.session.flush()  # get page.id without losing the txn
    s.cookie_compliance_policy_page_id = page.id
    db.session.commit()
    flash(
        f"Created a draft privacy policy page “{title}” (/{slug}) and "
        "linked it to the banner. Fill in the placeholders (organization "
        "name, contact email, retention periods), then publish it; the "
        "banner shows the link once it is published.",
        "success",
    )
    return redirect(url_for("main.frontend_page_edit", page_id=page.id))
