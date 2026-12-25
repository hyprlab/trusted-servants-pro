"""Global settings: Breakdance's Global Settings (colors, buttons,
typography, forms, containers, code, other) and Hyprweb's global classes,
edited in the builder's Global Settings panel.

Stored as one JSON setting ("global_styles"). The panel's controls are
schema/global.json; ``css()`` renders elements/_global.css once per
breakpoint (the CSS template mechanism elements use) into the stylesheet
every page links (/hw/global.css). The builder asks the server for this
stylesheet as the settings change, so there is one implementation of it.

Settings saved before this shape ("colors" as a list, "buttons.base",
"forms.field_*"...) are read through ``upgrade``, key by key.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote_plus

from . import csstpl, tree
from .breakpoints import IDS, at, is_responsive, normalize
from .css import Sheet
from .host import json_setting, set_json_setting

KEYS = ("colors", "buttons", "typography", "forms", "containers", "code", "other", "classes")

# The shape settings had before Breakdance's Global Settings, with the
# values a site started with. DEFAULTS is this, upgraded.
OLD_DEFAULTS = {
    "colors": [
        {"id": "primary", "name": "Primary", "value": "#3b5bdb"},
        {"id": "secondary", "name": "Secondary", "value": "#0b7285"},
        {"id": "accent", "name": "Accent", "value": "#f59f00"},
        {"id": "text", "name": "Text", "value": "#343a40"},
        {"id": "heading", "name": "Headings", "value": "#111418"},
        {"id": "muted", "name": "Muted text", "value": "#6b7280"},
        {"id": "background", "name": "Background", "value": "#ffffff"},
        {"id": "alternate", "name": "Alternate background", "value": "#f4f5f7"},
        {"id": "border", "name": "Borders", "value": "#e3e5e8"},
        {"id": "dark", "name": "Dark", "value": "#16181d"},
        {"id": "light", "name": "Light", "value": "#ffffff"},
    ],
    "typography": {
        "body": {
            "@base": {
                "family": "Inter",
                "size": "17px",
                "weight": "400",
                "line_height": "1.65",
                "color": "var(--hw-color-text)",
            },
            "@phone_portrait": {"size": "16px"},
        },
        "headings": {
            "family": "Inter",
            "weight": "700",
            "line_height": "1.15",
            "letter_spacing": "-0.02em",
            "color": "var(--hw-color-heading)",
        },
        "h1": {
            "@base": {"size": "56px", "letter_spacing": "-0.03em"},
            "@tablet_portrait": {"size": "44px"},
            "@phone_portrait": {"size": "36px"},
        },
        "h2": {
            "@base": {"size": "40px"},
            "@tablet_portrait": {"size": "34px"},
            "@phone_portrait": {"size": "28px"},
        },
        "h3": {"@base": {"size": "28px"}, "@phone_portrait": {"size": "23px"}},
        "h4": {"@base": {"size": "22px"}, "@phone_portrait": {"size": "20px"}},
        "h5": {"size": "18px"},
        "h6": {"size": "16px", "transform": "uppercase", "letter_spacing": "0.06em"},
        "links": {
            "color": "var(--hw-color-primary)",
            "hover_color": "var(--hw-color-heading)",
            "decoration": "underline",
        },
        "presets": [
            {
                "id": "lead",
                "name": "Lead",
                "value": {
                    "@base": {"size": "21px", "line_height": "1.55"},
                    "@phone_portrait": {"size": "19px"},
                },
            },
            {
                "id": "eyebrow",
                "name": "Eyebrow",
                "value": {
                    "size": "13px",
                    "weight": "700",
                    "transform": "uppercase",
                    "letter_spacing": "0.12em",
                    "color": "var(--hw-color-primary)",
                },
            },
            {"id": "small", "name": "Small", "value": {"size": "14px", "line_height": "1.5"}},
        ],
        "custom_fonts": [],
    },
    "buttons": {
        "base": {
            "typography": {"weight": "600", "size": "16px", "line_height": "1.2"},
            "radius": "8px",
            "padding": {"top": "14px", "right": "24px", "bottom": "14px", "left": "24px"},
            "transition": "160ms",
        },
        "primary": {
            "background": "var(--hw-color-primary)",
            "color": "#ffffff",
            "hover_background": "var(--hw-color-heading)",
            "hover_color": "#ffffff",
            "border_color": "",
            "border_width": "",
        },
        "secondary": {
            "background": "var(--hw-color-alternate)",
            "color": "var(--hw-color-heading)",
            "hover_background": "var(--hw-color-border)",
            "hover_color": "var(--hw-color-heading)",
            "border_color": "",
            "border_width": "",
        },
        "outline": {
            "background": "transparent",
            "color": "var(--hw-color-heading)",
            "hover_background": "var(--hw-color-heading)",
            "hover_color": "#ffffff",
            "border_color": "var(--hw-color-heading)",
            "border_width": "2px",
        },
        "text": {
            "background": "transparent",
            "color": "var(--hw-color-primary)",
            "hover_background": "transparent",
            "hover_color": "var(--hw-color-heading)",
            "border_color": "",
            "border_width": "",
        },
        "sizes": {"sm": "0.85", "md": "1", "lg": "1.2"},
    },
    "forms": {
        "field_background": "#ffffff",
        "field_color": "var(--hw-color-text)",
        "field_border": "var(--hw-color-border)",
        "field_border_width": "1px",
        "field_radius": "8px",
        "field_padding": {"top": "12px", "right": "14px", "bottom": "12px", "left": "14px"},
        "focus_color": "var(--hw-color-primary)",
        "placeholder_color": "var(--hw-color-muted)",
        "label_typography": {"size": "15px", "weight": "600", "color": "var(--hw-color-heading)"},
        "gap": "18px",
    },
    "containers": {
        "width": "1200px",
        "section_padding_y": {"@base": "96px", "@tablet_portrait": "72px", "@phone_portrait": "56px"},
        "section_padding_x": {"@base": "32px", "@phone_portrait": "20px"},
        "columns_gap": {"@base": "32px", "@phone_portrait": "24px"},
    },
    "other": {
        "smooth_scroll": True,
        "selection_background": "",
        "selection_color": "",
        "load_google_fonts": True,
    },
    "code": {"css": "", "head": "", "body_end": ""},
    "classes": [],
}

# Palette ids whose variable a named color now sets (--hw-color-text...).
NAMED = {
    "brand": "brand",
    "brand-hover": "brand_hover",
    "text": "text",
    "headings": "headings",
    "links": "links",
    "links-hover": "links_hover",
    "background": "background",
}


def merge(base, over):
    if (
        isinstance(base, dict)
        and isinstance(over, dict)
        and not is_responsive(over)
        and not is_responsive(base)
    ):
        out = dict(base)
        for k, v in over.items():
            out[k] = merge(base.get(k), v) if k in base else v
        return out
    return copy.deepcopy(over) if over is not None else copy.deepcopy(base)


def color_id(raw: str) -> str:
    return re.sub(r"[^a-z0-9-]", "", (raw or "").lower())[:40]


# ———— Upgrading the older shape ————


def _old(key: str, v) -> bool:
    """Whether a top-level value has the shape from before."""
    if key == "colors":
        return isinstance(v, list)
    if not isinstance(v, dict):
        return False
    if key == "typography":
        return any(
            k in v for k in ("body", "headings", "h1", "h2", "h3", "h4", "h5", "h6", "links", "presets")
        )
    if key == "buttons":
        return any(k in v for k in ("base", "outline", "text", "sizes")) or any(
            isinstance(v.get(s), dict)
            and any(k in v[s] for k in ("hover_background", "hover_color", "border_width"))
            for s in ("primary", "secondary")
        )
    if key == "forms":
        return any(
            k.startswith("field_") or k in ("focus_color", "placeholder_color", "label_typography", "gap")
            for k in v
        )
    if key == "containers":
        return any(k in v for k in ("width", "section_padding_y", "section_padding_x", "columns_gap"))
    if key == "code":
        return "css" in v
    return False


def _blank(v) -> bool:
    return v is None or v == "" or v == {} or v == []


def _whole(v):
    """A typography value set per breakpoint as a whole: an old value whose
    fields were each set per breakpoint becomes one value per breakpoint."""
    if not isinstance(v, dict):
        return None
    if is_responsive(v):
        return {bp: dict(x) for bp, x in v.items() if isinstance(x, dict)}
    if not any(is_responsive(x) for x in v.values()):
        return dict(v)
    out = {}
    for bp in IDS:
        d = {k: at(x, bp) for k, x in v.items()}
        d = {k: x for k, x in d.items() if not _blank(x)}
        if d:
            out["@" + bp] = d
    return out


def _single(r):
    """A responsive value with only its base set, as a plain value."""
    if is_responsive(r) and list(r) == ["@base"]:
        return r["@base"]
    return r


def _split(v, drop=()):
    """An old typography value as (color, typography): the color goes to a
    typography section's Color control."""
    w = _whole(v)
    if w is None:
        return None, None
    if is_responsive(w):
        color = {bp: x.pop("color") for bp, x in w.items() if "color" in x}
        for x in w.values():
            for k in drop:
                x.pop(k, None)
        w = {bp: x for bp, x in w.items() if x}
        return _single(color) or None, _single(w) or None
    color = w.pop("color", None)
    for k in drop:
        w.pop(k, None)
    return color, w or None


