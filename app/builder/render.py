"""A document's tree of elements to HTML and CSS.

Each element renders through its template (builder/elements/<type>.html)
with these names, the same in Jinja2 here and in Nunjucks in the builder:

    p           the props, defaults merged in, dynamic values resolved
    el          {"id", "type", "cls"}: the element's id, type and unique class
    children    the children's HTML, for containers
    items       each child as {"id", "type", "p", "html"}, for parents that
                lay their children out themselves (tabs, sliders)
    ctx         {"builder": bool, "doc": id}
    attrs(extra)     the root's attributes; every template's root carries them
    link(v)          a link prop's address
    link_attrs(v)    href, target and rel, ready to put in a tag
    icon(v, cls)     an icon prop as SVG
    img(v), alt(v)   an image prop's address and alternative text
    rich(v)          trusted HTML, unescaped
    nl2br(v)         text with its line breaks kept
    json(v)          compact JSON, for data attributes

Templates stay inside what both engines read alike: no {% if list %} (an
empty list is true in JavaScript: use |length), no printing booleans or None,
no keyword arguments to filters. docs/BUILDER.md has the full list.
"""

from __future__ import annotations

import json
import re
import secrets
from functools import cache
from html import escape as _esc

from jinja2 import ChainableUndefined, Environment, FileSystemLoader
from markupsafe import Markup

from . import conditions, css, dynamic, merged, presets, registry
from . import tree as T
from .breakpoints import normalize as normalize_bps
from .registry import ELEMENTS_DIR

# TS Pro block ids are 8 to 32 characters of [a-z0-9], some older ones
# with capitals, dashes or underscores; they are kept as they are.
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
CLASS_RE = re.compile(r"^-?[_a-zA-Z][_a-zA-Z0-9-]*$")
ATTR_RE = re.compile(r"^[a-zA-Z_:][-a-zA-Z0-9_:.]*$")
VIEWBOX_RE = re.compile(r"^-?[\d.]+(?:[ ,]+-?[\d.]+){3}$")
MAX_DEPTH = 40


class _ElementEnvironment(Environment):
    """Reads p.items as the prop "items", as Nunjucks does, not as the
    dict's method."""

    def getattr(self, obj, attribute):
        if isinstance(obj, dict) and attribute in obj:
            return obj[attribute]
        return super().getattr(obj, attribute)


_env = _ElementEnvironment(
    loader=FileSystemLoader(str(ELEMENTS_DIR)),
    autoescape=True,
    undefined=ChainableUndefined,
    finalize=lambda v: "" if v is None or v is False or v is True else v,
    trim_blocks=True,
    lstrip_blocks=True,
    auto_reload=True,
)


def esc(v) -> str:
    """HTML escaping, as the builder's render.js does it."""
    return _esc("" if v is None else str(v), quote=True).replace("&#x27;", "&#39;")


def new_id() -> str:
    alphabet = "abcdefghijklmnopqrstuvwxyz0123456789"
    return secrets.choice(alphabet[:26]) + "".join(secrets.choice(alphabet) for _ in range(5))


def empty_tree() -> dict:
    return {"id": "root", "type": "root", "props": {}, "children": []}


def load_tree(raw: str) -> dict:
    try:
        tree = json.loads(raw) if raw else empty_tree()
    except ValueError:
        tree = empty_tree()
    if not isinstance(tree, dict) or tree.get("type") != "root":
        tree = empty_tree()
    return upgrade_tree(tree)


def upgrade_tree(tree: dict) -> dict:
    """Every element's props in their current shape (registry.upgrade_props)."""
    for node in walk(tree):
        # TS Pro's blocks are converted to their current shape as they load
        # (builder/legacy.py) and have no older one to come from.
        if str(node.get("type") or "").startswith("ts_") or merged.is_site(
            node.get("type"), node.get("props")
        ):
            continue
        if node.get("type") != "root" and isinstance(node.get("props"), dict):
            node["props"] = registry.upgrade_props(str(node.get("type")), node["props"])
            registry.definitions()
            new = registry.upgrade_node(node)
            if new is not node:
                node.clear()
                node.update(new)
            node["props"] = normalize_bps(node.get("props") or {})
    return tree


def walk(node: dict):
    yield node
    for child in node.get("children") or []:
        if isinstance(child, dict):
            yield from walk(child)


def find(tree: dict, el_id: str) -> dict | None:
    for node in walk(tree):
        if node.get("id") == el_id:
            return node
    return None


