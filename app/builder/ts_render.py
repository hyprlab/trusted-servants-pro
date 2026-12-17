# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pages and popups rendered from their tree, through the macros that drew
them before the builder came from Hyprweb, so they look the same.

A TS Pro element (``ts_paragraph``, ``ts_container``...) renders as its
block did: the page's ``pp_block`` (templates/frontend/_pp_blocks.html) or
the popup's ``render_block`` (templates/_blocks.html), given the block's
data (legacy.View). A block that holds others is rendered with a marker in
each child's place (``<!--tc:ID-->``) and the children, rendered on their
own, are put in afterwards. The markers sit exactly where the old macros
drew each child, so the HTML is the same byte for byte; and a child may be
any element, Hyprweb's included.

Every element at the top of a page sits in a section, as each block at the
top did. Hyprweb's elements render through the builder's own templates,
and their CSS and the site runtime are added to the page only when a page
has some (``Rendered``).
"""

from __future__ import annotations

import re

from flask import current_app
from jinja2 import pass_context
from markupsafe import Markup

from . import legacy as L
from . import render as R

MARK_RE = re.compile(r"<!--tc:([A-Za-z0-9_-]+)-->")
_HW_EL_RE = re.compile(r'class="(?:[^"]*\s)?hw-el(?:\s[^"]*)?"')
_START_TAG_RE = re.compile(
    r"\s*(?:<!--.*?-->\s*|<style\b[^>]*>.*?</style>\s*)*<([a-zA-Z][a-zA-Z0-9-]*)(\s[^>]*)?>", re.S
)
_CLASS_RE = re.compile(r'\sclass="([^"]*)"')


class State:
    """What a page or popup render shares: its blocks, the macros that draw
    them, and how (``flavor``: "page" or "popup")."""

    def __init__(self, view: L.View, macros, flavor: str, keep_markers: bool = False):
        self.view = view
        self.macros = macros
        self.flavor = flavor
        self.keep_markers = keep_markers  # the builder's canvas puts the children in itself


def _stub(node_id: str) -> dict:
    return {"id": node_id, "type": L.STUB_TYPE, "data": {}}


def _draw(state: State, block: dict) -> str:
    if state.flavor == "popup":
        return str(state.macros.render_block(block))
    return str(state.macros.pp_block(block))


def _with_stubs(block: dict, node: dict) -> dict:
    """The block with a marker in each child's place."""
    data = dict(block.get("data") or {})
    kids = node.get("children") or []
    if "blocks" in data:
        if any(c.get("type") == L.node_type("cell") for c in kids):
            ids = [
                g["id"]
                for c in kids
                for g in (c.get("children") or [] if c.get("type") == L.node_type("cell") else [c])
            ]
        else:
            ids = [c["id"] for c in kids]
        data["blocks"] = [_stub(i) for i in ids]
    out = dict(block)
    out["data"] = data
    return out


def _children_html(node: dict, doc_id, ctx) -> dict[str, str]:
    out = {}
    for child in node.get("children") or []:
        if child.get("type") == L.node_type("cell"):
            out.update(_children_html(child, doc_id, ctx))
            continue
        html = R.render_element(child, doc_id, ctx)
        out[child["id"]] = "" if html is None else str(html)
    return out


def splice(html: str, parts: dict[str, str]) -> str:
    return MARK_RE.sub(lambda m: parts.get(m.group(1), ""), html)


def _settings_used(p: dict) -> bool:
    def filled(v):
        if isinstance(v, dict):
            return any(filled(x) for x in v.values())
        if isinstance(v, list):
            return len(v) > 0
        return v not in (None, "", False)

    return filled(p.get("settings") or {})


