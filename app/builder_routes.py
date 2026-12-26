# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page builder: its screen, the canvas it edits in, and what it asks
the server for while editing.

The builder (static/builder/js/, from Hyprweb) is a Vue app that opens
full screen over a page's or popup's edit screen, in a frame of its own
(templates/builder/builder.html). It edits the content as a tree of
elements (app/builder/legacy.py) and hands it to the edit screen's form,
which saves it with the page's other settings, as drafts and revisions
always have been (static/builder/js/host.js). The canvas is the public
page itself with the content left for the builder to draw.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    jsonify,
    make_response,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from flask_login import current_user
from markupsafe import Markup

from . import builder as page_builder
from . import page_look
from .builder import conditions, presets, registry, styles, ts_render
from .builder import legacy as L
from .builder import render as R
from .builder.breakpoints import BREAKPOINTS
from .imgcache import IMAGE_EXTENSIONS
from .marathons import parts as marathon_parts
from .models import MediaItem, Page, Popup, db

bp = Blueprint("builder", __name__, url_prefix="/tspro/frontend/builder")

LIBRARY_DIR = Path(__file__).parent / "builder" / "library"
KINDS = {"page": Page, "popup": Popup}
# The site's header and footer (app/builder/site_convert.py): one each, kept
# on SiteSetting, edited from the Header and Footer screens (id 0).
SITE_PARTS = {"header": "Site header", "footer": "Site footer"}
# A menu item's mega menu (app/builder/megamenu.py), edited from the Header
# screen; its id is the menu item's.
MEGAMENU = "megamenu"


def popup_hidden() -> list[str]:
    """TS Pro blocks the popup editor never offered (routes/popups.py,
    _POPUP_ALLOWED_BLOCK_TYPES): left out of the Add panel there."""
    from .builder.merged import MERGED
    from .builder.ts_schema import TYPES
    from .routes import _POPUP_ALLOWED_BLOCK_TYPES

    keep = set(_POPUP_ALLOWED_BLOCK_TYPES) | {"section", "cell"}
    # Lottie animations play only on pages (frontend/page.html's player),
    # and the elements holding a block popups never had (FAQ) stay out too.
    held = [el for bt, el in MERGED.items() if bt not in keep]
    return ["ts_" + t for t in TYPES if t not in keep] + ["lottie"] + held


# Hyprweb's Menu Builder, for the site header and footer only.
MENU_TYPES = ("menu", "menu_link", "menu_dropdown", "menu_custom_dropdown", "menu_custom_area", "menu_button")


def _other_site_types() -> list[str]:
    """The elements that show the other website's content."""
    from .builder.elements import marathon_parts as mx_elements
    from .builder.elements import marathon_site
    from .models import SiteSetting

    site = SiteSetting.query.first()
    if site is not None and site.is_marathon:
        return [*mx_elements.FELLOWSHIP_BLOCKS, "site_footer_meeting_locations"]
    return [*mx_elements.TYPES, *marathon_site.TYPES]


def hidden_types(kind: str) -> list[str]:
    """Elements the Add panel leaves out for a kind of document: the site
    header's parts (and the Header Builder) outside the header, the
    footer's outside the footer, the Menu Builder outside both, a mega
    menu's columns and blocks outside its builder, and in those three the
    page's own blocks (the wiki sidebar reads a page's
    headings; Lottie plays through the page's player)."""
    from .builder.elements import marathon_site
    from .builder.elements.megamenu_parts import TYPES as MEGAMENU_TYPES
    from .builder.elements.site_parts import FOOTER_TYPES, HEADER_TYPES

    out = popup_hidden() if kind == "popup" else []
    out += _other_site_types()
    if kind != "header":
        out += [*HEADER_TYPES, *marathon_site.HEADER_TYPES, "header_builder"]
    if kind != "footer":
        out += [*FOOTER_TYPES, *marathon_site.FOOTER_TYPES]
    if kind not in SITE_PARTS:
        out += list(MENU_TYPES)
    if kind != MEGAMENU:
        out += list(MEGAMENU_TYPES)
    if kind in SITE_PARTS or kind == MEGAMENU:
        out += ["ts_toc_sidebar", "lottie"]
    return out