def _section(color, typo) -> dict:
    out = {}
    if not _blank(color):
        out["color"] = color
    if not _blank(typo):
        out["typography"] = typo
    return out


def _family(v):
    w = _whole(v)
    if w is None:
        return ""
    base = w.get("@base") if is_responsive(w) else w
    fam = (base or {}).get("family")
    return fam if isinstance(fam, str) else ""


def _up_colors(pal: list, typ: dict) -> dict:
    named, keep, ids = {}, [], set()
    for c in pal or []:
        if not isinstance(c, dict):
            continue
        cid = color_id(c.get("id", ""))
        if not cid:
            continue
        ids.add(cid)
        if cid in NAMED:
            named[NAMED[cid]] = c.get("value") or ""
        else:
            keep.append({"id": cid, "name": c.get("name") or cid, "value": c.get("value") or ""})
    links = (typ or {}).get("links") or {}
    head_color, _ = _split((typ or {}).get("headings"))
    out = {
        "brand": named.get("brand") or ("var(--hw-color-primary)" if "primary" in ids else ""),
        "text": named.get("text", ""),
        "headings": named.get("headings")
        or (head_color if isinstance(head_color, str) else "")
        or ("var(--hw-color-heading)" if "heading" in ids else ""),
        "links": named.get("links") or links.get("color") or "",
        "links_hover": named.get("links_hover") or links.get("hover_color") or "",
        "background": named.get("background", ""),
        "palette": {"colors": keep, "gradients": []},
    }
    if named.get("brand_hover"):
        out["brand_hover"] = named["brand_hover"]
    return {k: v for k, v in out.items() if not _blank(v) or k == "palette"}