def clean_tree(tree) -> dict:
    """A tree as stored: known shape, unique ids, no nulls, depth limited.
    Unknown element types are kept (an element removed in a later version
    stays in the document rather than being lost)."""
    seen = set()

    def clean(node, depth):
        if not isinstance(node, dict) or depth > MAX_DEPTH:
            return None
        el_id = str(node.get("id") or "")
        if not ID_RE.match(el_id) or el_id in seen:
            el_id = new_id()
        seen.add(el_id)
        props = node.get("props") if isinstance(node.get("props"), dict) else {}
        props = {str(k): v for k, v in props.items() if v is not None}
        children = [c for c in (clean(c, depth + 1) for c in node.get("children") or []) if c]
        return {
            "id": el_id,
            "type": str(node.get("type") or "div")[:40],
            "props": props,
            "children": children,
        }

    out = clean(tree, 0) or empty_tree()
    out["id"], out["type"] = "root", "root"
    return upgrade_tree(out)


def regenerate_ids(node: dict) -> dict:
    """A copy with fresh ids, for pasting and duplicating."""
    return {
        "id": new_id(),
        "type": node.get("type"),
        "props": json.loads(json.dumps(node.get("props") or {})),
        "children": [regenerate_ids(c) for c in node.get("children") or []],
    }


class RenderContext:
    def __init__(self, dyn: dynamic.Context | None = None, builder: bool = False, link_resolver=None):
        self.dyn = dyn or dynamic.Context()
        self.builder = builder
        self.sheet = css.Sheet()
        self.styled: set[str] = set()  # unique classes already compiled
        self.blocks: list[int] = []  # global blocks being rendered, against loops
        self.depth = 0
        self.links = link_resolver or LinkResolver()
        self.content_html: Markup | None = None  # what a Post Content element shows inside a page template
        self.uses: set[str] = set()  # element types on the page, for the runtime's needs
        self.fonts: set[str] = set()


class LinkResolver:
    """Link props to addresses, looking pages, posts and entries up once.

    A link is Breakdance's {"type": "url" | "lightbox" | "contact" | "action",
    "url", "openInNewTab", "nofollow", "ref": {"kind", "id"}, "lightbox":
    {"type", "image", "video", "disableAutoplay"}, "contact": {"type", "email",
    "subject", "message", "phoneNumber"}, "action": {"type", "popupOptions":
    {"popupId", "popupAction"}, "sliderOptions": {...}}, "html": {"id",
    "attributes"}}, or Hyprweb's older {"type": url|page|post|entry|anchor|
    email|phone|popup|close_popup, "url", "id", "new_tab", "nofollow"};
    ``normalize_link`` reads both. render.js has the twin."""

    def __init__(self):
        self.cache: dict[str, str] = {}
        self.popups: set[int] = set()  # popups the page's links act on

    def href(self, v) -> str:
        if isinstance(v, str):
            return v
        n = normalize_link(v)
        if n is None:
            return ""
        t = n["type"]
        if t == "url":
            ref = _d(n.get("ref"))
            if ref.get("kind") in ("page", "post", "entry") and ref.get("id") not in (None, ""):
                key = f"{ref['kind']}:{ref['id']}"
                if key not in self.cache:
                    self.cache[key] = self._lookup(ref["kind"], ref["id"])
                return self.cache[key] or _text(n.get("url"))
            return _text(n.get("url"))
        if t == "lightbox":
            lb = _d(n.get("lightbox"))
            if lb.get("type") == "video":
                video = lb.get("video")
                return (
                    _text(video.get("embedUrl") or video.get("url"))
                    if isinstance(video, dict)
                    else _text(video)
                )
            image = lb.get("image")
            return _text(image.get("url")) if isinstance(image, dict) else _text(image)
        if t == "contact":
            return contact_href(_d(n.get("contact")))
        if t == "action":
            a = _d(n.get("action"))
            if a.get("type") == "popup":
                po = _d(a.get("popupOptions"))
                pid = _text(po.get("popupId")).strip()
                act = po.get("popupAction") or po.get("action") or "open"
                if pid.isdigit():
                    self.popups.add(int(pid))
                if act == "close":
                    return "#hw-close-popup"
                if not pid:
                    return "#"
                return f"#hw-toggle-popup-{pid}" if act == "toggle" else f"#hw-popup-{pid}"
            return "#"
        return ""

    def _lookup(self, t, ident) -> str:
        from .host import page_url

        return page_url(ident) if t == "page" else ""