@bp.before_request
def _admins_only():
    # The page and popup edit screens are for admins (routes/pages.py, routes/popups.py).
    if not current_user.is_authenticated or not current_user.is_admin():
        abort(403)


def _part_site():
    """The settings the header and footer of the website that is on are kept
    in."""
    from .frontend import _site

    return marathon_parts.of(_site()) or abort(404)


def _doc(kind: str, doc_id: int):
    if kind in SITE_PARTS:
        return _part_site()
    if kind == MEGAMENU:
        return db.session.get(marathon_parts.nav_model(_part_site()), doc_id) or abort(404)
    model = KINDS.get(kind) or abort(404)
    return db.session.get(model, doc_id) or abort(404)


def doc_key(kind: str, obj) -> str | int:
    """The document part of each element's class (hw-<doc>-<id>): the
    page's id, or "pop" and the popup's, as the public pages use, or the
    header's or footer's (site_convert.DOC_IDS)."""
    if kind in SITE_PARTS:
        from .builder.site_convert import DOC_IDS

        return DOC_IDS[kind]
    if kind == MEGAMENU:
        from .builder.megamenu import doc_key as mm_key

        return mm_key(obj.id)
    return obj.id if kind == "page" else f"pop{obj.id}"


def site_part_tree(kind: str, site) -> dict:
    """What the header's or footer's builder starts from: the one made in
    it before, or the theme's header (the chosen footer layout) converted."""
    from .builder import site_convert
    from .builder.elements.site_parts import site_vars

    raw = getattr(site, f"frontend_{kind}_tree_json", None)
    if raw:
        tree = L.load(raw)
        if tree.get("children"):
            return tree
    return site_convert.convert(kind, site_vars())


def _script_json(value) -> Markup:
    return Markup(json.dumps(value, separators=(",", ":")).replace("</", "<\\/"))


def _content(kind: str, obj) -> str:
    """What the edit screen starts from: a published page's pending draft
    when it has one."""
    if kind == "page":
        return page_look.draft_view(obj).blocks_json or "[]"
    return obj.blocks_json or "[]"


# ———— Lists the controls choose from ————


def _marathon_programs() -> list[dict]:
    from .marathons.queries import programs

    rows = [
        {"id": str(p.id), "name": f"{p.code}: {p.name}" if p.name != p.code else p.code} for p in programs()
    ]
    return [{"id": "", "name": "Every fellowship"}] + rows


def _pick_lists() -> dict:
    g = current_app.jinja_env.globals
    from .design import DESIGN_FIELDS

    fonts = [{"id": g["font_stack"](f["key"]), "name": f["name"]} for f in g["frontend_fonts"]()]
    officers = [
        {"id": o.id, "name": " · ".join(x for x in (o.role, o.name) if x)} for o in g["intergroup_officers"]()
    ]
    libraries = []
    for lib in g["all_libraries"]():
        libraries.append(
            {
                "id": lib.id,
                "name": lib.name,
                "items": [
                    {
                        "id": it.id,
                        "title": it.title or "",
                        "kind": "file" if it.stored_filename else "link" if it.url else "text",
                    }
                    for it in lib.items.all()
                ],
            }
        )
    cats = [{"id": c.id, "name": c.name} for c in g["all_blog_categories"]()]
    tags = [{"id": t.id, "name": t.name} for t in g["all_blog_tags"]()]
    from .design import resolve_design
    from .models import SiteSetting

    # Each design color with its current value, for the swatches.
    design = resolve_design(SiteSetting.query.first())
    tokens = [
        {
            "id": "token:" + f["key"],
            "name": f["label"],
            "group": f.get("group", ""),
            "value": design.get(f["key"]) if isinstance(design.get(f["key"]), str) else "",
        }
        for f in DESIGN_FIELDS
        if f.get("kind") == "color"
    ]
    # The forms a link can open as a popup (a mega menu's links and buttons).
    from .forms_registry import all_forms

    forms = [{"id": f["key"], "name": f["name"]} for f in all_forms() if f.get("has_modal")]
    return {
        "fonts": fonts,
        "officers": officers,
        "libraries": libraries,
        "forms": forms,
        "marathon_programs": _marathon_programs(),
        "blog_categories": [{"id": 0, "name": "Any category"}] + cats,
        "blog_tags": [{"id": 0, "name": "Any tag"}] + tags,
        "color_tokens": tokens,
    }