def _up_typography(t: dict, moved_headings_color: bool) -> dict:
    body, heads = t.get("body") or {}, t.get("headings") or {}
    out = {}
    bf, hf = _family(body), _family(heads)
    if bf:
        out["body_font"] = bf
    if hf:
        out["heading_font"] = hf
    adv = {}
    color, typo = _split(body, ("family",) if bf else ())
    if color == "var(--hw-color-text)":
        color = None
    adv["body"] = _section(color, typo)
    hs = {}
    color, typo = _split(heads, ("family",) if hf else ())
    if moved_headings_color and isinstance(color, str):
        color = None
    hs["all_headings"] = _section(color, typo)
    for h in ("h1", "h2", "h3", "h4", "h5", "h6"):
        hs[h] = _section(*_split(t.get(h)))
    adv["headings"] = hs
    links = t.get("links") or {}
    if links.get("decoration"):
        adv["links"] = {"decoration": {"line": links["decoration"]}}
    out["advanced"] = adv
    presets = []
    for p in t.get("presets") or []:
        if not isinstance(p, dict):
            continue
        pid = color_id(p.get("id", ""))
        if pid:
            presets.append(
                {"preset": {"id": pid, "label": p.get("name") or pid}, "custom": _whole(p.get("value")) or {}}
            )
    out["global_typography"] = {"typography_presets": presets}
    out["custom_fonts"] = list(t.get("custom_fonts") or [])
    return out


def _up_button(base: dict, st: dict) -> dict:
    out = {}
    typo = dict(base.get("typography") or {})
    section = _section(None, typo)
    if st.get("color"):
        section["color"] = st["color"]
    if st.get("hover_color"):
        section["color_hover"] = st["hover_color"]
    if section:
        out["typography"] = section
    if st.get("background"):
        out["background"] = st["background"]
    if st.get("hover_background"):
        out["background_hover"] = st["hover_background"]
    if st.get("border_width"):
        out["outline"] = True
        out["width"] = st["border_width"]
        if st.get("border_color"):
            out["color"] = st["border_color"]
    if base.get("radius"):
        out["corners"] = "custom"
        out["corner_radius"] = base["radius"]
    if isinstance(base.get("padding"), dict):
        out["size"] = {"size": "custom", "padding": base["padding"]}
    if base.get("transition"):
        out["effects"] = {"transition_duration": base["transition"]}
    return out


