# SPDX-License-Identifier: AGPL-3.0-or-later
"""The blueprints and the checks every route module shares: the site
setting row, safe redirect targets, the role decorators and the gates that
refuse a module's routes while it is switched off."""

from functools import wraps

from flask import Blueprint, abort, flash, redirect, request, url_for
from flask_login import current_user

from ..models import SiteSetting, db


def _get_site_setting():
    s = SiteSetting.query.first()
    if not s:
        s = SiteSetting()
        db.session.add(s)
        db.session.commit()
    return s


# Admin app blueprint: everything mounted under /tspro.
bp = Blueprint("main", __name__, url_prefix="/tspro")

# Truly public routes (served at the root, no auth or lax auth):
# /pub/*, /site-branding/footer-logo, /site-branding/og-image, /request-access.
public_bp = Blueprint("public", __name__)

# Inbound machine-to-machine API served at the *root* (not under /tspro):
# the paired TS Pro Backup server pushes a remote restore to
# /api/v1/restore[...]. Mounted at root so the backup server can reach it at
# ``<portal public URL>/api/v1/restore`` without needing to know the console's
# /tspro prefix. CSRF-exempt as a whole in create_app (token-authenticated).
restore_bp = Blueprint("restore_api", __name__)

# Inbound machine-to-machine API for frontend *staging sync*, also at the
# root. A paired sibling install (dev⇄prod) pulls our scoped frontend
# bundle from ``/api/v1/frontend-sync/pull`` or pushes one to
# ``/api/v1/frontend-sync/push``. Shared-secret token auth; CSRF-exempt as a
# whole in create_app. Distinct from restore_bp because the scope is just
# the public frontend (settings/theme/nav/layouts + Pages + assets), never
# the whole database.
frontend_sync_bp = Blueprint("frontend_sync_api", __name__)


def _safe_referrer():
    """Return ``request.referrer`` only when it points at our own host.

    Defense-in-depth against an open-redirect class issue: many handlers
    fall back to ``request.referrer`` to bounce the user back where they
    came from after a flash. The Referer header is set by the browser
    and can be steered by an attacker hosting a page that links into a
    protected route — without this validation, a permission-denied flash
    would redirect the victim off to ``https://attacker.example/`` and
    expose them to phishing in the redirected window.

    Same-origin check uses the request's ``host_url`` netloc so a
    visitor coming from ``https://our-site/`` or ``http://our-site:8090/``
    both pass, but ``https://attacker.example/`` fails the netloc
    comparison and we return ``None`` (callers fall through to whatever
    ``url_for(...)`` they intended).
    """
    ref = request.referrer
    if not ref:
        return None
    try:
        from urllib.parse import urlparse

        ref_parsed = urlparse(ref)
        host_parsed = urlparse(request.host_url)
    except Exception:
        return None
    if ref_parsed.scheme not in ("http", "https"):
        return None
    if ref_parsed.netloc != host_parsed.netloc:
        return None
    return ref


def _safe_return_url(raw, fallback_endpoint, **endpoint_kwargs):
    """Resolve a client-supplied return-URL (hidden form field, query
    param) into a safe same-site redirect target. Only plain relative
    paths pass: must start with ``/``, must not start with ``//``
    (protocol-relative), and must not contain a backslash or control
    character (browsers fold ``/\\`` into ``//``, smuggling a host).
    Anything else falls back to ``url_for(fallback_endpoint)``."""
    val = (raw or "").strip()
    if (
        val.startswith("/")
        and not val.startswith("//")
        and "\\" not in val
        and not any(ord(c) < 0x20 for c in val)
    ):
        return val
    return url_for(fallback_endpoint, **endpoint_kwargs)


def editor_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        if not current_user.can_edit():
            flash("You don't have permission to do that", "danger")
            return redirect(_safe_referrer() or url_for("main.index"))
        return f(*args, **kwargs)

    return wrapper


def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        if not current_user.is_admin():
            flash("Admins only", "danger")
            return redirect(_safe_referrer() or url_for("main.index"))
        return f(*args, **kwargs)

    return wrapper