def _megamenus() -> list[dict]:
    """The menu items with a mega menu, each with its builder's addresses,
    for the header's Site menu (controls-tspro.js TsMegamenusInput)."""
    out = []
    for ni in marathon_parts.nav_model(_part_site()).in_order():
        if not ni.has_megamenu:
            continue
        out.append(
            {
                "id": ni.id,
                "label": ni.label or " ".join(x for x in (ni.line1, ni.line2) if x) or "Untitled",
                "builder": url_for("builder.builder", kind=MEGAMENU, doc_id=ni.id),
                "save": url_for("builder.save_megamenu", doc_id=ni.id),
                "preview": url_for("frontend.index", __mm=ni.id),
            }
        )
    return out


def _pages() -> list[dict]:
    from .builder.host import page_url
    from .models import SiteSetting

    pages = Page.for_site(SiteSetting.query.first()).order_by(Page.title)
    return [{"id": p.id, "title": p.title, "url": page_url(p.id)} for p in pages]


def _popups() -> list[dict]:
    return [{"id": p.id, "title": p.title, "name": p.name} for p in Popup.query.order_by(Popup.title)]


# ———— The builder ————


KIND_LABELS = {
    "page": ("Page", "Pages"),
    "popup": ("Popup", "Popups"),
    "header": ("Header", "Headers"),
    "footer": ("Footer", "Footers"),
    MEGAMENU: ("Mega menu", "Mega menus"),
}


def _tree_and_title(kind: str, obj) -> tuple[dict, str]:
    if kind == MEGAMENU:
        from .builder.megamenu import tree_for

        name = obj.label or " ".join(x for x in (obj.line1, obj.line2) if x) or "Untitled"
        return tree_for(obj), f"Mega menu: {name}"
    if kind in SITE_PARTS:
        return site_part_tree(kind, obj), SITE_PARTS[kind]
    return L.load(_content(kind, obj)), obj.title


def _page_look(kind: str, obj) -> dict | None:
    """What the Page settings panel edits (app/page_look.py), as the edit
    screen's form holds it, and what it needs to show it. Pages only."""
    if kind != "page":
        return None
    from .design import resolve_design
    from .frontend import _site
    from .widths import site_container_max

    page = page_look.draft_view(obj)
    return {
        "values": page_look.form_values(page),
        "ranges": page_look.RANGES,
        "image": page_look.bg_image_url(page) if page.bg_image_filename else "",
        "sitePx": site_container_max(_site()),
        "effects": page_look.PARTICLE_EFFECTS,
        "textColor": resolve_design(_site()).get("color_text", ""),
    }


def _updated_at(kind: str, obj) -> str:
    """When a page or popup was last saved, "" for the header, the footer
    and a mega menu, which don't record it."""
    return obj.updated_at.isoformat() if kind in KINDS and obj.updated_at else ""


def _document(kind: str, obj, tree: dict, title: str) -> dict:
    part = kind in SITE_PARTS or kind == MEGAMENU
    return {
        "id": doc_key(kind, obj),
        "db_id": 0 if part else obj.id,
        "kind": kind,
        "title": title,
        "tree": tree,
        "settings": {},
        "look": _page_look(kind, obj),
        "updated_at": _updated_at(kind, obj),
        "url": "/" if part else ("/" + obj.slug) if kind == "page" else "",
    }