def _up_forms(f: dict) -> dict:
    fields = {}
    if f.get("field_background"):
        fields["background"] = f["field_background"]
    borders = {}
    if f.get("field_border_width") or f.get("field_border"):
        side = {"style": "solid"}
        if f.get("field_border_width"):
            side["width"] = f["field_border_width"]
        if f.get("field_border"):
            side["color"] = f["field_border"]
        borders["border"] = {"all": side}
    if f.get("field_radius"):
        borders["radius"] = f["field_radius"]
    if borders:
        fields["borders"] = borders
    if isinstance(f.get("field_padding"), dict):
        fields["padding"] = {"padding": f["field_padding"]}
    if f.get("focus_color"):
        fields["focused"] = {
            "border": f["focus_color"],
            "shadow": [
                {
                    "x": "0px",
                    "y": "0px",
                    "blur": "0px",
                    "spread": "3px",
                    "color": f"color-mix(in srgb, {f['focus_color']} 22%, transparent)",
                }
            ],
        }
    if f.get("placeholder_color"):
        fields["placeholder"] = f["placeholder_color"]
    typography = {}
    if isinstance(f.get("label_typography"), dict):
        typography["labels"] = _section(*_split(f["label_typography"]))
    if f.get("field_color"):
        typography["values"] = {"color": f["field_color"]}
    out = {}
    if fields:
        out["fields"] = fields
    if typography:
        out["typography"] = typography
    return out


def _up_containers(c: dict) -> dict:
    sections = {}
    width = c.get("width")
    if not _blank(width):
        sections["container_width"] = at(width, "base") if is_responsive(width) else width
    if not _blank(c.get("section_padding_y")):
        sections["vertical_padding"] = c["section_padding_y"]
    if not _blank(c.get("section_padding_x")):
        sections["horizontal_padding"] = c["section_padding_x"]
    out = {"sections": sections}
    if not _blank(c.get("columns_gap")):
        out["column_gap"] = c["columns_gap"]
    return out


def _up_code(c: dict) -> dict:
    out = {"stylesheets": [], "scripts": [], "head": c.get("head") or "", "body_end": c.get("body_end") or ""}
    if (c.get("css") or "").strip():
        out["stylesheets"].append({"name": "Custom CSS", "code": c["css"]})
    return out


_LAYOUT = {
    "display": "display",
    "direction": "flex_direction",
    "align_items": "align_items",
    "justify": "justify_content",
    "wrap": "flex_wrap",
    "gap": "gap",
}
_GRID = {
    "grid_columns": "columns",
    "grid_row_gap": "row_gap",
    "grid_column_gap": "column_gap",
    "grid_auto_flow": "auto_flow",
    "grid_align": "align",
}


def upgrade_class(item: dict) -> dict:
    """A global class saved with the version 1 class controls, with its
    properties in the Wrapper's sections."""
    if not isinstance(item, dict) or item.get("v") == 2:
        return item
    old = dict(item.get("props") or {})
    hover_typo = old.pop("typography:hover", None)
    rest = tree.upgrade_common(old)
    settings = rest.pop("settings", {}) or {}
    adv = settings.get("advanced") or {}
    props = copy.deepcopy(adv.get("wrapper") or {})
    hover = copy.deepcopy(adv.get("wrapper_hover") or {})
    for k, path in _LAYOUT.items():
        if not _blank(rest.get(k)):
            tree.set_path(props, f"layout.{path}", rest[k])
    if not _blank(rest.get("text_align")):
        tree.set_path(props, "typography.text_align", rest["text_align"])
    grid = {path: rest[k] for k, path in _GRID.items() if not _blank(rest.get(k))}
    if grid:
        props["legacy_grid"] = grid
    if not _blank(hover_typo):
        tree.set_path(hover, "typography.typography", hover_typo)
    if hover:
        props["hover"] = hover
    return {"name": item.get("name") or "", "v": 2, "props": props}