def meeting_admin_required(f):
    """Gate for meeting create + delete: admins and Intergroup Members
    only. Editors keep edit/schedule/attach
    authority on existing meetings via ``editor_required`` elsewhere
    but can't provision new entries or remove them."""

    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        if not current_user.can_create_meetings():
            flash("You don't have permission to do that", "danger")
            return redirect(_safe_referrer() or url_for("main.index"))
        return f(*args, **kwargs)

    return wrapper


def library_admin_required(f):
    """Gate for library create + metadata edit: admins and Intergroup
    Members only. Editors keep their authority
    to add / edit / delete readings inside existing libraries via
    ``_require_can_edit_library`` elsewhere, but provisioning new
    library entries or renaming / re-describing existing ones is
    held back to the trusted-servant tier."""

    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        if not current_user.can_manage_libraries():
            flash("You don't have permission to do that", "danger")
            return redirect(_safe_referrer() or url_for("main.index"))
        return f(*args, **kwargs)

    return wrapper


def _require_posts_enabled():
    """Bail out early when the module is disabled or the current user's
    role isn't allowed by the admin's Modules-tab dropdown. The role
    gate replaces the @admin_required decorator on Posts routes — the
    default ``posts_required_role`` is ``admin`` so historic behavior
    holds until an admin loosens it."""
    from ..permissions import user_meets_role

    s = _get_site_setting()
    if not s.posts_enabled:
        abort(404)
    if not user_meets_role(current_user, s.posts_required_role or "admin"):
        abort(404)


def _require_stories_enabled():
    """Bail out early when the Stories module is off or the user's role
    doesn't satisfy the admin's required-role dropdown. Mirrors
    ``_require_posts_enabled`` — admin-only by default; an admin can
    loosen it via the Modules tab."""
    from ..permissions import user_meets_role

    s = _get_site_setting()
    if not s.stories_enabled:
        abort(404)
    if not user_meets_role(current_user, s.stories_required_role or "admin"):
        abort(404)


def _require_trusted_servants_admin():
    """Gate the admin-facing Trusted Servants management surface. Module
    must be enabled AND the user must clear the admin-tunable role gate
    (defaults to ``admin``). The dashboard-widget user subscribe routes
    don't go through this — every signed-in user can submit their own
    contact info regardless of the role gate, since the gate only
    governs who can SEE the roster + send blasts."""
    from ..permissions import user_meets_role

    s = _get_site_setting()
    if not s.trusted_servants_enabled:
        abort(404)
    if not user_meets_role(current_user, s.trusted_servants_required_role or "admin"):
        abort(404)


def _require_recovery_contacts_admin():
    """Gate the Recovery Contacts admin surface. Module must be enabled AND the
    user must clear the admin-tunable role gate (defaults to ``admin``).
    The public /contactlist submit route doesn't go through this — any
    visitor can submit an entry; this gate only governs who can review,
    approve, and remove entries."""
    from ..permissions import user_meets_role

    s = _get_site_setting()
    if not getattr(s, "recovery_contacts_enabled", False):
        abort(404)
    if not user_meets_role(current_user, getattr(s, "recovery_contacts_required_role", "admin") or "admin"):
        abort(404)


def _require_blog_enabled():
    """Module gate for the Blog admin section. Same shape as the Posts
    and Stories gates — admin-only by default; an admin loosens it via
    the Modules tab on the Settings page."""
    from ..permissions import user_meets_role

    s = _get_site_setting()
    if not getattr(s, "blog_enabled", False):
        abort(404)
    if not user_meets_role(current_user, getattr(s, "blog_required_role", "admin") or "admin"):
        abort(404)


def _require_module_role(site_attr_role, site_attr_enabled=None):
    """Generic gate: aborts with 404 if the module is disabled or the
    current user's role doesn't satisfy the configured required role."""
    from ..permissions import user_meets_role

    s = _get_site_setting()
    if site_attr_enabled and not getattr(s, site_attr_enabled, False):
        abort(404)
    if not user_meets_role(current_user, getattr(s, site_attr_role, None) or "admin"):
        abort(404)