def _builder_urls(kind: str, doc_id: int) -> dict:
    return {
        "elements": url_for("builder.elements_json"),
        "canvas": url_for("builder.canvas", kind=kind, doc_id=doc_id),
        "ssr": url_for("builder.ssr", kind=kind, doc_id=doc_id),
        "media": url_for("builder.media"),
        "look": url_for("builder.page_look_preview", doc_id=doc_id),
        "saved": url_for("builder.saved_at", kind=kind, doc_id=doc_id),
        "presets": url_for("builder.save_presets"),
        "styles": url_for("builder.styles_preview"),
        "library": url_for("builder.library_item", item_id="ITEM").replace("ITEM", ""),
        "customIcons": url_for("main.frontend_custom_icons_list"),
        "icons": url_for("static", filename="vendor/lucide/icons.json"),
        "static": url_for("static", filename=""),
    }


# What Hyprweb's builder has and TS Pro doesn't: there, and empty.
_UNUSED = {
    "blocks": [],
    "headers": [],
    "footers": [],
    "dynamic": [],
    "previews": {"posts": [], "entries": []},
    "locations": [],
    "templateTypes": [],
    "collections": [],
    "tags": [],
    "authors": [],
}


def _boot(kind: str, doc_id: int, document: dict) -> dict:
    """What the builder starts with, in the page as JSON."""
    return {
        **_UNUSED,
        "document": document,
        "breakpoints": BREAKPOINTS,
        "styles": styles.get(),
        "styleDefaults": styles.DEFAULTS,
        "styleControls": styles.controls(),
        "classControls": styles.class_controls(),
        "presets": presets.get(),
        "pages": _pages(),
        "popups": _popups(),
        "conditionTypes": conditions.catalog(kind),
        "kinds": {k: one for k, (one, _many) in KIND_LABELS.items()},
        "kindPlurals": {k: many for k, (_one, many) in KIND_LABELS.items()},
        "site": {"name": "", "url": request.host_url.rstrip("/"), "blog": "", "homepage_id": None},
        "user": {
            "name": getattr(current_user, "display_name", "") or current_user.username,
            "admin": True,
            "theme": "system",
        },
        "library": library_index(),
        "tspro": {
            "title": page_builder.TITLE,
            "about": render_template("_builder_alpha.html"),
            "urls": _builder_urls(kind, doc_id),
            "flavor": kind,
            "hiddenTypes": hidden_types(kind),
            "megamenus": _megamenus() if kind == "header" else [],
            **_pick_lists(),
        },
    }


# The admin's policy, plus 'unsafe-eval': Vue compiles the builder's
# templates in the browser, and Nunjucks the elements' (there is no build
# step). This screen is for admins only.
_BUILDER_CSP = (
    "default-src 'self'; img-src 'self' data: blob: https:; media-src 'self' blob:; "
    "font-src 'self' https://fonts.gstatic.com data:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "script-src 'self' 'unsafe-inline' 'unsafe-eval'; worker-src 'none'; frame-src 'self'; connect-src 'self'; "
    "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'self'"
)


@bp.route("/<kind>/<int:doc_id>/saved")
def saved_at(kind, doc_id):
    """When the document was last saved. The builder asks after each save,
    which the edit screen's form makes: the unsaved work it keeps in the
    browser (recovery.js) is only offered back on the save it started from."""
    return jsonify(updated_at=_updated_at(kind, _doc(kind, doc_id)))


@bp.route("/<kind>/<int:doc_id>")
def builder(kind, doc_id):
    obj = _doc(kind, doc_id)
    tree, title = _tree_and_title(kind, obj)
    boot = _boot(kind, doc_id, _document(kind, obj, tree, title))
    resp = make_response(
        render_template("builder/builder.html", boot=_script_json(boot), title=title, kind=kind)
    )
    resp.headers["Content-Security-Policy"] = _BUILDER_CSP
    return resp


JS_DIR = Path(__file__).parent / "static" / "builder" / "js"


@bp.route("/js/<build>/<path:name>")
def js_module(build, name):
    """The builder's modules under the build's id, so each release's are a
    new address (their imports are relative, so they follow)."""
    if not name.endswith(".js"):
        abort(404)
    return send_from_directory(JS_DIR, name, mimetype="text/javascript")


@lru_cache(maxsize=1)
def _elements_payload() -> tuple[bytes, bytes]:
    body = json.dumps(registry.as_json(), separators=(",", ":")).encode()
    import gzip

    return body, gzip.compress(body, 6)


