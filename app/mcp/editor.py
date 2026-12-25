# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the agent needs beyond the forms: values the admin's scripts put
into hidden fields, the page editor's block types and new-block defaults
(read from block_editor/catalog.js), the check of a page's or popup's
``blocks_json``, and the requests the admin's scripts send that no form
carries (``ACTIONS``)."""

import json
import os
import re

from flask import current_app

from ..mcp_forms import FieldError
from ..models import SiteSetting

# ── What the agent needs beyond the forms ───────────────────────────────────


def _prefill(sf):
    """Values the admin's scripts put into hidden fields just before the
    form is sent, computed the same way here so an untouched field keeps
    what is saved instead of being sent empty."""
    out = {}
    if sf.action == "/tspro/frontend/utility-bar-save":
        s = SiteSetting.query.first()
        out["utility_left_payload"] = (s.utility_bar_left_json or "[]") if s else "[]"
        out["utility_right_payload"] = (s.utility_bar_right_json or "[]") if s else "[]"
        # Its radio list is drawn by the page's script from the items.
        out["utility_bar_mobile_default"] = (s.utility_bar_mobile_default or "") if s else ""
    order = sf.form.find(attrs={"data-field-order": True})
    if order is not None and order.get("name"):
        cards = sf.form.select("[data-field-card]")
        out[order["name"]] = ",".join(c.get("data-field-idx", "") for c in cards)
    return out


def _editor_block_types():
    """The page editor's block types, read from its own script so the two
    can't drift."""
    path = os.path.join(current_app.static_folder, "js", "block_editor", "catalog.js")
    try:
        src = open(path, encoding="utf-8").read()
    except OSError:
        return [], ""
    m = re.search(r"const BLOCK_TYPES = \[(.*?)\];", src, re.S)
    types = re.findall(r"type:\s*'([a-z0-9_]+)'", m.group(1)) if m else []
    d = re.search(r"\n  function blankBlock\(type\) \{\n(.*?)\n  \}\n", src, re.S)
    return types, (d.group(1) if d else "")


def _js_literal(src):
    """Turn a plain JavaScript object literal (comments, bare keys, single
    quotes, trailing commas) into Python data."""
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if c == "/" and src[i : i + 2] == "//":
            i = src.find("\n", i)
            i = n if i < 0 else i
            continue
        if c == "/" and src[i : i + 2] == "/*":
            i = src.find("*/", i) + 2
            continue
        if c in "'\"":
            j, buf = i + 1, []
            while src[j] != c:
                if src[j] == "\\":
                    buf.append(src[j : j + 2])
                    j += 2
                    continue
                buf.append(src[j])
                j += 1
            s = "".join(buf).replace("\\'", "'")
            out.append(json.dumps(json.loads('"' + s.replace('"', '\\"') + '"')))
            i = j + 1
            continue
        out.append(c)
        i += 1
    text = "".join(out)
    text = re.sub(r"([{,]\s*)([A-Za-z_$][\w$]*)\s*:", r'\1"\2":', text)
    text = re.sub(r",(\s*[}\]])", r"\1", text)
    return json.loads(text)


_DEFAULTS_CACHE = {}


def _editor_block_defaults():
    """``{type: data}`` for a new block, from the editor's ``blankBlock``,
    so a block an agent writes carries every field the editor would give
    it (the public templates expect them all)."""
    path = os.path.join(current_app.static_folder, "js", "block_editor", "catalog.js")
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return {}
    if _DEFAULTS_CACHE.get("mtime") == mtime:
        return _DEFAULTS_CACHE["data"]
    src = open(path, encoding="utf-8").read()
    data = {}
    typo = re.search(r"const TYPO_DEFAULTS = (\{.*?\});", src, re.S)
    body = re.search(r"function blankBlock\(type\) \{\s*const d = (\{.*?\n    \})\[type\]", src, re.S)
    if typo and body:
        try:
            typo_src = typo.group(1).strip()[1:-1]
            data = _js_literal(body.group(1).replace("...TYPO_DEFAULTS", typo_src))
        except (ValueError, IndexError) as e:
            current_app.logger.warning("mcp: could not read block defaults: %s", e)
            data = {}
    _DEFAULTS_CACHE.update(mtime=mtime, data=data)
    return data


def _with_defaults(default, given):
    """The editor's defaults under the given data, nested objects merged
    the same way; lists and values as given."""
    out = json.loads(json.dumps(default))
    for k, v in given.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _with_defaults(out[k], v)
        else:
            out[k] = v
    return out


def _popup_block_types():
    from ..routes import _POPUP_ALLOWED_BLOCK_TYPES

    return list(_POPUP_ALLOWED_BLOCK_TYPES)


