# SPDX-License-Identifier: AGPL-3.0-or-later
"""Hooks around each request: the banned-IP gate, the probe block and the
admin's URL redirects before it, and the caching and security headers on
every response."""

from datetime import datetime

from flask import current_app, redirect, request
from werkzeug.wsgi import ClosingIterator

from .. import imgcache, maintenance, page_cache, page_sign
from ..models import UrlRedirect, db

# Common attacker probe paths (env files, git internals, server config
# files, off-the-shelf admin panels). We don't serve any of these — Flask
# would 404 them anyway — but matching here lets us:
#   1. Skip the heavy 404 template render (cheaper under probe storms).
#   2. Return an empty body so nothing about the app's stack or
#      branding is reflected back to the scanner.
#   3. Emit a single INFO log line so production has visibility into
#      attack patterns without filling logs with full request dumps.
#
# Patterns are matched against the lowercased path. Suffix tuples are
# for filenames (`.env`, `.env.backup`, `.aws/credentials`, etc.);
# prefix tuples gate whole directories.
_PROBE_PATH_SUFFIXES = (
    ".env",
    ".env.bak",
    ".env.backup",
    ".env.local",
    ".env.prod",
    ".env.production",
    ".env.dev",
    ".env.development",
    ".env.save",
    ".env.swp",
    ".env.old",
    ".env.example",
    ".env~",
    "/.DS_Store",
    "/Thumbs.db",
    "/composer.json",
    "/composer.lock",
    "/package.json.bak",
    "/yarn.lock.bak",
    "/web.config",
    "/.htaccess",
    "/.htpasswd",
    "/id_rsa",
    "/id_dsa",
    "/.ssh/authorized_keys",
    "/credentials",
    "/credentials.json",
    "/secrets.yml",
    "/secrets.json",
    "/dump.sql",
    "/backup.sql",
    "/backup.zip",
    "/backup.tar.gz",
)
_PROBE_PATH_PREFIXES = (
    "/.git/",
    "/.svn/",
    "/.hg/",
    "/.bzr/",
    "/.aws/",
    "/.azure/",
    "/.gcp/",
    "/.kube/",
    "/.vscode/",
    "/.idea/",
    "/wp-admin/",
    "/wp-login.php",
    "/wp-content/",
    "/wp-includes/",
    "/xmlrpc.php",
    "/phpmyadmin/",
    "/pma/",
    "/phpmyadmin",
    "/server-status",
    "/server-info",
    "/.well-known/security.txt.bak",
    "/vendor/phpunit/",
    "/cgi-bin/",
    "/admin.php",
    "/adminer.php",
)


def _ip_block_gate():
    """Reject inbound traffic from admin-banned IP addresses with a
    flat 403. Runs ahead of routing + the probe gate so a banned IP
    gets dropped on every request — including assets — for the full
    duration of the ban. Hit-count + last-hit-at are stamped on the
    matching row so the Watchtower dashboard can show whether the
    ban is actually being exercised."""
    from ..models import IPBlock

    ip = (request.remote_addr or "").strip()
    if not ip:
        return None
    try:
        now = datetime.utcnow()
        row = IPBlock.query.filter_by(ip=ip).first()
        if not row:
            return None
        if row.expires_at and row.expires_at <= now:
            # Lazy expiry: delete the row in-place so the dashboard
            # reflects "no longer active" the next time it polls.
            try:
                db.session.delete(row)
                db.session.commit()
            except Exception:
                db.session.rollback()
            return None
        row.hit_count = (row.hit_count or 0) + 1
        row.last_hit_at = now
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
        return ("Access denied", 403, {"Cache-Control": "no-store"})
    except Exception:
        # Never let the gate break the request; log + fall through.
        current_app.logger.exception("ip_block_gate failed")
        db.session.rollback()
        return None