@bp.route("/elements.json")
def elements_json():
    """Every element's definition and templates (about 10 MB of JSON, much
    of it the Settings tab each element repeats; it packs to a tenth)."""
    from flask import Response

    body, packed = _elements_payload()
    if "gzip" in (request.headers.get("Accept-Encoding") or ""):
        resp = Response(packed, mimetype="application/json")
        resp.headers["Content-Encoding"] = "gzip"
    else:
        resp = Response(body, mimetype="application/json")
    resp.headers["Vary"] = "Accept-Encoding"
    return resp


# ———— The canvas ————


def _canvas_vars(kind: str) -> dict:
    return {
        "builder_canvas": True,
        "builder_kind": kind,
        "builder_global_css": Markup(styles.css(styles.get()).replace("</", "<\\/")),
        "builder_runtime_css": url_for("builder.runtime", ext="css", v=runtime_version()),
        "builder_runtime_js": url_for("builder.runtime", ext="js", v=runtime_version()),
        "builder_canvas_css": url_for("static", filename="builder/canvas.css"),
        "builder_canvas_ts_css": url_for("static", filename="builder/canvas-tspro.css"),
    }


def _page_canvas(page, common: dict, ctx: dict) -> str:
    return render_template(
        "frontend/page.html",
        page=page,
        sections=[],
        page_view=L.View(L.load("[]")),
        toc_items=[],
        has_lottie=True,
        pp_meetings_groups_by_id={},
        pp_events_list_by_id={},
        preview_mode=False,
        **common,
        **ctx,
    )


@bp.route("/<kind>/<int:doc_id>/canvas")
def canvas(kind, doc_id):
    """The public page (or a neutral page with the popup open) with an
    empty place for the content, which the builder draws into."""
    from .frontend import _frontend_context, _site

    obj = _doc(kind, doc_id)
    ctx = _frontend_context(_site())
    common = _canvas_vars(kind)
    if kind == "popup":
        ctx["popups"] = [obj]
        return render_template(
            "frontend/popup_preview.html", popup=obj, popup_force_open=obj.name, **common, **ctx
        )
    if kind in SITE_PARTS:
        return render_template("builder/site_part_canvas.html", **common, **ctx)
    if kind == MEGAMENU:
        # The site's page with this item's mega menu held open, its panel
        # left for the builder to draw into (megamenus/*.html, mm_canvas).
        return render_template("builder/site_part_canvas.html", builder_doc_id=obj.id, **common, **ctx)
    return _page_canvas(page_look.draft_view(obj), common, ctx)


@bp.route("/page/<int:doc_id>/look", methods=["POST"])
def page_look_preview(doc_id):
    """The canvas page under look settings that aren't saved yet:
    {"look": {field: value}} -> {"html"}. The builder takes the page's own
    element from it (static/builder/js/page-settings.js)."""
    from .frontend import _frontend_context, _site

    data = request.get_json(silent=True) or {}
    fields = data.get("look") if isinstance(data.get("look"), dict) else {}
    page = page_look.unsaved_view(_doc("page", doc_id), {k: str(v) for k, v in fields.items()})
    return jsonify(html=_page_canvas(page, _canvas_vars("page"), _frontend_context(_site())))


@bp.route("/page/<int:doc_id>/bg/<stored>")
def page_bg(doc_id, stored):
    """A page's background image as the builder and the previews show it:
    its own, its draft's, or one just chosen from the Media library."""
    page = _doc("page", doc_id)
    own = {page.bg_image_filename, page_look.draft_values(page).get("bg_image_filename")}
    if stored not in own and not (
        Path(stored).suffix.lower() in IMAGE_EXTENSIONS
        and MediaItem.query.filter_by(stored_filename=stored).first()
    ):
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], stored)


