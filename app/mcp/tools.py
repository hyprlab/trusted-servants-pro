# SPDX-License-Identifier: AGPL-3.0-or-later
"""The MCP tools: each takes the agent's ``AdminSession`` and its
arguments, and ``TOOLS`` describes them to the agent."""

import base64
import json
import os
import re

from flask import current_app, request, url_for
from werkzeug.datastructures import MultiDict

from .. import activity, db
from ..mcp_forms import FieldError, Screen, build_payload
from ..models import SiteSetting
from ..version import __version__
from .editor import _BLOCKS_ACTIONS, ACTIONS, _check_blocks, _editor_block_types, _popup_block_types, _prefill
from .session import ADMIN_PREFIX, ToolError, _strip_host, allowed_path, is_delete

# ── Tools ───────────────────────────────────────────────────────────────────


def _site():
    return SiteSetting.query.first()


def tool_list_screens(sess, args):
    from .. import page_templates as PT
    from ..fe_admin_nav import _SECTIONS
    from ..models import CustomForm, FrontendNavItem, Page, Popup

    s = _site()
    hp = s.homepage_page_id if s else None
    sections = []
    for group, items in _SECTIONS:
        for key, label, _icon, endpoint, _act in items:
            if key == "homepage":
                path = f"/tspro/frontend/pages/{hp}/edit" if hp else "/tspro/frontend/pages"
            elif endpoint:
                path = url_for(endpoint)
            else:
                continue
            if allowed_path(path):
                sections.append({"group": group or "", "screen": label, "path": path})
    pages = [
        {
            "id": p.id,
            "title": p.title,
            "address": "/" if p.id == hp else f"/{p.slug}",
            "status": ("private" if p.is_private else "published") if p.is_published else "draft",
            "homepage": p.id == hp,
            "draft_pending": bool(p.draft_json),
            "path": f"/tspro/frontend/pages/{p.id}/edit",
        }
        for p in Page.query.order_by(Page.title).all()
    ]
    popups = [
        {
            "id": p.id,
            "title": p.title,
            "handle": f"#{p.name}",
            "enabled": bool(p.is_enabled),
            "path": f"/tspro/frontend/popups/{p.id}/edit",
        }
        for p in Popup.query.order_by(Popup.title).all()
    ]
    menu = [
        {
            "id": n.id,
            "label": n.label,
            "mega_menu": bool(n.has_megamenu),
            "path": f"/tspro/frontend/header?item={n.id}",
        }
        for n in FrontendNavItem.query.order_by(FrontendNavItem.position).all()
    ]
    templates = [
        {"group": g, "kind": k, "label": PT.KINDS[k]["label"], "path": f"/tspro/frontend/templates?kind={k}"}
        for g, keys in PT.GROUPS
        for k in keys
    ]
    forms = [
        {"id": f.id, "title": f.title, "path": f"/tspro/frontend/forms/custom/{f.id}/edit"}
        for f in CustomForm.query.order_by(CustomForm.title).all()
    ]
    return {
        "frontend_public": bool(s and s.frontend_enabled),
        "access": sess.token.access,
        "sections": sections,
        "pages": pages,
        "popups": popups,
        "menu_items": menu,
        "page_templates": templates,
        "custom_forms": forms,
        "how": (
            "read_screen a path to see its forms and current values; submit_form changes "
            "only the fields you name. list_actions covers the drag-and-drop and toggle "
            "requests no form carries. block_reference describes page and popup blocks."
        ),
    }


def _form_summary(d):
    secs = []
    for f in d["fields"]:
        if f.get("section") and f["section"] not in secs:
            secs.append(f["section"])
    return {"form": d["form"], "action": d["action"], "fields": len(d["fields"]), "sections": secs[:20]}


def tool_read_screen(sess, args):
    path = _req_str(args, "path")
    final, resp = sess.get(path)
    ctype = resp.content_type or ""
    if "application/json" in ctype:
        return {"path": final, "json": resp.get_json()}
    if resp.status_code != 200 or "text/html" not in ctype:
        raise ToolError(f"{final} answered {resp.status_code}")
    screen = Screen(resp.get_data(as_text=True), final)
    out = {"path": final, "title": screen.title()}
    flashes = screen.flashes()
    if flashes:
        out["messages"] = flashes
    forms = screen.forms(allowed_path)
    want = args.get("form")
    described = []
    for sf in forms:
        if want and want not in (sf.key, sf.dom_id, sf.action):
            continue
        described.append(sf.describe(prefill=_prefill(sf)))
    if want and not described:
        raise ToolError(f"No form {want!r} on {final}. Forms: {[sf.key for sf in forms]}")
    size = len(json.dumps(described))
    if not want and size > 60000:
        out["forms"] = [_form_summary(d) for d in described]
        out["note"] = (
            "The forms are large: read one at a time with the form argument "
            "(its key) to see its fields and values."
        )
    else:
        out["forms"] = described
    mm = re.search(r"^/tspro/frontend/header\?(?:.*&)?item=(\d+)", final)
    if mm:
        from ..builder.megamenu import tree_for
        from ..models import FrontendNavItem

        item = db.session.get(FrontendNavItem, int(mm.group(1)))
        if item is not None:
            out["mega_menu_tree"] = tree_for(item)
    if args.get("include_text", True):
        out["text"] = screen.text()
    out["links"] = [l for l in screen.links(allowed_path) if l["path"] != final][:80]
    return out