_BLOCKS_ACTIONS = {"/tspro/frontend/pages/save": "page", "/tspro/frontend/popups/save": "popup"}


def _check_blocks(raw, kind, current_raw):
    """Validate ``blocks_json`` for a page or popup the way the editor would
    produce it, filling in missing ids. Returns the JSON string to send."""
    try:
        sections = json.loads(raw) if isinstance(raw, str) else raw
    except ValueError as e:
        raise FieldError(f"blocks_json is not valid JSON: {e}")
    if not isinstance(sections, list):
        raise FieldError(
            'blocks_json must be a list of sections: [{"id": "...", "title": "", "blocks": [...]}]'
        )
    allowed = _editor_block_types()[0] if kind == "page" else _popup_block_types()
    allowed = set(allowed)
    try:
        current = [s for s in json.loads(current_raw or "[]") if isinstance(s, dict)]
    except ValueError:
        current = []
    old = {s.get("id"): (s.get("title") or "") for s in current}
    existing = {}

    def _index(blocks):
        for b in blocks or []:
            if isinstance(b, dict):
                existing[b.get("id")] = b.get("type")
                if b.get("type") == "container":
                    _index((b.get("data") or {}).get("blocks"))

    for sec in current:
        _index(sec.get("blocks"))
    import secrets as _secrets

    defaults = _editor_block_defaults()

    def _id():
        return _secrets.token_hex(4)

    def _walk(blocks, where):
        if not isinstance(blocks, list):
            raise FieldError(f"{where}: blocks must be a list")
        for i, b in enumerate(blocks):
            at = f"{where}[{i}]"
            if not isinstance(b, dict):
                raise FieldError(f"{at}: a block is an object with id, type and data")
            t = b.get("type")
            # An element made in the builder (app/builder/legacy.py) rides
            # along as it is: "hw:<type>", or a container whose data
            # names it ("hw").
            if isinstance(t, str) and t.startswith("hw:"):
                continue
            if t not in allowed:
                hint = (
                    " Use a container block (data.display 'grid', data.grid_columns "
                    "'repeat(2, 1fr)') holding the column containers."
                    if t in ("split", "split3", "columns")
                    else ""
                )
                raise FieldError(
                    f"{at}: block type {t!r} is not one the {kind} editor offers: {sorted(allowed)}.{hint}"
                )
            b.setdefault("id", _id())
            if not isinstance(b.get("data"), dict):
                b["data"] = {}
            # A new block gets the fields the editor gives a new block; one
            # already on the page keeps exactly what it has.
            if t in defaults and existing.get(b["id"]) != t:
                b["data"] = _with_defaults(defaults[t], b["data"])
            if t == "container":
                b["data"].setdefault("blocks", [])
                _walk(b["data"]["blocks"], f"{at}.data.blocks")

    for i, sec in enumerate(sections):
        if not isinstance(sec, dict):
            raise FieldError(f"section {i}: a section is an object with id, title and blocks")
        sec.setdefault("id", _id())
        title = sec.get("title") or ""
        if title and title != old.get(sec["id"]):
            raise FieldError(
                f"section {i}: section titles are not used; leave title empty and "
                "group blocks with a container block (give it a heading block)."
            )
        sec["title"] = title
        sec.setdefault("blocks", [])
        _walk(sec["blocks"], f"section {i}.blocks")
    return json.dumps(sections)