@bp.route("/<kind>/<int:doc_id>/ssr", methods=["POST"])
def ssr(kind, doc_id):
    """Render TS Pro elements for the canvas, in the context of the whole
    content (the wiki sidebar's headings, the meetings and events data):
    {"tree": {...}, "ids": [...]} -> {"items": {id: {"html", "css"}}}."""
    obj = _doc(kind, doc_id)
    data = request.get_json(silent=True) or {}
    tree = L.load(data.get("tree") or "[]") if isinstance(data.get("tree"), (dict, list)) else L.load("[]")
    ids = [str(i) for i in data.get("ids") or []][:500]
    key = doc_key(kind, obj)
    if kind in SITE_PARTS:
        return jsonify(items=_render_site_part(kind, tree, ids, key))
    if kind == MEGAMENU:
        return jsonify(items=_render_megamenu(obj.id, tree, ids, key))
    html = _render_for_canvas(kind, obj, tree, ids, key)
    return jsonify(items=html)


def _render_ids(tree, ids, key, make_ctx) -> dict:
    """Elements for the canvas, each with a marker in its children's
    places, as the canvas puts them in itself."""
    out = {}
    for nid in ids:
        node = R.find(tree, nid)
        if node is None:
            continue
        ctx = make_ctx()
        html = R.render_element(node, key, ctx)
        out[nid] = {
            "html": "" if html is None else str(html),
            "css": ctx.sheet.text(),
            "fonts": sorted(ctx.fonts),
        }
    return out


def _render_site_part(kind, tree, ids, key) -> dict:
    from .builder import site_convert
    from .builder.elements.site_parts import site_vars

    vars_ = site_vars()
    return _render_ids(
        tree, ids, key, lambda: site_convert.context(kind, tree, vars_, builder=True, keep_markers=True)
    )


def _render_megamenu(nav_item_id, tree, ids, key) -> dict:
    from .builder import megamenu
    from .builder.elements.site_parts import site_vars

    vars_ = site_vars()
    return _render_ids(
        tree, ids, key, lambda: megamenu.context(nav_item_id, tree, vars_, builder=True, keep_markers=True)
    )


@bp.route("/megamenu/<int:doc_id>/save", methods=["POST"])
def save_megamenu(doc_id):
    """A mega menu's builder saves here: the tree, which the public site
    draws from then on (the item's columns are kept for Start over)."""
    obj = _doc(MEGAMENU, doc_id)
    data = request.get_json(silent=True) or {}
    tree = data.get("tree")
    if not isinstance(tree, dict) or tree.get("type") != "root":
        return jsonify(error="No content."), 400
    obj.megamenu_tree_json = json.dumps(R.clean_tree(tree), separators=(",", ":"))
    db.session.commit()
    return jsonify(ok=True)


@bp.route("/megamenu/<int:doc_id>/reset", methods=["POST"])
def reset_megamenu(doc_id):
    """Delete what the builder made of a mega menu: the public site shows
    the columns it had before, and the builder starts from them again."""
    obj = _doc(MEGAMENU, doc_id)
    obj.megamenu_tree_json = None
    db.session.commit()
    flash(f"Started over: the mega menu made in the {page_builder.NAME} is deleted.", "success")
    return redirect(url_for("main.frontend_header", item=obj.id) + "#menu")


@bp.route("/<kind>/save", methods=["POST"])
def save_site_part(kind):
    """The header's or footer's builder saves here: the tree, and the site
    switched to it."""
    if kind not in SITE_PARTS:
        abort(404)
    site = _part_site()
    data = request.get_json(silent=True) or {}
    tree = data.get("tree")
    if not isinstance(tree, dict) or tree.get("type") != "root":
        return jsonify(error="No content."), 400
    tree = R.clean_tree(tree)
    setattr(site, f"frontend_{kind}_tree_json", json.dumps(tree, separators=(",", ":")))
    setattr(site, f"frontend_{kind}_builder", True)
    db.session.commit()
    return jsonify(ok=True)


def _site_part_screen(kind: str):
    return redirect(url_for("main.frontend_header" if kind == "header" else "main.frontend_footer"))