def _decode_files(files):
    out = {}
    for name, f in (files or {}).items():
        if not isinstance(f, dict) or "content_base64" not in f:
            raise ToolError(f"files.{name} needs filename and content_base64")
        try:
            data = base64.b64decode(f["content_base64"], validate=True)
        except (ValueError, TypeError):
            raise ToolError(f"files.{name}.content_base64 is not valid base64")
        out[name] = {"filename": os.path.basename(f.get("filename") or name), "bytes": data}
    return out


def _require(sess, action):
    if not sess.token.can_write():
        raise ToolError("This token is read only.")
    if is_delete(action) and not sess.token.can_delete():
        raise ToolError(
            "This token may not delete. An admin can make a token with delete "
            "access under Web Frontend → Agent access."
        )


def tool_submit_form(sess, args):
    path = _req_str(args, "path")
    key = _req_str(args, "form")
    changes = args.get("set") or {}
    if not isinstance(changes, dict):
        raise ToolError("set must be an object of field name to value")
    final, resp = sess.get(path)
    if resp.status_code != 200 or "text/html" not in (resp.content_type or ""):
        raise ToolError(f"{final} answered {resp.status_code}")
    screen = Screen(resp.get_data(as_text=True), final)
    sf, forms = screen.find_form(allowed_path, key)
    if sf is None:
        raise ToolError(f"No form {key!r} on {final}. Forms: {[f.key for f in forms]}")
    _require(sess, sf.action)
    if sf.method != "post":
        raise ToolError(f"Form {key!r} is a search or filter form, not a change.")
    if sf.action in _BLOCKS_ACTIONS and "blocks_json" in changes:
        current = dict(sf.current_pairs()[0]).get("blocks_json")
        changes = dict(changes)
        try:
            changes["blocks_json"] = _check_blocks(
                changes["blocks_json"], _BLOCKS_ACTIONS[sf.action], current
            )
        except FieldError as e:
            raise ToolError(str(e))
    files = _decode_files(args.get("files"))
    accepted = {f["name"] for f in sf.describe(include_values=False)["fields"] if f["type"] == "file"}
    unknown = [n for n in files if n not in accepted]
    if unknown:
        raise ToolError(f"{unknown} are not file inputs on this form ({sorted(accepted)})")
    button = args.get("button")
    prefill = _prefill(sf)
    before = MultiDict(sf.current_pairs()[0])
    for name, val in prefill.items():
        if before.get(name, "") == "":
            before.setlist(name, [val])
    try:
        pairs, notes = build_payload(
            sf, changes, remove=args.get("remove") or (), button=button, prefill=prefill
        )
    except FieldError as e:
        raise ToolError(str(e))
    after = MultiDict(pairs)
    changed = sorted(
        {
            n
            for n in set(before.keys()) | set(after.keys())
            if n != "csrf_token" and before.getlist(n) != after.getlist(n)
        }
        | set(files)
    )
    result = sess.post(sf.action, pairs=pairs, files=files, referer=final)
    if notes:
        result["notes"] = notes
    result["changed_fields"] = changed
    _audit(sess, screen.title() or final, sf.action, changed, result)
    return result


def tool_list_actions(sess, args):
    return {
        "actions": ACTIONS,
        "note": (
            "Post these with call_action. <...> parts are ids from list_screens or "
            "read_screen. Anything posted under /tspro/frontend goes through the same "
            "route the admin screen uses."
        ),
    }


def tool_call_action(sess, args):
    path = _req_str(args, "path")
    if not allowed_path(path):
        raise ToolError(f"{path} is outside what agents may change.")
    _require(sess, path)
    fields = args.get("fields") or {}
    body = args.get("json")
    if body is not None and fields:
        raise ToolError("Send either fields (a form post) or json, not both.")
    pairs = []
    merged = dict(fields)
    for name, val in merged.items():
        vals = val if isinstance(val, list) else [val]
        for v in vals:
            if isinstance(v, bool):
                v = "1" if v else ""
            elif isinstance(v, (dict, list)):
                v = json.dumps(v)
            pairs.append((name, "" if v is None else str(v)))
    files = _decode_files(args.get("files"))
    referer = args.get("screen") or ADMIN_PREFIX + "/"
    result = sess.post(
        path, pairs=pairs if body is None else None, json_body=body, files=files, referer=referer
    )
    changed = (
        sorted(fields)
        if body is None
        else ["(json) " + ", ".join(sorted(body)) if isinstance(body, dict) else "(json)"]
    )
    _audit(sess, path, path, changed, result)
    return result