def _text(v) -> str:
    if v is None or isinstance(v, (dict, list, bool)):
        return ""
    return css.fmt(v)


def _uri(v) -> str:
    """encodeURIComponent, as render.js does it."""
    from urllib.parse import quote

    return quote(_text(v), safe="!~*'()")


def normalize_link(v) -> dict | None:
    """A link value in Breakdance's shape, from either shape (None for
    anything that isn't a link)."""
    if isinstance(v, str):
        return {"type": "url", "url": v} if v else None
    if not isinstance(v, dict):
        return None
    t = v.get("type") or "url"
    n = dict(v, type=t)
    if v.get("new_tab"):
        n["openInNewTab"] = True
    if t in ("page", "post", "entry"):
        n.update(type="url", ref={"kind": t, "id": v.get("id")})
    elif t == "anchor":
        n["type"] = "url"
    elif t == "email":
        n.update(
            type="contact", contact={"type": "email", "email": re.sub(r"^mailto:", "", _text(v.get("url")))}
        )
    elif t == "phone":
        n.update(type="contact", contact={"type": "tel", "phoneNumber": _text(v.get("url"))})
    elif t == "popup":
        n.update(
            type="action",
            action={"type": "popup", "popupOptions": {"popupId": v.get("id"), "popupAction": "open"}},
        )
    elif t == "close_popup":
        n.update(type="action", action={"type": "popup", "popupOptions": {"popupAction": "close"}})
    elif t not in ("url", "lightbox", "contact", "action"):
        return None
    return n


def contact_href(c: dict) -> str:
    """A Contact link's address: mailto, tel, sms or WhatsApp."""
    kind = c.get("type")
    phone = _text(c.get("phoneNumber")).strip()
    if kind == "email":
        email = re.sub(r"^mailto:", "", _text(c.get("email")).strip())
        if not email:
            return ""
        query = [
            f"{k}={_uri(c.get(f))}"
            for k, f in (("subject", "subject"), ("body", "message"))
            if _text(c.get(f))
        ]
        return "mailto:" + email + ("?" + "&".join(query) if query else "")
    if kind in ("tel", "sms"):
        return f"{kind}:" + re.sub(r"[^0-9+]", "", phone) if phone else ""
    if kind == "whatsapp":
        if not phone:
            return ""
        msg = _text(c.get("message"))
        return (
            "https://api.whatsapp.com/send?phone="
            + re.sub(r"[^0-9]", "", phone)
            + ("&text=" + _uri(msg) if msg else "")
        )
    return ""


def link_extra_attrs(v) -> str:
    """What a link adds to its <a> after the href: target, rel, its HTML id,
    what static/site/components/link_actions.js reads, and its own
    attributes."""
    n = normalize_link(v)
    if n is None or isinstance(v, str):
        return ""
    t = n["type"]
    out = ""
    new_tab = bool(n.get("openInNewTab")) and t in ("url", "contact")
    if new_tab:
        out += ' target="_blank"'
    rel = (["noopener"] if new_tab else []) + (["nofollow"] if n.get("nofollow") and t == "url" else [])
    if rel:
        out += f' rel="{" ".join(rel)}"'
    html = _d(n.get("html"))
    if _text(html.get("id")).strip():
        out += f' id="{esc(_text(html["id"]).strip())}"'
    if t == "lightbox":
        lb = _d(n.get("lightbox"))
        out += f' data-type="lightbox" data-lightbox="{"video" if lb.get("type") == "video" else "image"}"'
        if lb.get("disableAutoplay"):
            out += ' data-lightbox-autoplay="false"'
    elif t == "action":
        a = _d(n.get("action"))
        out += ' data-type="action"'
        if a.get("type") == "slider":
            so = _d(a.get("sliderOptions"))
            out += f' data-hw-slider="{esc(_text(so.get("elementId")))}"'
            out += f' data-hw-slider-action="{esc(_text(so.get("actionType")) or "next")}"'
            if _text(so.get("slideIndex")):
                out += f' data-hw-slide="{esc(_text(so.get("slideIndex")))}"'
    attributes = html.get("attributes")
    if isinstance(attributes, list):
        for a in attributes:
            if isinstance(a, dict) and isinstance(a.get("name"), str) and ATTR_RE.match(a["name"]):
                out += f' {a["name"]}="{esc(_text(a.get("value")))}"'
    return out


