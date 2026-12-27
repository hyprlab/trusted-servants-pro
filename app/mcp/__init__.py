# SPDX-License-Identifier: AGPL-3.0-or-later
"""Built-in MCP server: lets an AI agent change the website.

Endpoint ``/tspro/mcp`` speaks the Model Context Protocol's Streamable
HTTP transport (JSON-RPC 2.0 over POST, plain JSON replies, no stream).
An agent signs in with a token made under Website → Agent access,
and acts as the admin who made it.

The rule this module keeps: an agent changes nothing a person couldn't
change, and nothing a person can't see and undo. So there is no separate
write path. Every tool that changes something posts one of the Web
Frontend admin's own forms (or one of the requests its scripts send) to
the admin's own route, inside the app, signed in as the token's admin.
The routes validate, save, keep page revisions and redirect exactly as
they do for a click; the result shows in the same screens straight away,
and each change is written to the activity log under the admin's name
with the token's label (Watchtower → User log, and Agent access).
"""

import json
import re
from datetime import datetime

from flask import Blueprint, current_app, jsonify, request

from .. import db
from ..models import McpToken
from ..version import __version__
from .session import _LAST_USED_THROTTLE, MCP_PATH, PROTOCOL_VERSIONS, AdminSession, ToolError
from .tools import _TOOLS_BY_NAME, INSTRUCTIONS, TOOLS, _site

bp = Blueprint("mcp", __name__)

# ── JSON-RPC over Streamable HTTP ───────────────────────────────────────────


def _rpc_error(mid, code, message, http=200):
    return jsonify({"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}), http


def _auth():
    """``(token, user, None)`` or ``(None, None, response)``."""
    s = _site()
    if s is None or not s.mcp_enabled:
        return None, None, (jsonify({"error": "MCP is turned off on this site."}), 404)
    hdr = request.headers.get("Authorization", "")
    raw = hdr[7:].strip() if hdr.lower().startswith("bearer ") else ""
    tok = McpToken.query.filter_by(token_hash=McpToken.hash(raw)).first() if raw else None
    if tok is None or not tok.active:
        resp = jsonify({"error": "A valid token is required (Authorization: Bearer <token>)."})
        resp.headers["WWW-Authenticate"] = 'Bearer realm="tspro-mcp"'
        return None, None, (resp, 401)
    user = tok.user
    if user is None or getattr(user, "disabled", False) or not user.is_admin():
        return None, None, (jsonify({"error": "The token's owner is no longer an admin."}), 403)
    now = datetime.utcnow()
    if tok.last_used_at is None or now - tok.last_used_at > _LAST_USED_THROTTLE:
        tok.last_used_at = now
        tok.last_used_ip = (request.remote_addr or "")[:64]
    # Commit before any internal request: SQLite would otherwise hold this
    # read open while the admin route tries to write.
    db.session.commit()
    return tok, user, None


def _origin_ok():
    """Browsers send Origin; a page on another site must not reach this
    endpoint through the visitor's network (DNS rebinding). Agents' HTTP
    clients send none."""
    origin = request.headers.get("Origin")
    if not origin:
        return True
    return re.sub(r"^https?://", "", origin).rstrip("/") == request.host


def _handle(msg, tok, user):
    """One JSON-RPC message; returns a response dict, or None for a notification."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or "method" not in msg:
        return {
            "jsonrpc": "2.0",
            "id": msg.get("id") if isinstance(msg, dict) else None,
            "error": {"code": -32600, "message": "Invalid request"},
        }
    mid = msg.get("id")
    method = msg["method"]
    params = msg.get("params") or {}
    if mid is None:
        return None  # notifications (initialized, cancelled) need no reply

    def ok(result):
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    if method == "initialize":
        asked = params.get("protocolVersion")
        version = asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0]
        return ok(
            {
                "protocolVersion": version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "tspro", "title": "Trusted Servants Pro", "version": __version__},
                "instructions": INSTRUCTIONS,
            }
        )
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": [{k: v for k, v in t.items() if k != "fn"} for t in TOOLS]})
    if method == "tools/call":
        tool = _TOOLS_BY_NAME.get(params.get("name"))
        if tool is None:
            return {
                "jsonrpc": "2.0",
                "id": mid,
                "error": {"code": -32602, "message": f"Unknown tool {params.get('name')!r}"},
            }
        args = params.get("arguments") or {}
        s = _site()
        try:
            if s is not None and (not s.frontend_module_enabled or not s.website.is_built_in):
                raise ToolError("The Fellowship website is turned off (Settings → Modules).")
            sess = AdminSession(tok, user)
            result = tool["fn"](sess, args)
            text, is_error = json.dumps(result, indent=1, default=str), False
        except ToolError as e:
            db.session.rollback()
            text, is_error = str(e), True
        except Exception as e:  # noqa: BLE001 — report, don't 500 the transport
            db.session.rollback()
            current_app.logger.exception("mcp tool %s failed", params.get("name"))
            text, is_error = f"The tool failed: {e.__class__.__name__}: {e}", True
        return ok({"content": [{"type": "text", "text": text}], "isError": is_error})
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}}


@bp.route(MCP_PATH, methods=["GET", "POST", "DELETE"])
def endpoint():
    if not _origin_ok():
        return jsonify({"error": "Origin not allowed"}), 403
    tok, user, err = _auth()
    if err is not None:
        return err
    if request.method != "POST":
        # No server-to-client stream and no sessions to end.
        resp = jsonify({"error": "Use POST."})
        resp.headers["Allow"] = "POST"
        return resp, 405
    body = request.get_json(silent=True)
    if body is None:
        return _rpc_error(None, -32700, "Parse error", 400)
    if isinstance(body, list):
        replies = [r for r in (_handle(m, tok, user) for m in body) if r is not None]
        return (jsonify(replies), 200) if replies else ("", 202)
    reply = _handle(body, tok, user)
    if reply is None:
        return "", 202
    return jsonify(reply)