def _block_known_probes():
    """Return a tight 404 for known attacker probe paths before the
    request flows into Flask's route matching + 404 template render.

    Why: scanners hammer for `/.env`, `/.git/config`, `/wp-admin/`,
    etc. Each one would otherwise hit our HTML 404 template — a
    ~25 KB render — and reflect site branding back at the scanner.
    Short-circuiting here keeps per-probe cost near zero and avoids
    any chance the 404 template leaks anything useful to recon.
    """
    p = (request.path or "").lower()
    # Cheap structural filter before the more expensive tuple scan —
    # legit traffic never hits these and we want the fast path tight.
    if not (
        p.endswith((".env",))
        or "/." in p
        or "/wp-" in p
        or "phpmyadmin" in p
        or "xmlrpc.php" in p
        or "server-status" in p
        or "server-info" in p
        or "/cgi-bin/" in p
        or "admin.php" in p
        or "/vendor/" in p
        or "/credentials" in p
        or "/dump.sql" in p
        or "/backup." in p
        or p.endswith(
            (
                "/web.config",
                "/.htaccess",
                "/.htpasswd",
                "/id_rsa",
                "/id_dsa",
                "/composer.json",
                "/composer.lock",
                "/secrets.yml",
                "/secrets.json",
                "/.ds_store",
                "/thumbs.db",
            )
        )
    ):
        return None
    if p.endswith(_PROBE_PATH_SUFFIXES) or any(p.startswith(pre) for pre in _PROBE_PATH_PREFIXES):
        current_app.logger.info("probe-block %s from %s", request.path, request.remote_addr or "?")
        # Empty body + no-store. The default 404 template's branding
        # / nav would otherwise be reflected back to scanners.
        return ("", 404, {"Cache-Control": "no-store"})
    return None


def _url_redirect_handler():
    """Look up the incoming path in the `UrlRedirect` table and 301
    to the target if a row matches. Lets admins manage arbitrary
    path → URL mappings centrally from Website → Structure →
    Redirects (covers legacy WordPress URLs, renamed pages,
    external short-links, etc.).

    Two match modes:
    - Exact (with trailing-slash tolerance) — O(log n) on the
      unique `source_path` index. Tried first; an exact rule
      always wins over a wildcard.
    - Wildcard (`/prefix/*`) — full scan of the (small,
      admin-curated) set of wildcard rows, longest-prefix winner.
      Lands every URL under the prefix on the literal target.

    Cheap early-out for static-asset prefixes so the assets path
    doesn't pay either lookup.
    """
    p = request.path or ""
    # Skip asset paths — these never redirect, but they're the
    # bulk of per-page request volume.
    if p.startswith(("/static/", "/pub/", "/tspro/")) or p == "/tspro":
        return None
    # Trailing-slash-insensitive match: a rule stored as "/donate"
    # should also fire for "/donate/" and vice versa. Query both
    # variants in one indexed lookup; when both happen to exist,
    # prefer the exact match over the slash-variant. Root ("/") has
    # no meaningful variant, so it's matched as-is.
    candidates = [p]
    if p != "/":
        candidates.append(p[:-1] if p.endswith("/") else p + "/")
    rows = UrlRedirect.query.filter(UrlRedirect.source_path.in_(candidates)).all()
    if rows:
        row = next((r for r in rows if r.source_path == p), rows[0])
        return redirect(row.target_path, code=301)
    # Wildcard fallback. Source paths of the form "/foo/*" match
    # any request whose path starts with "/foo/" (the "/" boundary
    # prevents "/foo/*" from accidentally matching "/foobar").
    # Longest prefix wins so "/swag/sale/*" beats "/swag/*".
    wild = UrlRedirect.query.filter(UrlRedirect.source_path.endswith("/*")).all()
    best = None
    for r in wild:
        prefix = r.source_path[:-1]  # strip the trailing "*", keep the "/"
        longer = best is None or len(r.source_path) > len(best.source_path)
        if longer and (p == prefix[:-1] or p.startswith(prefix)):
            best = r
    if best:
        return redirect(best.target_path, code=301)
    return None