def upgrade(stored) -> dict:
    """Stored settings with every key in the current shape."""
    if not isinstance(stored, dict):
        return {}
    out = dict(stored)
    old_keys = [k for k in KEYS if _old(k, stored.get(k))]
    if old_keys:
        old = merge(OLD_DEFAULTS, {k: stored[k] for k in old_keys})
        new = _convert(old)
        for k in old_keys:
            out[k] = new[k]
    if isinstance(out.get("classes"), list):
        out["classes"] = [upgrade_class(c) for c in out["classes"] if isinstance(c, dict)]
    return out


def _convert(old: dict) -> dict:
    typ = old.get("typography") or {}
    colors = _up_colors(old.get("colors") or [], typ)
    buttons = old.get("buttons") or {}
    base = buttons.get("base") or {}
    return {
        "colors": colors,
        "typography": _up_typography(typ, bool(colors.get("headings"))),
        "buttons": {
            "primary": _up_button(base, buttons.get("primary") or {}),
            "secondary": _up_button(base, buttons.get("secondary") or {}),
        },
        "forms": _up_forms(old.get("forms") or {}),
        "containers": _up_containers(old.get("containers") or {}),
        "code": _up_code(old.get("code") or {}),
        "other": dict(old.get("other") or {}),
        "classes": [upgrade_class(c) for c in old.get("classes") or [] if isinstance(c, dict)],
    }


DEFAULTS = _convert(OLD_DEFAULTS)


# ———— Reading and saving ————


def resolve(raw) -> dict:
    """Settings as stored (or sent by the builder), upgraded and over the
    defaults."""
    out = merge(DEFAULTS, upgrade(raw if isinstance(raw, dict) else {}))
    # Hyprweb's breakpoint ids, in the defaults and in styles saved from them,
    # write no media query: a section kept its desktop padding on every device.
    containers = out.get("containers")
    if isinstance(containers, dict) and "sections" in containers:
        out["containers"] = {**containers, "sections": normalize(containers["sections"])}
    return out


def get() -> dict:
    return resolve(json_setting("global_styles", {}))


def save(styles: dict) -> dict:
    if not isinstance(styles, dict):
        raise ValueError("Global styles must be an object.")
    clean = upgrade({k: styles[k] for k in KEYS if k in styles})
    set_json_setting("global_styles", clean)
    return get()


# ———— The panel ————


@lru_cache(maxsize=1)
def controls() -> list:
    """The Global Settings panel's control tree, with paths."""
    return tree.expand(json.loads((tree.SCHEMA_DIR / "global.json").read_text()), "")


@lru_cache(maxsize=1)
def class_controls() -> list:
    """A global class's controls: the Wrapper's sections, and Hover with
    the same again."""
    wrapper = []
    for sec in tree.universal_source():
        for n in sec.get("children") or []:
            if n.get("key") == "wrapper":
                wrapper = [{k: v for k, v in c.items()} for c in n.get("children") or []]
    nodes = wrapper + [
        {
            "key": "hover",
            "label": "Hover",
            "type": "section",
            "ui": "popout",
            "children": copy.deepcopy(wrapper),
        }
    ]
    return tree.expand(nodes, "")


# ———— The stylesheet ————


def _view(s: dict) -> dict:
    """The settings as _global.css reads them: ids made safe for CSS."""
    v = {k: s.get(k) for k in KEYS if k not in ("classes", "code")}
    colors = copy.deepcopy(v.get("colors") or {})
    if isinstance(colors, dict):
        pal = colors.get("palette") if isinstance(colors.get("palette"), dict) else {}
        for key in ("colors", "gradients"):
            pal[key] = [
                dict(c, id=color_id(c.get("id", "")))
                for c in pal.get(key) or []
                if isinstance(c, dict) and color_id(c.get("id", "")) and not _blank(c.get("value"))
            ]
        colors["palette"] = pal
    v["colors"] = colors
    typ = copy.deepcopy(v.get("typography") or {})
    if isinstance(typ, dict):
        gt = typ.get("global_typography") if isinstance(typ.get("global_typography"), dict) else {}
        presets = []
        for p in gt.get("typography_presets") or []:
            if not isinstance(p, dict) or not isinstance(p.get("preset"), dict):
                continue
            pid = color_id(p["preset"].get("id", ""))
            if pid:
                presets.append(dict(p, preset=dict(p["preset"], id=pid)))
        gt["typography_presets"] = presets
        typ["global_typography"] = gt
    v["typography"] = typ
    return v