def _inject(html: str, attrs: str) -> str:
    """The element's own attributes (classes, id, the canvas's data-hw-id)
    added to the first tag its block drew."""
    m = _START_TAG_RE.match(html)
    if not m:
        return html
    tag_start = m.start(1) - 1
    tag_end = m.end()
    tag = html[tag_start:tag_end]
    cls_m = re.search(r'class="([^"]*)"', attrs)
    extra_cls = cls_m.group(1) if cls_m else ""
    rest = re.sub(r'\s*class="[^"]*"', "", attrs).strip()
    existing = _CLASS_RE.search(tag)
    if existing:
        tag = (
            tag[: existing.start(1)] + (existing.group(1) + " " + extra_cls).strip() + tag[existing.end(1) :]
        )
    elif extra_cls:
        tag = tag[: len(m.group(1)) + 1] + f' class="{extra_cls}"' + tag[len(m.group(1)) + 1 :]
    if rest:
        # An ID set in Settings replaces the one the block drew itself.
        if re.search(r'(^|\s)id="', rest) and re.search(r'\sid="', tag):
            tag = re.sub(r'\sid="[^"]*"', "", tag)
        close = tag.rstrip(">").rstrip("/")
        tag = close + " " + rest + tag[len(close) :]
    return html[:tag_start] + tag + html[tag_end:]


def _cell_ids(html: str, node: dict, ctx) -> str:
    """In the canvas, each grid column the block drew carries its cell's id,
    so it can be selected and dropped into."""
    cells = [c for c in node.get("children") or [] if c.get("type") == L.node_type("cell")]
    if not (ctx.builder and cells):
        return html
    it = iter(cells)

    def add(m):
        c = next(it, None)
        return m.group(0) if c is None else m.group(0) + f' data-hw-id="{R.esc(c["id"])}"'

    return re.sub(r'<div class="fe-pp-grid-cell"', add, html)


def render_node(node, p, doc_id, ctx) -> Markup:
    """A TS Pro element (registry RENDERERS)."""
    state: State = ctx.ts
    t = node.get("type") or ""
    block = state.view.blocks.get(node["id"])
    if block is None:
        block = L.View({"children": [node]}).blocks.get(node["id"]) or {"type": L.block_type(t), "data": {}}
    if t == L.node_type("cell"):
        html = "".join(_children_html(node, doc_id, ctx).values())
        return Markup(html)
    if t == L.node_type("section"):
        sec = state.view.section_of.get(node["id"]) or {"title": "", "blocks": []}
        sec = dict(sec)
        if "blocks" in sec:
            sec["blocks"] = [_stub(c["id"]) for c in node.get("children") or []]
        html = section_html(state, [sec])
    else:
        html = _draw(state, _with_stubs(block, node))
        html = _cell_ids(html, node, ctx)
    if not state.keep_markers:
        html = splice(html, _children_html(node, doc_id, ctx))
    cls = R.element_class(doc_id, node["id"])
    used = _settings_used(p)
    if used:
        # Only the Settings tab (custom CSS, wrapper styles...) compiles to
        # CSS for a TS Pro block; most have none, and skip the work.
        R.style(t, p, cls, ctx)
    if ctx.builder or used:
        html = _inject(html, str(R.attrs_for(t, node["id"], doc_id, p, ctx.builder)()))
    return Markup(html)


def section_html(state: State, sections: list) -> str:
    if state.flavor == "popup":
        return str(state.macros.render_sections(sections))
    return "".join(str(state.macros.pp_section(sec)) for sec in sections)


def _visible(node: dict, ctx) -> bool:
    from . import conditions
    from . import tree as T

    props = node.get("props") or {}
    if ctx.builder:
        return True
    return conditions.check(T.get_path(props, "settings.conditions.conditions")) and not T.get_path(
        props, "settings.advanced.draft"
    )


