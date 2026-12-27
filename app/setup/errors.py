# SPDX-License-Identifier: AGPL-3.0-or-later
"""The 413 (upload too large) and 404 error handlers."""

from flask import current_app, redirect, render_template, url_for
from flask import flash as _flash
from flask import request as _request
from flask_login import current_user as _current_user

from .. import maintenance
from ..marathons import artwork
from ..models import SiteSetting as _SiteSetting


# ── 404 error handler ────────────────────────────────────────────
# Three render paths:
#   /tspro/*                              → playful admin 404
#   any non-/tspro URL + module enabled   → customizable public 404
#   any non-/tspro URL + module disabled  → branch on auth:
#       authenticated → admin 404 (they're already in)
#       unauth        → redirect to /tspro login so they can sign in
# Upload-too-large: Flask short-circuits with HTTP 413 BEFORE the route
# runs, so the bundle-restore form would otherwise navigate to a bare
# error body the browser renders as a blank page. Flash a useful message
# and bounce back to where the user came from so they see what went wrong.
def _too_large():
    if _request.blueprint == "marathons":
        return f"That is too large to send. A picture can be up to {artwork.MAX_MB} MB."
    cap_mb = current_app.config.get("MAX_CONTENT_LENGTH", 0) // (1024 * 1024)
    return (
        f"Upload too large — exceeds the {cap_mb} MB limit. "
        f"Raise TSP_MAX_UPLOAD_MB on the server and restart, then retry."
    )


def _handle_413(_err):
    _flash(_too_large(), "danger")
    # Prefer the Referer so the user lands back on the form that
    # triggered the upload; fall back to the admin index. Validate
    # the referrer points at this host to avoid open-redirect.
    from urllib.parse import urlparse

    ref = _request.headers.get("Referer", "")
    try:
        host_ok = bool(ref) and urlparse(ref).netloc == _request.host
    except ValueError:
        host_ok = False
    return redirect(ref if host_ok else url_for("main.index"))


def _handle_404(_err):
    path = _request.path or ""
    if path.startswith("/tspro"):
        return render_template("404.html"), 404
    try:
        s = _SiteSetting.query.first()
    except Exception:  # noqa: BLE001 — DB might be unavailable mid-boot
        s = None
    covered = maintenance.cover(s)
    if covered is not None:
        return covered
    if s and getattr(s, "frontend_module_enabled", False):
        # Log the miss so Watchtower's 404s tab can surface broken
        # inbound links / dead URLs. Defensive inside record_404 —
        # never lets a logging failure escalate a 404 into a 500.
        try:
            from .. import visitor_metrics

            visitor_metrics.record_404(path)
        except Exception:  # noqa: BLE001
            pass
        # Build the full frontend context so the 404 page renders
        # with the active theme's header / footer / mega menu (the
        # template defaults to Classic when those keys aren't set).
        from ..frontend import _frontend_context

        if s.is_marathon:
            from ..marathons.context import site_context

            return render_template("marathons/404.html", **site_context(s)), 404
        return render_template("frontend/404.html", **_frontend_context(s)), 404
    # Module off: redirect anonymous visitors to login, render the
    # admin 404 for anyone already authenticated.
    if _current_user.is_authenticated:
        return render_template("404.html"), 404
    return redirect(url_for("auth.login"))


def register_error_handlers(app):
    app.errorhandler(413)(_handle_413)
    app.errorhandler(404)(_handle_404)