def icon_svg(v, cls: str = "") -> Markup:
    if not isinstance(v, dict):
        return Markup("")
    klass = ("hw-ico " + cls).strip()
    if v.get("url"):
        return Markup(f'<img class="{esc(klass)}" src="{esc(v["url"])}" alt="">')
    inner = v.get("svg") or ""
    if not inner:
        return Markup("")
    if v.get("kind") == "custom":
        # An uploaded SVG: its own view box, its own fills where it sets them.
        box = str(v.get("viewBox") or "")
        box = box if VIEWBOX_RE.match(box) else "0 0 24 24"
        return Markup(
            f'<svg class="{esc(klass)}" viewBox="{box}" fill="currentColor" aria-hidden="true">{inner}</svg>'
        )
    if v.get("kind") == "fill":
        return Markup(
            f'<svg class="{esc(klass)}" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">'
            f"{inner}</svg>"
        )
    return Markup(
        f'<svg class="{esc(klass)}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{inner}</svg>'
    )


def to_json(v) -> str:
    return json.dumps(v, separators=(",", ":"), ensure_ascii=False)


def merged_props(defn: dict, props: dict) -> dict:
    """Version 1 elements read their defaults under their props; version 2
    elements get theirs once, when added (as in Breakdance), and read their
    props as they are. A design preset the element uses lies under its own
    design (builder/presets.py)."""
    props = presets.apply(defn, props or {})
    if defn.get("v", 1) >= 2:
        return dict(props)
    out = dict(defn.get("defaults") or {})
    out.update(props)
    return out


@cache
def control_types(type_: str) -> dict:
    """Each control's type by path (by key in a version 1 element), a
    repeater's fields at "<path>[].<key>"."""
    defn = registry.get(type_) or {"tabs": {}}
    if not defn.get("tabs"):
        return {}
    out = {}
    for c in registry.controls_of(defn):
        t = "richtext" if c.get("html") else c["type"]
        out[c["path"]] = t
        for f in T.controls(c.get("fields") or []):
            out[f"{c['path']}[].{f['path']}"] = "richtext" if f.get("html") else f["type"]
    return out


def element_class(doc_id, el_id) -> str:
    return f"hw-{doc_id}-{el_id}"


def is_theme(type_) -> bool:
    """An element drawn with TS Pro's own markup and classes, so the site
    theme styles it as it styled the block it was (registry "theme")."""
    return bool((registry.get(type_) or {}).get("theme"))


# The settings of an element the theme styles were inline styles once, which
# outrank any rule of the theme's. Its rules get an ID's weight (a :not() of
# an ID no element has) so they still do.
THEME_ROOT = ":not(#_)"


def css_root(type_, cls: str) -> str:
    return "." + cls + (THEME_ROOT if is_theme(type_) else "")


def _d(v) -> dict:
    return v if isinstance(v, dict) else {}


def _str(v) -> str:
    """A plain value as attribute text ("" for anything else)."""
    if v is None or isinstance(v, (dict, list, bool)):
        return ""
    return css.fmt(v)


def attrs_for(type_: str, el_id: str, doc_id, p: dict, builder: bool):
    """The root's attributes: classes, id, the shared Settings tab's
    animations and interactions, and custom attributes. static/site/hw.js
    reads the data-hw-* ones."""
    settings = _d(p.get("settings"))
    adv = _d(settings.get("advanced"))
    anims = _d(settings.get("animations"))

    def attrs(extra: str = "") -> Markup:
        if is_theme(type_):
            # Drawn as TS Pro's block was: none of the runtime's classes (its
            # resets and its styles for the element), only the element's own.
            classes = [element_class(doc_id, el_id)]
        else:
            classes = ["hw-" + type_.replace("_", "-"), element_class(doc_id, el_id)]
        if not type_.startswith("ts_") and not is_theme(type_):
            # The site runtime's resets apply under this class only (hw.css).
            classes.insert(0, "hw-el")
        classes += [c for c in str(extra or "").split() if c]
        user = adv.get("classes")
        if isinstance(user, list):
            classes += [c for c in user if isinstance(c, str) and CLASS_RE.match(c)]
        parts = [f'class="{esc(" ".join(classes))}"']
        html_id = adv.get("id")
        if isinstance(html_id, str) and html_id.strip():
            parts.append(f'id="{esc(html_id.strip())}"')
        if builder:
            parts.append(f'data-hw-id="{esc(el_id)}"')
        entrance = _d(anims.get("entrance_animation"))
        kind = _str(entrance.get("animation_type"))
        if kind:
            parts.append(f'data-hw-anim="{esc(kind)}"')
            advanced = _d(entrance.get("advanced"))
            for attr, v in (
                ("duration", entrance.get("duration")),
                ("delay", entrance.get("delay")),
                ("distance", advanced.get("distance")),
                ("offset", advanced.get("offset")),
                ("ease", advanced.get("ease")),
                ("disable", advanced.get("disable_at")),
            ):
                if _str(v):
                    parts.append(f'data-hw-anim-{attr}="{esc(_str(v))}"')
            if advanced.get("once"):
                parts.append('data-hw-anim-once=""')
        scroll = _d(anims.get("scrolling_animation"))
        if scroll.get("enabled"):
            parts.append(f'data-hw-scroll="{esc(to_json(scroll))}"')
        sticky = _d(anims.get("sticky"))
        if _str(sticky.get("position")) and (
            sticky.get("relative_to") in ("viewport", "custom") or sticky.get("position") == "center"
        ):
            parts.append(f'data-hw-sticky="{esc(to_json(sticky))}"')
        ix = _d(settings.get("interactions")).get("interactions")
        if isinstance(ix, list) and len(ix):
            parts.append(f'data-hw-ix="{esc(to_json(ix))}"')
        extra_attrs = adv.get("attributes")
        if isinstance(extra_attrs, list):
            for a in extra_attrs:
                if isinstance(a, dict) and isinstance(a.get("name"), str) and ATTR_RE.match(a["name"]):
                    parts.append(f'{a["name"]}="{esc(_str(a.get("value")))}"')
        return Markup(" ".join(parts))

    return attrs


