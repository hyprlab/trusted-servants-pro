# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where an agent may go and how it gets there: the paths under
/tspro/frontend agents may reach, and ``AdminSession``, which signs in
as the token's admin inside the app and posts the admin's own forms."""

import hashlib
import io
import json
import os
import re
from datetime import timedelta

from flask import current_app, request
from werkzeug.datastructures import MultiDict

from ..mcp_forms import Screen
from ..version import __version__

MCP_PATH = "/tspro/mcp"
PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
ADMIN_PREFIX = "/tspro/frontend"

# Under /tspro/frontend but not for agents.
DENIED_PREFIXES = (
    "/tspro/frontend/mcp",  # tokens: never minted by an agent
    "/tspro/frontend/forms/submissions",  # what visitors sent: personal data
    "/tspro/frontend/module-toggle",  # turns the module, and this server, off
    "/tspro/frontend/autohide-sidebar-save",  # one admin's own sidebar preference
    "/tspro/frontend/customize",  # one admin's own overview widgets
    "/tspro/frontend/order",  # the same, their order
    "/tspro/frontend/preview",  # the live-preview renderer
    "/tspro/frontend/metrics",  # visitor statistics
    "/tspro/frontend/api/",
)
_DELETE_RE = re.compile(r"/(delete|bulk-delete)$|^/tspro/frontend/design/reset$")
_LAST_USED_THROTTLE = timedelta(seconds=60)
_MAX_REDIRECTS = 4


def allowed_path(path):
    p = (path or "").split("?")[0].split("#")[0]
    if not (p == ADMIN_PREFIX or p.startswith(ADMIN_PREFIX + "/")):
        return False
    return not any(p == d.rstrip("/") or p.startswith(d) for d in DENIED_PREFIXES)


def is_delete(path):
    return bool(_DELETE_RE.search((path or "").split("?")[0]))


class ToolError(Exception):
    pass


# ── Signing in as the token's admin, inside the app ─────────────────────────


class AdminSession:
    """A test client inside the running app, signed in as the token's admin,
    that sends requests the way that admin's browser would."""

    def __init__(self, token, user):
        self.token = token
        self.user = user
        self.base = "https://" + request.host
        self.client = current_app.test_client()
        self.client.environ_base.update(
            {
                "REMOTE_ADDR": request.remote_addr or "127.0.0.1",
                "HTTP_USER_AGENT": "tspro-mcp/" + __version__,
                "tspro.mcp_token_id": token.id,
            }
        )
        from itsdangerous import URLSafeTimedSerializer

        raw = hashlib.sha1(os.urandom(64)).hexdigest()
        with self.client.session_transaction(base_url=self.base) as sess:
            sess["_user_id"] = str(user.id)
            sess["_fresh"] = False
            sess["csrf_token"] = raw
        secret = current_app.config.get("WTF_CSRF_SECRET_KEY") or current_app.secret_key
        self.csrf = URLSafeTimedSerializer(secret, salt="wtf-csrf-token").dumps(raw)

    def _pop_flashes(self):
        with self.client.session_transaction(base_url=self.base) as sess:
            raw = sess.pop("_flashes", [])
        return [{"category": c, "message": str(m)} for c, m in raw]

    def get(self, path):
        """GET an admin path, following redirects that stay inside the
        allowed area. Returns ``(final_path, response)``."""
        for _ in range(_MAX_REDIRECTS):
            if not allowed_path(path):
                raise ToolError(
                    f"{path} is outside what agents may open (the Web Frontend admin under {ADMIN_PREFIX})."
                )
            resp = self.client.get(path, base_url=self.base)
            if resp.status_code in (301, 302, 303, 307, 308):
                loc = _strip_host(resp.headers.get("Location", ""))
                if not allowed_path(loc):
                    flashes = self._pop_flashes()
                    msg = "; ".join(f["message"] for f in flashes) or f"redirected to {loc}"
                    raise ToolError(f"{path} could not be opened: {msg}")
                path = loc
                continue
            return path, resp
        raise ToolError(f"{path} redirected too many times")

    def post(self, path, pairs=None, json_body=None, files=None, referer=None):
        headers = {"X-CSRFToken": self.csrf, "Referer": self.base + (referer or path)}
        if json_body is not None:
            headers["X-Requested-With"] = "fetch"
            resp = self.client.post(
                path,
                base_url=self.base,
                headers=headers,
                data=json.dumps(json_body),
                content_type="application/json",
            )
        else:
            data = MultiDict(pairs or [])
            if "csrf_token" not in data:
                data.add("csrf_token", self.csrf)
            for name, f in (files or {}).items():
                data.add(name, (io.BytesIO(f["bytes"]), f["filename"]))
            resp = self.client.post(
                path,
                base_url=self.base,
                headers=headers,
                data=data,
                content_type="multipart/form-data" if files else None,
            )
        return _outcome(resp, self._pop_flashes())


def _strip_host(url):
    return re.sub(r"^https?://[^/]+", "", url or "")


def _outcome(resp, flashes):
    out = {"status": resp.status_code}
    ctype = resp.content_type or ""
    if resp.status_code in (301, 302, 303, 307, 308):
        out["redirect"] = _strip_host(resp.headers.get("Location", ""))
    elif "application/json" in ctype:
        try:
            out["response"] = resp.get_json()
        except Exception:  # noqa: BLE001
            out["response"] = resp.get_data(as_text=True)[:2000]
    elif "text/html" in ctype and resp.status_code == 200:
        flashes = flashes + Screen(resp.get_data(as_text=True), "").flashes()
    else:
        out["response"] = resp.get_data(as_text=True)[:2000]
    if flashes:
        out["messages"] = flashes
    bad = (
        resp.status_code >= 400
        or any(f["category"] in ("danger", "error") for f in flashes)
        or out.get("redirect", "").startswith("/tspro/auth/login")
        or (isinstance(out.get("response"), dict) and out["response"].get("ok") is False)
    )
    out["ok"] = not bad
    return out
