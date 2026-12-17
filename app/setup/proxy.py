# SPDX-License-Identifier: AGPL-3.0-or-later
"""The visitor's real address behind a reverse proxy and Cloudflare."""

import os

from werkzeug.middleware.proxy_fix import ProxyFix


class _CloudflareRemoteAddr:
    """Rewrite ``REMOTE_ADDR`` from Cloudflare's ``CF-Connecting-IP`` header.

    When the app is fronted by Cloudflare (Cloudflare → Caddy → gunicorn),
    the real visitor IP rides in ``CF-Connecting-IP`` as a single,
    Cloudflare-set value. That's more reliable than counting
    ``X-Forwarded-For`` hops: the XFF chain length varies (Cloudflare +
    Caddy = two entries), so a fixed ``ProxyFix(x_for=1)`` peels off only
    the last hop and lands on the Cloudflare edge IP (e.g. 172.71.x.x)
    instead of the client. Reading the dedicated header sidesteps the
    hop-count guesswork entirely.

    Wired up *inside* ProxyFix so it runs after XFF processing and wins
    when the header is present, while still falling back to ProxyFix's
    XFF result (and to the bare socket ``REMOTE_ADDR``) when it isn't.
    Installed by default whenever a proxy is trusted (disable with
    ``TSP_TRUST_CF_HEADER=0``). The header is only honored when the
    post-ProxyFix REMOTE_ADDR is a published Cloudflare edge IP — THIS
    edge check is the security control, not the on/off flag: on a
    non-Cloudflare deploy a forged CF-Connecting-IP is ignored because
    the peer isn't a CF edge, so trusting the header by default can't be
    used to rotate an apparent IP and defeat login lockout / IP bans /
    rate limiters. (The historical H3 vuln was the *unverified* trust the
    edge check now closes; keeping the header on by default is what makes
    real-IP capture work out-of-the-box behind Cloudflare — the common
    install topology — without every deployment needing an env var.)
    Extend the bundled range list via ``TSP_CF_EXTRA_RANGES`` (comma-
    separated CIDRs) if Cloudflare adds edges.
    """

    # Published Cloudflare edge ranges (https://www.cloudflare.com/ips/).
    # Stable for years; override/extend via env if they ever drift.
    _CF_IPV4 = (
        "173.245.48.0/20",
        "103.21.244.0/22",
        "103.22.200.0/22",
        "103.31.4.0/22",
        "141.101.64.0/18",
        "108.162.192.0/18",
        "190.93.240.0/20",
        "188.114.96.0/20",
        "197.234.240.0/22",
        "198.41.128.0/17",
        "162.158.0.0/15",
        "104.16.0.0/13",
        "104.24.0.0/14",
        "172.64.0.0/13",
        "131.0.72.0/22",
    )
    _CF_IPV6 = (
        "2400:cb00::/32",
        "2606:4700::/32",
        "2803:f800::/32",
        "2405:b500::/32",
        "2405:8100::/32",
        "2a06:98c0::/29",
        "2c0f:f248::/32",
    )

    def __init__(self, app):
        self.app = app
        import ipaddress

        ranges = [ipaddress.ip_network(r) for r in self._CF_IPV4 + self._CF_IPV6]
        extra = os.environ.get("TSP_CF_EXTRA_RANGES", "")
        for chunk in extra.split(","):
            chunk = chunk.strip()
            if not chunk:
                continue
            try:
                ranges.append(ipaddress.ip_network(chunk))
            except ValueError:
                pass
        self._cf_ranges = ranges
        self._ipaddress = ipaddress

    def __call__(self, environ, start_response):
        cf_ip = environ.get("HTTP_CF_CONNECTING_IP")
        if cf_ip:
            peer = environ.get("REMOTE_ADDR", "")
            try:
                peer_ip = self._ipaddress.ip_address(peer.strip())
            except ValueError:
                peer_ip = None
            if peer_ip is not None and any(peer_ip in n for n in self._cf_ranges):
                environ["REMOTE_ADDR"] = cf_ip.strip()
        return self.app(environ, start_response)


def trust_proxies(app):
    # Production deploys (install.sh) front the app with Caddy → gunicorn,
    # so request.remote_addr is the Caddy container's IP unless we honor
    # X-Forwarded-For. Without this, Watchtower's IP block gate, probe
    # logger, login log, and activity log all record the docker bridge IP
    # (172.x.x.x) instead of the real client. ProxyFix is the standard
    # Flask remedy. Hop count is configurable via TSP_TRUSTED_PROXIES so
    # direct-bind deploys can disable it (set to 0) to avoid trusting
    # spoofable headers when no proxy sits in front.
    #
    # Cloudflare adds a second hop, so XFF hop-counting alone lands on the
    # CF edge IP (172.64.0.0/13, e.g. 172.71.x.x) — _CloudflareRemoteAddr
    # (installed inside ProxyFix) reads CF-Connecting-IP to recover the
    # true client. ON BY DEFAULT (disable with TSP_TRUST_CF_HEADER=0)
    # because Cloudflare-in-front is the common install topology and the
    # header is ONLY honored when the post-ProxyFix peer is a verified
    # Cloudflare edge IP — a forged header on a non-CF deploy is ignored,
    # so default-on can't be abused to spoof an IP. (Defaulting this OFF
    # in 2.18.0 silently regressed real-IP capture to the CF edge IP on
    # every Cloudflare deployment; restored here.)
    try:
        _proxy_hops = int(os.environ.get("TSP_TRUSTED_PROXIES", "1"))
    except ValueError:
        _proxy_hops = 1
    if _proxy_hops > 0:
        # Added first so it sits *inside* ProxyFix: ProxyFix runs first and
        # sets REMOTE_ADDR from XFF, then this overrides it with the
        # Cloudflare header when present (and is a no-op when it isn't or
        # the XFF peer isn't a Cloudflare edge).
        if os.environ.get("TSP_TRUST_CF_HEADER", "1") != "0":
            app.wsgi_app = _CloudflareRemoteAddr(app.wsgi_app)
        app.wsgi_app = ProxyFix(
            app.wsgi_app,
            x_for=_proxy_hops,
            x_proto=_proxy_hops,
            x_host=_proxy_hops,
        )