@bp.route("/<kind>/use", methods=["POST"])
def use_site_part(kind):
    """Switch the public site between the builder's header or footer and
    the theme's (the chosen layout's). The builder's is kept either way."""
    if kind not in SITE_PARTS:
        abort(404)
    site = _part_site()
    on = request.form.get("on") == "1"
    if on and not getattr(site, f"frontend_{kind}_tree_json", None):
        on = False
    setattr(site, f"frontend_{kind}_builder", on)
    db.session.commit()
    flash(
        f"The public site shows the {kind} made in the {page_builder.NAME}."
        if on
        else f"The public site shows the {'theme' if kind == 'header' else 'layout'}'s {kind}.",
        "success",
    )
    return _site_part_screen(kind)


@bp.route("/<kind>/reset", methods=["POST"])
def reset_site_part(kind):
    """Delete the builder's header or footer: the public site shows the
    theme's (the chosen layout's), and the builder starts from it again."""
    if kind not in SITE_PARTS:
        abort(404)
    site = _part_site()
    setattr(site, f"frontend_{kind}_tree_json", None)
    setattr(site, f"frontend_{kind}_builder", False)
    db.session.commit()
    flash(f"Started over: the {kind} made in the {page_builder.NAME} is deleted.", "success")
    return _site_part_screen(kind)


def _render_for_canvas(kind, obj, tree, ids, key) -> dict:
    from .blocks import filtered_events, filtered_meetings
    from .frontend import _collect_page_headings, _site

    view = L.View(tree)
    toc_items = _collect_page_headings(view.sections) if kind == "page" else []
    site = _site()
    meetings, events = {}, {}
    for nid, b in view.blocks.items():
        bid = b.get("id")
        if not bid:
            continue
        if b.get("type") == "meetings":
            meetings[bid] = filtered_meetings(b.get("data") or {})
        elif b.get("type") == "events":
            events[bid] = filtered_events(b.get("data") or {}, site=site)
    out = {}
    if kind == "popup":
        macros = ts_render.popup_macros()
    else:
        template_vars = {
            "preview_mode": False,
            "toc_items": toc_items,
            "page": obj,
            "pp_meetings_groups_by_id": meetings,
            "pp_events_list_by_id": events,
        }
        macros = ts_render.page_macros(template_vars)
    for nid in ids:
        node = R.find(tree, nid)
        if node is None:
            continue
        ctx = ts_render._context(
            view, macros, "popup" if kind == "popup" else "page", key, builder=True, keep_markers=True
        )
        html = R.render_element(node, key, ctx)
        out[nid] = {
            "html": "" if html is None else str(html),
            "css": ctx.sheet.text(),
            "fonts": sorted(ctx.fonts),
        }
    return out


# ———— The site runtime (Hyprweb's elements' scripts and base styles) ————

SITE_DIR = Path(__file__).parent / "static" / "site"


def _runtime_files(ext: str) -> list:
    return [SITE_DIR / f"hw.{ext}"] + sorted((SITE_DIR / "components").glob(f"*.{ext}"))


def runtime_version() -> str:
    stamps = [int(f.stat().st_mtime) for ext in ("js", "css") for f in _runtime_files(ext)]
    return f"{max(stamps)}-{len(stamps)}" if stamps else "0"


runtime_bp = Blueprint("builder_runtime", __name__)


@runtime_bp.route("/_builder/runtime.<ext>")
def runtime(ext):
    """hw.js or hw.css and every element's component file, as one download,
    for pages that hold the builder's own elements."""
    from flask import Response

    if ext not in ("js", "css"):
        abort(404)
    body = "\n".join(f.read_text() for f in _runtime_files(ext))
    resp = Response(body, mimetype="text/javascript" if ext == "js" else "text/css")
    resp.headers["Cache-Control"] = (
        "public, max-age=31536000, immutable" if request.args.get("v") else "no-cache"
    )
    return resp


bp.add_url_rule("/runtime.<ext>", "runtime", runtime)


# ———— Global styles, presets ————


@bp.route("/styles.css", methods=["POST"])
def styles_preview():
    data = request.get_json(silent=True) or {}
    merged = styles.resolve(data.get("styles") or {})
    return jsonify(css=styles.css(merged), fonts_url="")


@bp.route("/presets", methods=["PUT"])
def save_presets():
    data = request.get_json(silent=True) or {}
    try:
        return jsonify(presets=presets.save(data.get("presets")))
    except ValueError as e:
        return jsonify(error=str(e)), 400