def top_level(state: State, doc_id, ctx) -> str:
    """Every element at the top: sections as they are, anything else in a
    section of its own, drawn as the page always drew its sections."""
    sections, parts, own = [], {}, {}
    for node in state.view.tree.get("children") or []:
        if node.get("type") == L.node_type("section"):
            if not _visible(node, ctx):
                continue
            sec = dict(state.view.section_of.get(node["id"]) or {"title": "", "blocks": []})
            if "blocks" in sec:
                sec["blocks"] = [_stub(c["id"]) for c in node.get("children") or []]
            parts.update(_children_html(node, doc_id, ctx))
            p = R._resolved(R.registry.get(node["type"]) or {}, node, ctx)
            if _settings_used(p):
                R.style(node["type"], p, R.element_class(doc_id, node["id"]), ctx)
                own[len(sections)] = str(R.attrs_for(node["type"], node["id"], doc_id, p, False)())
            sections.append(sec)
            continue
        html = R.render_element(node, doc_id, ctx)
        if html is None:
            continue
        sections.append({"title": "", "blocks": [_stub(node["id"])]})
        parts[node["id"]] = str(html)
    if state.flavor == "popup":
        return splice(section_html(state, sections), parts)
    out = []
    for i, sec in enumerate(sections):
        html = section_html(state, [sec])
        if i in own:
            html = _inject(html, own[i])
        out.append(splice(html, parts))
    return "".join(out)


# ———— Entry points ————


def _context(view: L.View, macros, flavor: str, doc_id, builder: bool = False, keep_markers: bool = False):
    ctx = R.RenderContext(builder=builder)
    ctx.ts = State(view, macros, flavor, keep_markers)
    ctx.doc_id = doc_id
    # What the builder's own templates read of where they are drawn
    # (render.template_ctx): a page or a popup, and each heading's anchor
    # for the wiki sidebar (frontend._collect_page_headings wrote them).
    ctx.surface = flavor
    ctx.anchors = {
        nid: b["data"]["_anchor"]
        for nid, b in view.blocks.items()
        if isinstance(b.get("data"), dict) and b["data"].get("_anchor")
    }
    return ctx


def page_macros(context_vars: dict):
    return current_app.jinja_env.get_template("frontend/_pp_blocks.html").make_module(context_vars)


def popup_macros():
    return current_app.jinja_env.get_template("_blocks.html").module


class Rendered:
    """A page's or popup's HTML, with the CSS and runtime its Hyprweb
    elements need (both empty when it has none)."""

    def __init__(self, html: str, ctx):
        self.html = Markup(html)
        self.css = ctx.sheet.text()
        # The elements the site theme styles (Text, Heading...: render.is_theme)
        # need nothing of the runtime's, unless one is drawn with Hyprweb's
        # own markup (a YouTube video: its classes start "hw-").
        self.uses = {t for t in ctx.uses if not L.is_ts(t) and not R.is_theme(t)}
        self.fonts = sorted(ctx.fonts)
        # The runtime plays animations, interactions and sticky elements,
        # and runs the builder's own elements.
        self.needs_runtime = bool(self.uses) or "data-hw-" in self.html or bool(_HW_EL_RE.search(self.html))
        try:
            from flask import g

            g._builder_rendered = getattr(g, "_builder_rendered", []) + [self]
        except RuntimeError:
            pass

    def __html__(self):
        return self.html

    def __str__(self):
        return str(self.html)


def render_view(view: L.View, flavor: str, doc_id, context_vars: dict | None = None) -> Rendered:
    macros = popup_macros() if flavor == "popup" else page_macros(context_vars or {})
    ctx = _context(view, macros, flavor, doc_id)
    return Rendered(top_level(ctx.ts, doc_id, ctx), ctx)


@pass_context
def render_page_view(context, view, doc_id=0):
    """The page's content, from page.html: ``{{ render_page_view(page_view) }}``."""
    return render_view(view, "page", doc_id, context.get_all())


@pass_context
def render_popup_view(context, view, doc_id=0):
    return render_view(view, "popup", doc_id, context.get_all())


HEAD_MARK = "<!--hw-head-->"
HEAD_STYLES_START = "<!--hw-styles-->"
HEAD_STYLES_END = "<!--/hw-styles-->"