def css(styles: dict | None = None) -> str:
    s = styles or get()
    sheet = Sheet()
    view = {"settings": _view(s)}
    texts = {bp: csstpl.render("_global", view, bp) for bp in IDS}
    csstpl.add_rendered(sheet, ":root", texts)
    for item in s.get("classes") or []:
        if not isinstance(item, dict):
            continue
        name = re.sub(r"[^A-Za-z0-9_-]", "", item.get("name") or "")
        if name:
            csstpl.element_css(
                "_class", {"design": upgrade_class(item).get("props") or {}}, "." + name, sheet
            )
    typ = s.get("typography") or {}
    out = _font_faces(typ.get("custom_fonts") or [] if isinstance(typ, dict) else []) + sheet.text()
    code = s.get("code") or {}
    for item in code.get("stylesheets") or [] if isinstance(code, dict) else []:
        if isinstance(item, dict) and (item.get("code") or "").strip():
            out += item["code"]
    return out


def scripts_html(styles: dict) -> str:
    """Code > Scripts, for the end of every page."""
    code = styles.get("code") or {}
    out = []
    for item in code.get("scripts") or [] if isinstance(code, dict) else []:
        if isinstance(item, dict) and (item.get("code") or "").strip():
            out.append("<script>" + re.sub(r"</(script)", r"<\\/\1", item["code"], flags=re.I) + "</script>")
    return "".join(out)


FONT_FORMATS = {"woff2": "woff2", "woff": "woff", "ttf": "truetype", "otf": "opentype"}


def _font_faces(fonts: list) -> str:
    out = []
    for font in fonts:
        if (
            not isinstance(font, dict)
            or not font.get("family")
            or not str(font.get("url", "")).startswith("/media/")
        ):
            continue
        ext = font["url"].rsplit(".", 1)[-1].lower()
        family = re.sub(r'["\\<>]', "", font["family"])
        weight = re.sub(r"[^0-9 a-z]", "", str(font.get("weight") or "100 900"))
        style = font.get("style") if font.get("style") in ("normal", "italic", "oblique") else "normal"
        out.append(
            f'@font-face{{font-family:"{family}";src:url("{font["url"]}") format("{FONT_FORMATS.get(ext, "woff2")}");'
            f"font-weight:{weight};font-style:{style};font-display:swap;}}"
        )
    return "".join(out)


@lru_cache(maxsize=1)
def google_fonts() -> dict:
    path = Path(__file__).resolve().parent.parent / "static" / "builder" / "data" / "google-fonts.json"
    try:
        return {f["f"]: f for f in json.loads(path.read_text())}
    except (OSError, ValueError):
        return {}


def families_in(styles: dict) -> set:
    out = set()

    def visit(v):
        if isinstance(v, dict):
            if isinstance(v.get("family"), str):
                out.add(v["family"])
            for x in v.values():
                visit(x)
        elif isinstance(v, list):
            for x in v:
                visit(x)

    typ = styles.get("typography") or {}
    if isinstance(typ, dict):
        for key in ("body_font", "heading_font"):
            if isinstance(typ.get(key), str) and typ[key]:
                out.add(typ[key])
    visit(typ)
    visit(styles.get("buttons") or {})
    visit(styles.get("forms") or {})
    visit(styles.get("classes") or [])
    return out


def google_fonts_url(families: set) -> str:
    """One stylesheet address for every Google font in use, with each one's
    weights and italics."""
    known = google_fonts()
    parts = []
    for fam in sorted(families):
        info = known.get(fam.strip().strip("\"'"))
        if not info:
            continue
        weights = info.get("w") or [400]
        italics = info.get("i") or []
        if italics:
            axes = ";".join([f"0,{w}" for w in weights] + [f"1,{w}" for w in italics])
            parts.append(f"family={quote_plus(info['f'])}:ital,wght@{axes}")
        else:
            parts.append(f"family={quote_plus(info['f'])}:wght@{';'.join(str(w) for w in weights)}")
    if not parts:
        return ""
    return "https://fonts.googleapis.com/css2?" + "&".join(parts) + "&display=swap"


def version(styles: dict | None = None) -> str:
    return hashlib.sha256(json.dumps(styles or get(), sort_keys=True).encode()).hexdigest()[:12]