def _helpers(ctx: RenderContext) -> dict:
    def link(v):
        return ctx.links.href(v)

    def link_attrs(v) -> Markup:
        href = ctx.links.href(v)
        if not href:
            return Markup("")
        return Markup(f' href="{esc(href)}"' + link_extra_attrs(v))

    def img(v):
        if isinstance(v, dict):
            return v.get("url") or ""
        return v or ""

    def alt(v):
        return (v.get("alt") or "") if isinstance(v, dict) else ""

    def rich(v):
        if isinstance(v, (dict, list)) or not v:
            return Markup("")
        return Markup(RICH_CLEAN(v)) if RICH_CLEAN else Markup(v)

    def nl2br(v):
        return Markup(esc(v or "").replace("\n", "<br>"))

    return {
        "link": link,
        "link_attrs": link_attrs,
        "icon": icon_svg,
        "img": img,
        "alt": alt,
        "rich": rich,
        "nl2br": nl2br,
        "json": to_json,
    }


def render_children(node: dict, doc_id, ctx: RenderContext) -> tuple[Markup, list[dict]]:
    items = []
    for child in node.get("children") or []:
        html = render_element(child, doc_id, ctx)
        if html is None:
            continue
        defn = registry.get(child.get("type")) or {}
        items.append(
            {"id": child.get("id"), "type": child.get("type"), "p": _resolved(defn, child, ctx), "html": html}
        )
    return Markup("".join(str(i["html"]) for i in items)), items


def _resolved(defn: dict, node: dict, ctx: RenderContext) -> dict:
    if str(node.get("type") or "").startswith("ts_"):
        # TS Pro's blocks read their own data (ts_render) and hold no
        # dynamic values; only their Settings tab is read from here.
        return node.get("props") or {}
    p = merged_props(defn, node.get("props") or {})
    types = control_types(node.get("type"))
    if defn.get("v", 1) >= 2:
        return dynamic.resolve_tree(p, types, ctx.dyn)
    out = dynamic.resolve_props({k: v for k, v in p.items() if k != "settings"}, types, ctx.dyn)
    if "settings" in p:
        out["settings"] = dynamic.resolve_tree(p["settings"], types, ctx.dyn, "settings")
    return out


def _tabs(p: dict) -> dict:
    """The names a version 2 template reads its props by."""
    return {
        "content": p.get("content") or {},
        "design": p.get("design") or {},
        "settings": p.get("settings") or {},
    }