# Requests the admin's scripts send that no form on a screen carries.
ACTIONS = [
    {
        "path": "/tspro/frontend/nav-items/reorder",
        "body": "json",
        "screen": "/tspro/frontend/header",
        "params": {"order": "list of menu item ids, in the new order"},
        "does": "Reorders the top-level menu items (Header → Menu, drag to reorder).",
    },
    {
        "path": "/tspro/frontend/theme-save",
        "body": "form",
        "screen": "/tspro/frontend/design",
        "params": {"frontend_theme": "theme key", "restore_mode": "last | default"},
        "does": "Applies a theme. Switching keeps the old theme's look so it can be restored.",
    },
    {
        "path": "/tspro/frontend/design/reset",
        "body": "form",
        "screen": "/tspro/frontend/design",
        "params": {},
        "does": "Clears every design override (delete access needed).",
    },
    {
        "path": "/tspro/frontend/custom-layout/save",
        "body": "json",
        "screen": "/tspro/frontend/footer",
        "params": {"kind": "homepage | footer | page", "name": "text", "blocks": "list of layout blocks"},
        "does": "Saves a new custom layout to the layout picker.",
    },
    {
        "path": "/tspro/frontend/custom-layout/<key>/update",
        "body": "json",
        "screen": "/tspro/frontend/footer",
        "params": {"name": "text", "blocks": "list"},
        "does": "Replaces a custom layout's name and blocks.",
    },
    {
        "path": "/tspro/frontend/custom-layout/<key>/delete",
        "body": "form",
        "screen": "/tspro/frontend/footer",
        "params": {},
        "does": "Deletes a custom layout (built-in layouts can't be deleted).",
    },
    {
        "path": "/tspro/frontend/builder/<header|footer>/use",
        "body": "form",
        "screen": "/tspro/frontend/<header|footer>",
        "params": {"on": "1 | 0"},
        "does": "Shows the header or footer made in the page builder (alpha) (1) or the theme's or layout's (0).",
    },
    {
        "path": "/tspro/frontend/builder/<header|footer>/reset",
        "body": "form",
        "screen": "/tspro/frontend/<header|footer>",
        "params": {},
        "does": "Deletes the header or footer made in the page builder (alpha); the theme's or layout's shows.",
    },
    {
        "path": "/tspro/frontend/builder/megamenu/<item_id>/save",
        "body": "json",
        "screen": "/tspro/frontend/header?item=<item_id>",
        "params": {
            "tree": "the mega menu's builder tree (read_screen on the item's Header screen gives it as "
            "mega_menu_tree): a root whose children are mm_column elements holding mm_link, "
            "mm_title, mm_button, mm_section, mm_search and mm_login elements, their values "
            "under props.content.mm (label, url, icon_before, icon_after, *_color, *_size, "
            "link_size_pct, custom_color, button_style pill | rounded, open_in_new_tab, "
            "form_trigger)"
        },
        "does": "Saves a menu item's mega menu; the public site draws it from then on.",
    },
    {
        "path": "/tspro/frontend/builder/megamenu/<item_id>/reset",
        "body": "form",
        "screen": "/tspro/frontend/header?item=<item_id>",
        "params": {},
        "does": "Deletes the mega menu made in the builder; the columns it was made from show again.",
    },
    {
        "path": "/tspro/frontend/pages/<page_id>/status",
        "body": "form",
        "screen": "/tspro/frontend/pages/<page_id>/edit",
        "params": {"status": "draft | published | private"},
        "does": "Changes a page's visibility.",
    },
    {
        "path": "/tspro/frontend/pages/<page_id>/revisions/<revision_id>/restore",
        "body": "form",
        "screen": "/tspro/frontend/pages/<page_id>/edit",
        "params": {},
        "does": "Puts an earlier revision into the page's draft for review (list them by reading "
        "/tspro/frontend/pages/<page_id>/revisions).",
    },
    {
        "path": "/tspro/frontend/pages/<page_id>/discard-draft",
        "body": "form",
        "screen": "/tspro/frontend/pages/<page_id>/edit",
        "params": {},
        "does": "Drops a published page's unpublished draft.",
    },
    {
        "path": "/tspro/frontend/popups/create",
        "body": "form",
        "screen": "/tspro/frontend/popups",
        "params": {
            "title": "text",
            "name": "optional handle (#name opens it)",
            "status": "enabled | disabled",
        },
        "does": "Creates a popup; the reply redirects to its editor.",
    },
    {
        "path": "/tspro/frontend/popups/<popup_id>/delete",
        "body": "form",
        "screen": "/tspro/frontend/popups",
        "params": {},
        "does": "Deletes a popup.",
    },
    {
        "path": "/tspro/frontend/forms/<key>/toggle",
        "body": "json",
        "screen": "/tspro/frontend/forms",
        "params": {"enabled": "true or false"},
        "does": "Turns a built-in form on or off.",
    },
    {
        "path": "/tspro/frontend/forms/custom/<form_id>/toggle",
        "body": "json",
        "screen": "/tspro/frontend/forms",
        "params": {"enabled": "true or false"},
        "does": "Turns a custom form on or off.",
    },
    {
        "path": "/tspro/frontend/redirects/slug-history/<history_id>/save",
        "body": "form",
        "screen": "/tspro/frontend/redirects",
        "params": {"old_slug": "old address", "new_slug": "current address"},
        "does": "Edits an automatic redirect left by a renamed item.",
    },
    {
        "path": "/tspro/frontend/custom-icon/upload",
        "body": "form",
        "screen": "/tspro/frontend/fonts-icons",
        "params": {"icon": "file (SVG or PNG, up to 512 KB), sent in files"},
        "does": "Adds a custom icon to the icon library (use it as custom:<id>).",
    },
    {
        "path": "/tspro/frontend/custom-icon/<icon_id>/delete",
        "body": "form",
        "screen": "/tspro/frontend/fonts-icons",
        "params": {},
        "does": "Deletes a custom icon.",
    },
    {
        "path": "/tspro/frontend/custom-font/<font_id>/delete",
        "body": "form",
        "screen": "/tspro/frontend/fonts-icons",
        "params": {},
        "does": "Deletes a custom font.",
    },
]