def tool_block_reference(sess, args):
    from ..routes import _PAGE_BLOCK_CATALOG

    kind = args.get("kind") or "page"
    types, defaults_src = _editor_block_types()
    allowed = types if kind == "page" else _popup_block_types()
    catalog = {c["key"]: c["desc"] for c in _PAGE_BLOCK_CATALOG}
    return {
        "kind": kind,
        "shape": (
            'blocks_json is a list of sections: [{"id": "a1b2c3d4", "title": "", '
            '"blocks": [block, ...]}]. A block is {"id": "...", "type": "<type>", '
            '"data": {...}}. A container holds child blocks in data.blocks, and is how '
            "blocks are grouped and laid out in columns (display flex or grid). "
            "Leave section titles empty. Missing ids are filled in. Elements made in "
            'the page builder appear as blocks of type "hw:<element>" (or a container '
            'whose data has "hw"): keep them as they are. Heading, paragraph, image, '
            "button, icon, video and lottie blocks become the builder's own elements when "
            "saved and read back as hw:heading, hw:text, hw:image and so on: to change one, "
            "replace it with a new block of the old type. Container, list, separator, callout, "
            "code and FAQ blocks read back as themselves unless switched to the builder's "
            "own style in the builder, which makes them hw:div, hw:basic_list, "
            "hw:divider, hw:alert, hw:code_block and hw:faq."
        ),
        "types": [{"type": t, "about": catalog.get(t, "")} for t in allowed],
        "editor_defaults_js": defaults_src,
        "how": (
            "Read the page's editor screen, take blocks_json from the page-edit-form, "
            "change it, and submit_form it back. On a published page send "
            "save_action 'draft' to leave the change for a person to review and publish, "
            "or 'publish' to make it live. Every save is kept in the page's History."
        ),
    }


def tool_view_public_page(sess, args):
    path = _req_str(args, "path")
    if not path.startswith("/") or path.startswith("/tspro"):
        raise ToolError("Give a public address such as / or /about.")
    client = current_app.test_client()
    client.environ_base.update(
        {
            "REMOTE_ADDR": request.remote_addr or "127.0.0.1",
            "HTTP_USER_AGENT": "tspro-mcp/" + __version__,
            "tspro.mcp_token_id": sess.token.id,
        }
    )
    resp = client.get(path, base_url=sess.base)
    out = {"path": path, "status": resp.status_code}
    if resp.status_code in (301, 302, 303, 307, 308):
        out["redirect"] = _strip_host(resp.headers.get("Location", ""))
        return out
    if "text/html" in (resp.content_type or ""):
        sc = Screen(resp.get_data(as_text=True), path)
        out["title"] = _text_of(sc.soup.title)
        body = sc.soup.select_one("main") or sc.soup.body or sc.soup
        out["text"] = Screen(str(body), path).text(limit=int(args.get("max_chars") or 8000))
    return out


def _text_of(el):
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)) if el else ""