# ———— Media ————

_KIND_EXTS = {
    "image": (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".avif", ".bmp"),
    "video": (".mp4", ".webm", ".mov", ".ogg", ".m4v"),
    "json": (".json",),
}


def _media(m: MediaItem) -> dict:
    name = m.original_filename or ""
    ext = Path(name).suffix.lower()
    kind = next((k for k, exts in _KIND_EXTS.items() if ext in exts), "file")
    return {
        "id": m.id,
        "url": url_for("public.public_file", filename=name),
        "alt": "",
        "kind": kind,
        "original_name": name,
        "width": None,
        "height": None,
    }


@bp.route("/media", methods=["GET"])
def media():
    kind = request.args.get("kind") or "image"
    exts = _KIND_EXTS.get(kind, _KIND_EXTS["image"])
    from sqlalchemy import or_

    q = MediaItem.query.filter(or_(*[MediaItem.original_filename.ilike("%" + e) for e in exts]))
    return jsonify(media=[_media(m) for m in q.order_by(MediaItem.created_at.desc()).limit(500)])


@bp.route("/media", methods=["POST"])
def media_upload():
    """An upload from the builder, through the Media library's own upload
    (its checks and de-duplication)."""
    from .routes import media_upload as _upload

    resp = _upload()
    status = 200
    if isinstance(resp, tuple):
        resp, status = resp[0], resp[1]
    data = resp.get_json(silent=True) or {}
    if status != 200 or not data.get("item"):
        return jsonify(error=data.get("error") or "The upload failed."), status if status != 200 else 400
    m = db.session.get(MediaItem, data["item"].get("id"))
    return jsonify(media=_media(m) if m else data["item"])


# ———— The design library (Hyprweb's sections) ————


@lru_cache(maxsize=1)
def _library_files() -> dict:
    out = {}
    for path in sorted(LIBRARY_DIR.glob("*.json")):
        try:
            data = json.loads(path.read_text())
        except ValueError:
            continue
        for item in data if isinstance(data, list) else [data]:
            if isinstance(item, dict) and item.get("id") and isinstance(item.get("tree"), dict):
                if _library_ok(item["tree"]):
                    out[item["id"]] = item
    return out


def _library_ok(tree: dict) -> bool:
    """A library item whose every element TS Pro has (no menus, loops,
    forms or other documents)."""
    for node in R.walk(tree):
        t = node.get("type")
        if t != "root" and registry.get(t) is None:
            return False
    return True


def _library_type(tree: dict) -> str:
    nodes = tree.get("children") or [] if tree.get("type") == "root" else [tree]
    return (nodes[0].get("type") if nodes and isinstance(nodes[0], dict) else None) or "section"


def library_index() -> list[dict]:
    return [
        {
            "id": k,
            "title": v.get("title", k),
            "category": v.get("category", "Sections"),
            "description": v.get("description", ""),
            "type": _library_type(v["tree"]),
        }
        for k, v in _library_files().items()
    ]


def _library_tree(item: dict) -> dict:
    tree = json.loads(json.dumps(item["tree"]))
    nodes = tree.get("children", []) if tree.get("type") == "root" else [tree]
    return R.clean_tree({"type": "root", "children": nodes})


@bp.route("/library/<item_id>")
def library_item(item_id):
    item = _library_files().get(item_id) or abort(404)
    return jsonify(item={**item, "tree": _library_tree(item)})


@bp.route("/library/<item_id>/preview")
def library_preview(item_id):
    item = _library_files().get(item_id) or abort(404)
    tree = _library_tree(item)
    ctx = R.RenderContext(builder=True)
    html = R.render_tree(tree, 0, ctx)
    return render_template(
        "builder/library_preview.html",
        html=html,
        page_css=Markup(ctx.sheet.text().replace("</", "<\\/")),
        global_css=Markup(styles.css(styles.get()).replace("</", "<\\/")),
        runtime_css=url_for("builder.runtime", ext="css", v=runtime_version()),
    )