# On every response that doesn't say otherwise itself.
_COMMON_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "SAMEORIGIN",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "geolocation=(), microphone=(), camera=(), payment=()",
    # Cross-origin isolation. COOP=same-origin keeps any window we
    # open (or that opens us) in a separate browsing-context group so
    # window.opener attacks can't reach across; CORP=same-origin
    # blocks other origins from embedding our responses as resources
    # (image hot-linking, <link rel=stylesheet href=us> from external
    # sites, etc.). Both are scoped to our own origin — Caddy /
    # Cloudflare / our own /pub/ assets stay on the same host so
    # nothing legitimate breaks.
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    # Loose CSP: allow inline scripts/styles (app relies on them) and the Turnstile
    # origin; block framing from other origins and block object/embed/base hijacks.
    #
    # NOT YET TIGHTENED — `script-src-attr 'none'` and nonce-based
    # script-src are the real prize (they'd make an XSS with our
    # 'unsafe-inline' policy far harder to exploit), but both require
    # first removing the ~90 inline `onclick/onchange/onsubmit`
    # handlers still in the templates. Tracked as follow-up; adopting
    # either now would silently break confirm dialogs and inline
    # form-submit selects. What IS locked down here: workers (unused),
    # web-app manifests, and everything object/base/frame-related.
    "Content-Security-Policy": (
        "default-src 'self'; "
        "img-src 'self' data: blob:; "
        "media-src 'self' blob:; "
        "font-src 'self' https://fonts.gstatic.com data:; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "script-src 'self' 'unsafe-inline' https://challenges.cloudflare.com; "
        "worker-src 'none'; "
        "manifest-src 'self'; "
        "frame-src 'self' https://challenges.cloudflare.com; "
        "connect-src 'self'; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "form-action 'self'; "
        "frame-ancestors 'self'"
    ),
}


def _security_headers(response):
    # Asset caching is centralized in imgcache: it stamps image/static
    # responses with the admin-configured Cache-Control (Website →
    # Caching) and returns True when it owns the header. Anything it
    # doesn't own falls through to the no-store rule below.
    path = request.path or ""
    if not imgcache.apply_cache_headers(response) and not path.startswith(("/static/", "/pub/")):
        # Cache-control: stops Cloudflare/browsers from caching per-user
        # pages and stale form responses. /static/ and /pub/ are
        # deterministic (and asset caching above already handled their
        # image/static responses).
        response.headers["Cache-Control"] = "no-store, max-age=0"
        response.headers.setdefault("Pragma", "no-cache")
        response.headers.setdefault("Expires", "0")

    # SVGs are XML documents: navigated to directly, a same-origin SVG
    # executes inline <script> with full DOM access. The upload-time
    # sanitizer strips the obvious vectors, but it's a regex blacklist
    # — this response-level CSP is the backstop that makes a sanitizer
    # bypass inert, on every route that serves SVG (pub files, custom
    # icons, branding logos…). Overwrites (not setdefault) so the
    # app-wide CSP below can't win with its 'unsafe-inline' script-src.
    ctype = (response.headers.get("Content-Type") or "").lower()
    if ctype.startswith("image/svg"):
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'unsafe-inline'; img-src data:"
        )

    # The fonts are free and public, and mail apps load them for the themed
    # emails (app/email_styles.py) from another origin.
    if path.startswith("/static/fonts/") or path == "/static/css/admin/00-fonts.css":
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Cross-Origin-Resource-Policy"] = "cross-origin"

    for name, value in _COMMON_HEADERS.items():
        response.headers.setdefault(name, value)
    # HSTS only makes sense when served over TLS; Caddy also adds it in prod.
    if request.is_secure:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


def _finish_downloads(response):
    """Werkzeug hands a file to the server as it is, and then the functions a
    view left with ``call_on_close`` never run: a temporary export stayed on
    the disk. Closing the file runs them."""
    if response.direct_passthrough and response._on_close:
        response.response = ClosingIterator(response.response, list(response._on_close))
    return response


def register_request_gates(app):
    """Run the banned-IP gate, the probe block, the kept pages, the URL
    redirects and the maintenance page, in that order, before each request."""
    # The last two to see a response, once it is as the visitor gets it.
    app.after_request(page_cache.keep)
    app.after_request(page_sign.put)
    app.before_request(_ip_block_gate)
    app.before_request(_block_known_probes)
    app.before_request(page_cache.answer)
    app.before_request(_url_redirect_handler)
    app.before_request(maintenance.cover)


def register_security_headers(app):
    app.after_request(_security_headers)
    app.after_request(_finish_downloads)
