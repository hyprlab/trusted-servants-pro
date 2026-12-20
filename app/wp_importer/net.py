# SPDX-License-Identifier: AGPL-3.0-or-later
"""SSRF-hardened fetching: every request the importer makes (the WordPress
REST API and each image) goes through ``safe_get``, and the limits on an
imported image."""

import ipaddress
import os
import socket
from urllib.parse import urljoin, urlparse

import requests

DEFAULT_TIMEOUT = 25
USER_AGENT = "tspro-wp-importer/1.0"


# ---------------------------------------------------------------------------
# SSRF-hardened fetching. Every outbound request the importer makes —
# the WP REST API calls and each image download — goes through
# ``safe_get``: http(s) only, hosts must resolve to public addresses,
# and redirects are re-validated hop by hop (with Basic auth dropped on
# any cross-host hop). Downloads are size-capped by the callers.
# Set TSP_IMPORTER_ALLOW_PRIVATE=1 to import from a WP site on a
# private/LAN address (e.g. a local dev WordPress).
# ---------------------------------------------------------------------------

_FETCH_MAX_REDIRECTS = 5
# Per-image ceiling. WP media originals are rarely over a few MB; the cap
# exists so a hostile/broken source can't balloon server memory or disk.
IMAGE_MAX_BYTES = 25 * 1024 * 1024
# Extensions an imported image may land on disk with. Anything else is
# derived from Content-Type or refused — never trusted from the URL.
# (No .svg: SVGs are served inline from /pub and carry script risk.)
_IMAGE_EXT_ALLOWLIST = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".avif"}
_IMAGE_CTYPE_TO_EXT = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "image/avif": ".avif",
}


class UnsafeFetchError(requests.RequestException):
    """Raised when a URL fails the SSRF guard (scheme, private address,
    redirect loop) or a download violates the size/type policy. Subclasses
    RequestException so existing error handling treats it like any other
    fetch failure."""


def _allow_private_fetch():
    return os.environ.get("TSP_IMPORTER_ALLOW_PRIVATE", "").lower() in ("1", "true", "yes")


def _host_resolves_private(host):
    """True when ``host`` fails to resolve or ANY of its addresses is
    non-public (loopback, RFC1918, link-local, CGNAT, reserved…)."""
    try:
        infos = socket.getaddrinfo(host, None)
    except (socket.gaierror, UnicodeError):
        return True
    for info in infos:
        try:
            ip = ipaddress.ip_address(info[4][0])
        except ValueError:
            return True
        if not ip.is_global:
            return True
    return False


def safe_get(url, *, auth=None, params=None, stream=False):
    """``requests.get`` with the importer's SSRF policy applied. Raises
    ``UnsafeFetchError`` on a policy violation; otherwise returns the
    final (non-redirect) response.

    Note the residual: the address check races the request's own DNS
    lookup, so a rebinding-capable attacker isn't fully excluded — the
    guard targets the practical case of URLs/redirects pointing at
    loopback or LAN services."""
    original_host = (urlparse(url).hostname or "").lower()
    for _ in range(_FETCH_MAX_REDIRECTS + 1):
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            raise UnsafeFetchError(f"Refusing non-http(s) URL: {url[:200]}")
        host = parsed.hostname or ""
        if not host:
            raise UnsafeFetchError(f"URL has no host: {url[:200]}")
        if not _allow_private_fetch() and _host_resolves_private(host):
            raise UnsafeFetchError(
                f"Refusing to fetch from non-public address '{host}' "
                "(set TSP_IMPORTER_ALLOW_PRIVATE=1 to import from a LAN site)"
            )
        # Credentials only ever go to the host the admin configured.
        hop_auth = auth if host.lower() == original_host else None
        r = requests.get(
            url,
            auth=hop_auth,
            params=params,
            timeout=DEFAULT_TIMEOUT,
            stream=stream,
            allow_redirects=False,
            headers={"User-Agent": USER_AGENT},
        )
        if r.status_code in (301, 302, 303, 307, 308):
            loc = r.headers.get("Location")
            if not loc:
                return r
            url = urljoin(url, loc)
            params = None  # query already baked into the redirect target
            continue
        return r
    raise UnsafeFetchError(f"Too many redirects fetching {url[:200]}")