def render_element(node: dict, doc_id, ctx: RenderContext) -> Markup | None:
    type_ = node.get("type")
    site = merged.block_type_of(type_, node.get("props"))
    if site:
        # div, basic_list... in their Site style are drawn as the TS Pro
        # block they hold, by its own element (app/builder/merged.py).
        type_ = "ts_" + site
        node = {**node, "type": type_, "props": merged.to_ts_props(node.get("props"))}
    defn = registry.get(type_)
    if defn is None and str(type_ or "").startswith("ts_") and getattr(ctx, "ts", None) is not None:
        # A TS Pro block of a type this version doesn't know: drawn as the
        # page's macros draw any block, which is how it always rendered.
        from .ts_render import render_node

        return render_node(node, {}, doc_id, ctx)
    if defn is None:
        return Markup(f"<!-- unknown element: {esc(type_)} -->") if ctx.builder else Markup("")
    raw_props = node.get("props") or {}
    if not ctx.builder and not conditions.check(
        T.get_path(raw_props, "settings.conditions.conditions"), ctx.dyn
    ):
        return None
    if not ctx.builder and T.get_path(raw_props, "settings.advanced.draft"):
        return None
    if ctx.depth > MAX_DEPTH:
        return Markup("")
    ctx.depth += 1
    try:
        ctx.uses.add(type_)
        p = _resolved(defn, node, ctx)
        el_id = node.get("id") or "x"
        cls = element_class(doc_id, el_id)
        special = SPECIAL.get(type_) or registry.renderer(type_)
        if special:
            return special(node, p, doc_id, ctx)
        children, items = render_children(node, doc_id, ctx) if defn.get("container") else (Markup(""), [])
        html = _env.get_template(f"{type_}.html").render(
            p=p,
            el={"id": el_id, "type": type_, "cls": cls},
            children=children,
            items=items,
            ctx=template_ctx(ctx, doc_id, el_id),
            attrs=attrs_for(type_, el_id, doc_id, p, ctx.builder),
            **_tabs(p),
            **_helpers(ctx),
        )
        style(type_, p, cls, ctx)
        return Markup(html.strip())
    finally:
        ctx.depth -= 1


def template_ctx(ctx: RenderContext, doc_id, el_id) -> dict:
    """What a template reads about where it is drawn: in the builder's
    canvas or not, on a page or in a popup (``surface``), and a heading's
    anchor for the wiki sidebar."""
    return {
        "builder": ctx.builder,
        "doc": doc_id,
        "surface": getattr(ctx, "surface", "page"),
        "anchor": (getattr(ctx, "anchors", None) or {}).get(el_id, ""),
    }


def style(type_: str, p: dict, cls: str, ctx: RenderContext) -> None:
    """Compile an element's CSS once per page, however often it repeats (a
    global block used twice, a loop's items)."""
    if cls in ctx.styled:
        return
    ctx.styled.add(cls)
    css.element_css(type_, p, css_root(type_, cls), ctx.sheet, ctx.builder)
    if not is_theme(type_):
        # The theme's elements name the site's own fonts, never one to fetch.
        collect_fonts(p, ctx.fonts)


def collect_fonts(p, into: set, depth: int = 0) -> None:
    """Every font family a props tree names (typography values hold
    "family")."""
    if depth > 12:
        return
    if isinstance(p, dict):
        fam = p.get("family")
        if isinstance(fam, str) and fam:
            into.add(fam)
        for v in p.values():
            if isinstance(v, (dict, list)):
                collect_fonts(v, into, depth + 1)
    elif isinstance(p, list):
        for v in p:
            if isinstance(v, (dict, list)):
                collect_fonts(v, into, depth + 1)


def render_tree(tree: dict, doc_id, ctx: RenderContext) -> Markup:
    children, _ = render_children(tree, doc_id, ctx)
    return children


def render_html(tree: dict, doc_id, ctx: RenderContext) -> tuple[str, str]:
    html = render_tree(tree, doc_id, ctx)
    return str(html), ctx.sheet.text()


SPECIAL: dict = {}

# The host's cleaner for rich text (TS Pro's allowlist, ts_render.register),
# or None to print it as it is.
RICH_CLEAN = None


def template_env() -> Environment:
    return _env


def render_template_for(type_: str, node: dict, p: dict, doc_id, ctx: RenderContext, **extra) -> Markup:
    """Render an element's own template with extra names, for elements the
    server renders itself (registry RENDER): the usual names plus extra.
    Compiles the element's CSS too."""
    el_id = node.get("id") or "x"
    cls = element_class(doc_id, el_id)
    html = _env.get_template(f"{type_}.html").render(
        p=p,
        el={"id": el_id, "type": type_, "cls": cls},
        children=Markup(""),
        items=[],
        ctx=template_ctx(ctx, doc_id, el_id),
        attrs=attrs_for(type_, el_id, doc_id, p, ctx.builder),
        **_tabs(p),
        **_helpers(ctx),
        **extra,
    )
    style(type_, p, cls, ctx)
    return Markup(html.strip())