def tool_recent_changes(sess, args):
    from ..models import ActivityLog

    limit = max(1, min(int(args.get("limit") or 20), 100))
    rows = (
        ActivityLog.query.filter(ActivityLog.action.like("mcp.%"))
        .order_by(ActivityLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return {
        "changes": [
            {
                "at": r.created_at.isoformat() + "Z",
                "by": r.user.username if r.user else None,
                "summary": r.summary,
            }
            for r in rows
        ]
    }


def _audit(sess, where, action, changed, result):
    """One activity-log row per change, under the token's admin."""
    msg = "; ".join(m["message"] for m in result.get("messages", []))[:160]
    fields = ", ".join(changed)[:200]
    summary = f"{sess.token.name}: {where} ({action})" if where != action else f"{sess.token.name}: {action}"
    if fields:
        summary += f", {fields}"
    if msg:
        summary += f". {msg}"
    if not result.get("ok"):
        summary += " [not saved]"
    activity.log(
        "mcp.change" if result.get("ok") else "mcp.failed",
        summary=summary[:500],
        entity_type="mcp_token",
        entity_id=sess.token.id,
        user=sess.user,
    )


def _req_str(args, name):
    v = args.get(name)
    if not isinstance(v, str) or not v.strip():
        raise ToolError(f"{name} is required")
    return v.strip()


_OBJ = {"type": "object"}
TOOLS = [
    {
        "name": "list_screens",
        "title": "List the Web Frontend screens",
        "description": (
            "Lists every Web Frontend admin screen, page, popup, menu item, page "
            "template and custom form, with the path to read it. Start here."
        ),
        "inputSchema": {"type": "object", "properties": {}},
        "annotations": {"readOnlyHint": True},
        "fn": tool_list_screens,
    },
    {
        "name": "read_screen",
        "title": "Read an admin screen",
        "description": (
            "Opens a Web Frontend admin screen (a path under /tspro/frontend) as the "
            "token's admin and returns its forms: each field's name, label, type, "
            "choices and current value, plus the screen's visible text and links. "
            "Pass form to read one large form."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["path"],
            "properties": {
                "path": {"type": "string", "description": "e.g. /tspro/frontend/design"},
                "form": {"type": "string", "description": "a form key from an earlier read"},
                "include_text": {"type": "boolean", "default": True},
            },
        },
        "annotations": {"readOnlyHint": True},
        "fn": tool_read_screen,
    },
    {
        "name": "submit_form",
        "title": "Change a screen's settings",
        "description": (
            "Submits one form on a Web Frontend screen with the fields in set "
            "changed and every other field left as it is, exactly as the admin "
            "saving that form would. Checkboxes take true or false; selects and "
            "radios must use one of the screen's choices; JSON fields take objects "
            "or lists. Returns the screen's own messages."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["path", "form"],
            "properties": {
                "path": {"type": "string", "description": "the screen the form is on"},
                "form": {"type": "string", "description": "the form's key from read_screen"},
                "set": {"type": "object", "description": "field name to new value"},
                "remove": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "fields to leave out of the post, as the page does when a row is removed",
                },
                "files": {"type": "object", "description": "file input name to {filename, content_base64}"},
                "button": {
                    "type": "object",
                    "description": "a named submit button {name, value} from read_screen",
                },
            },
        },
        "annotations": {"destructiveHint": False},
        "fn": tool_submit_form,
    },
    {
        "name": "list_actions",
        "title": "List drag-and-drop and toggle requests",
        "description": (
            "Lists the requests the admin's scripts send that no form carries: "
            "reordering, mega menus, the builder's header and footer, themes, layouts, "
            "page status and revisions, popups, form switches, custom icons."
        ),
        "inputSchema": {"type": "object", "properties": {}},
        "annotations": {"readOnlyHint": True},
        "fn": tool_list_actions,
    },
    {
        "name": "call_action",
        "title": "Send one admin request",
        "description": (
            "Posts one request from list_actions (or any Web Frontend admin route) as "
            "the token's admin: fields for a form post, or json for a JSON post."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["path"],
            "properties": {
                "path": {"type": "string"},
                "fields": {"type": "object"},
                "json": {},
                "files": {"type": "object", "description": "name to {filename, content_base64}"},
                "screen": {"type": "string", "description": "the screen the request belongs to"},
            },
        },
        "annotations": {"destructiveHint": True},
        "fn": tool_call_action,
    },
    {
        "name": "block_reference",
        "title": "Page and popup blocks",
        "description": (
            "Describes blocks_json for pages and popups: the block types the editor "
            "offers, what each does, and the fields the editor gives a new block."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"kind": {"type": "string", "enum": ["page", "popup"], "default": "page"}},
        },
        "annotations": {"readOnlyHint": True},
        "fn": tool_block_reference,
    },
    {
        "name": "view_public_page",
        "title": "View a public page",
        "description": "Fetches a public page as a visitor sees it and returns its title and text.",
        "inputSchema": {
            "type": "object",
            "required": ["path"],
            "properties": {
                "path": {"type": "string", "description": "e.g. / or /about"},
                "max_chars": {"type": "integer", "default": 8000},
            },
        },
        "annotations": {"readOnlyHint": True},
        "fn": tool_view_public_page,
    },
    {
        "name": "recent_changes",
        "title": "Recent agent changes",
        "description": "Lists the latest changes made through this server, newest first.",
        "inputSchema": {
            "type": "object",
            "properties": {"limit": {"type": "integer", "default": 20, "maximum": 100}},
        },
        "annotations": {"readOnlyHint": True},
        "fn": tool_recent_changes,
    },
]
_TOOLS_BY_NAME = {t["name"]: t for t in TOOLS}

INSTRUCTIONS = (
    "Trusted Servants Pro: change the public web frontend (design, branding, header and menu, "
    "footer, page templates, pages, popups, forms, 404 page, redirects, caching, cookie notice, "
    "fonts and icons). Changes go through the admin's own forms as the token's admin, so they "
    "show in the Web Frontend admin at once and a person can review or undo them there; each "
    "one is logged with this token's name. Start with list_screens, read_screen the screen, then "
    "submit_form naming only the fields to change. For a published page, prefer "
    "save_action 'draft' unless asked to publish."
)