def move_styles_to_head(html: str) -> str:
    """A rendered page with its builder styles moved from the end of the
    body to the head's mark (frontend/base.html), and the marks gone: a
    page without builder elements comes out exactly as it went in."""
    if HEAD_MARK not in html and HEAD_STYLES_START not in html:
        return html
    styles = ""
    start = html.find(HEAD_STYLES_START)
    end = html.find(HEAD_STYLES_END, start + 1) if start != -1 else -1
    if start != -1 and end != -1 and HEAD_MARK in html[:start]:
        styles = html[start + len(HEAD_STYLES_START) : end]
        html = html[:start] + html[end + len(HEAD_STYLES_END) :]
    html = html.replace(HEAD_MARK, styles, 1)
    return html.replace(HEAD_STYLES_START, "").replace(HEAD_STYLES_END, "")


def builder_assets() -> Markup:
    """What a page's builder elements need, at the end of its body: their
    CSS, the global styles and the site runtime. Nothing at all for a page
    of TS Pro blocks alone, so those pages are exactly as they were."""
    from flask import g, url_for

    from . import styles

    items = getattr(g, "_builder_rendered", [])
    css = "".join(r.css for r in items)
    runtime = any(r.needs_runtime for r in items)
    if not (css or runtime) or getattr(g, "_builder_assets_done", False):
        return Markup("")
    g._builder_assets_done = True
    from ..builder_routes import runtime_version

    # The styles go up into the head (move_styles_to_head) so nothing is
    # drawn before them; the runtime's script stays at the end.
    out = [HEAD_STYLES_START]
    if runtime:
        fonts = sorted({f for r in items for f in r.fonts})
        out.append('<style id="hw-global-css">' + styles.css(styles.get()).replace("</", "<\\/") + "</style>")
        out.append(
            f'<link rel="stylesheet" href="{url_for("builder_runtime.runtime", ext="css", v=runtime_version())}">'
        )
        url = styles.google_fonts_url(set(fonts)) if fonts else ""
        if url:
            out.append(f'<link rel="stylesheet" href="{R.esc(url)}">')
    if css:
        out.append('<style id="hw-page-css">' + css.replace("</", "<\\/") + "</style>")
    out.append(HEAD_STYLES_END)
    if runtime:
        out.append(
            f'<script src="{url_for("builder_runtime.runtime", ext="js", v=runtime_version())}"></script>'
        )
    return Markup("".join(out))


def register(app) -> None:
    @app.after_request
    def _builder_styles_to_head(resp):
        if (
            resp.direct_passthrough
            or resp.is_streamed
            or resp.mimetype != "text/html"
            or resp.headers.get("Content-Encoding")
        ):
            return resp
        data = resp.get_data(as_text=True)
        if HEAD_MARK in data or HEAD_STYLES_START in data:
            resp.set_data(move_styles_to_head(data))
        return resp

    from .site_convert import render_site_part, site_part_on

    app.jinja_env.globals.update(render_site_part=render_site_part, site_part_on=site_part_on)
    from .megamenu import mm_canvas, render_megamenu

    app.jinja_env.globals.update(mm_canvas=mm_canvas, render_megamenu=render_megamenu)
    app.jinja_env.globals.update(
        render_page_view=render_page_view,
        render_popup_view=render_popup_view,
        builder_view=lambda raw: L.View(L.load(raw)),
        builder_assets=builder_assets,
    )
    # What the builder's templates borrow of TS Pro's: its icons (the Icon
    # element), its link guard, and its allowlist for rich text, which
    # Text, Heading and Button hold as HTML now (it was markdown).
    env = R.template_env()
    env.globals["ts_icon"] = app.jinja_env.globals["icon"]
    env.filters["safe_url"] = app.jinja_env.filters["safe_url"]
    R.RICH_CLEAN = app.jinja_env.filters["safe_rich_html"]
