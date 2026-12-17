/* CSS templates in the builder's canvas: the twin of
   hyprweb/builder/csstpl.py, line for line. Both must give the same text for
   the same props (tests/test_builder_parity.py). Keep every change mirrored
   there. */
import { IDS, effective, mediaQuery, rangeQuery, isPlainObject, isResponsive, cssColor } from "./compiler.js";

const GENERIC_FONTS = new Set(["serif", "sans-serif", "monospace", "cursive", "system-ui", "inherit", "initial"]);
const NUM_RE = /^-?\d+(\.\d+)?$/;

/* ———— Values for one breakpoint ———— */

export function atBreakpoint(v, bp) {
  if (isResponsive(v)) { const e = effective(v, bp); return atBreakpoint(e === undefined ? null : e, bp); }
  if (isPlainObject(v)) {
    const out = {};
    for (const [k, x] of Object.entries(v)) out[k] = atBreakpoint(x, bp);
    return out;
  }
  if (Array.isArray(v)) return v.map((x) => atBreakpoint(x, bp));
  return v;
}

/* ———— Value helpers (twins in csstpl.py) ———— */

export function empty(v) {
  return v === null || v === undefined || v === "" || v === false ||
    (Array.isArray(v) && v.length === 0) || (isPlainObject(v) && Object.keys(v).length === 0);
}

export function fmt(v) {
  if (v === true) return "true";
  if (v === false) return "false";
  return String(v);
}

const isObj = (v) => isPlainObject(v) || Array.isArray(v);

export function unit(v, dflt = "px") {
  if (empty(v) || isObj(v)) return "";
  const s = fmt(v).trim();
  if (NUM_RE.test(s)) return s === "0" || s === "-0" ? s : s + dflt;
  return s;
}

export function font(v) {
  v = !empty(v) ? fmt(v).trim() : "";
  if (!v || v.startsWith("var(") || v.includes(",") || GENERIC_FONTS.has(v) || v.startsWith("'") || v.startsWith('"')) return v;
  return `"${v}", sans-serif`;
}

const TYPO = [["family", "font-family"], ["size", "font-size"], ["weight", "font-weight"],
  ["line_height", "line-height"], ["letter_spacing", "letter-spacing"], ["word_spacing", "word-spacing"],
  ["transform", "text-transform"], ["style", "font-style"], ["decoration", "text-decoration-line"],
  ["decoration_color", "text-decoration-color"], ["decoration_style", "text-decoration-style"],
  ["decoration_thickness", "text-decoration-thickness"], ["underline_offset", "text-underline-offset"],
  ["direction", "direction"], ["wrap", "text-wrap"], ["color", "color"]];

function typoDecls(t) {
  const out = [];
  const preset = t.preset;
  if (typeof preset === "string" && /^[a-z0-9_-]+$/.test(preset)) {
    out.push(`font-family:var(--hw-typo-${preset}-family)`, `font-size:var(--hw-typo-${preset}-size)`,
      `font-weight:var(--hw-typo-${preset}-weight)`, `line-height:var(--hw-typo-${preset}-line-height)`,
      `letter-spacing:var(--hw-typo-${preset}-letter-spacing)`,
      `text-transform:var(--hw-typo-${preset}-transform)`, `font-style:var(--hw-typo-${preset}-style)`);
  }
  for (const [key, prop] of TYPO) {
    let val = t[key];
    if (key === "color" && isPlainObject(val)) val = color(val);
    if (empty(val) || isObj(val)) continue;
    out.push(`${prop}:${key === "family" ? font(val) : fmt(val)}`);
  }
  return out;
}

export function typography(v) {
  if (!isPlainObject(v)) return "";
  let out = [];
  if ("typography" in v || (!TYPO.some(([k]) => k !== "color" && k in v) && !("preset" in v))) {
    if (!empty(v.color) && !Array.isArray(v.color) && color(v.color)) out.push(`color:${color(v.color)}`);
    if (!empty(v.text_align) && !isObj(v.text_align)) out.push(`text-align:${fmt(v.text_align)}`);
    if (isPlainObject(v.typography)) out = out.concat(typoDecls(v.typography));
  } else {
    out = out.concat(typoDecls(v));
  }
  return out.map((d) => d + ";").join("");
}

const SIDES = ["top", "right", "bottom", "left"];

export function spacing(v, prop) {
  if (!isPlainObject(v)) return "";
  return SIDES.filter((s) => !empty(v[s]) && unit(v[s])).map((s) => `${prop}-${s}:${unit(v[s])};`).join("");
}

export function border(v) {
  if (!isPlainObject(v)) return "";
  if (["all", ...SIDES].some((k) => isPlainObject(v[k]))) {
    const out = [];
    const base = isPlainObject(v.all) ? v.all : {};
    for (const s of SIDES) {
      const side = isPlainObject(v[s]) ? v[s] : {};
      const width = !empty(side.width) ? side.width : base.width;
      const style = !empty(side.style) ? side.style : base.style;
      const col = !empty(side.color) ? side.color : base.color;
      if (empty(width) && empty(style) && empty(col)) continue;
      if (!empty(width)) out.push(`border-${s}-width:${unit(width)};`);
      out.push(`border-${s}-style:${!empty(style) ? fmt(style) : "solid"};`);
      if (!empty(col) && color(col)) out.push(`border-${s}-color:${color(col)};`);
    }
    return out.join("");
  }
  const out = [];
  if (SIDES.some((s) => !empty(v[s]))) {
    for (const s of SIDES) out.push(`border-${s}-width:${!empty(v[s]) ? unit(v[s]) : "0"};`);
  }
  if (out.length || !empty(v.style)) out.push(`border-style:${fmt(v.style || "solid")};`);
  if (!empty(v.color) && color(v.color)) out.push(`border-color:${color(v.color)};`);
  return out.join("");
}

const CORNERS = [["tl", "top-left"], ["tr", "top-right"], ["br", "bottom-right"], ["bl", "bottom-left"]];

export function radius(v) {
  if (empty(v)) return "";
  if (!isPlainObject(v)) return Array.isArray(v) ? "" : `border-radius:${unit(v)};`;
  if (!empty(v.all)) return `border-radius:${unit(v.all)};`;
  return CORNERS.filter(([k]) => !empty(v[k])).map(([k, name]) => `border-${name}-radius:${unit(v[k])};`).join("");
}

export function shadowValue(v, text = false) {
  if (!Array.isArray(v)) return "";
  const parts = [];
  for (const s of v) {
    if (!isPlainObject(s) || empty(s.color)) continue;
    const bits = [unit(s.x || 0), unit(s.y || 0), unit(s.blur || 0)];
    if (!text) bits.push(unit(s.spread || 0));
    bits.push(color(s.color));
    if (s.inset && !text) bits.unshift("inset");
    parts.push(bits.join(" "));
  }
  return parts.join(", ");
}

export function shadow(v) {
  const val = shadowValue(v);
  return val ? `box-shadow:${val};` : "";
}

export function textShadow(v) {
  const val = shadowValue(v, true);
  return val ? `text-shadow:${val};` : "";
}

const FILTER_UNITS = { blur: ["blur_amount", "px"], "hue-rotate": ["rotate", "deg"] };

export function filters(v) {
  if (!Array.isArray(v)) return "";
  const parts = [];
  for (const f of v) {
    if (!isPlainObject(f) || empty(f.type)) continue;
    const t = fmt(f.type);
    const [key, dflt] = FILTER_UNITS[t] || ["amount", "%"];
    if (empty(f[key])) continue;
    parts.push(`${t}(${unit(f[key], dflt)})`);
  }
  return parts.join(" ");
}

export function transforms(v) {
  if (!Array.isArray(v)) return "";
  const parts = [];
  for (const t of v) {
    if (!isPlainObject(t)) continue;
    const kind = t.type;
    const g = (k, d = "px") => (!empty(t[k]) ? unit(t[k], d) : (d !== "" ? "0" : "1"));
    if (kind === "perspective" && !empty(t.perspective)) parts.push(`perspective(${unit(t.perspective)})`);
    else if (kind === "rotate") {
      for (const axis of ["x", "y", "z"]) {
        if (!empty(t["rotate_" + axis])) parts.push(`rotate${axis.toUpperCase()}(${unit(t["rotate_" + axis], "deg")})`);
      }
    } else if (kind === "rotate3d") {
      parts.push(`rotate3d(${fmt(t.x || 0)}, ${fmt(t.y || 0)}, ${fmt(t.z || 0)}, ${unit(t.angle || 0, "deg")})`);
    } else if (kind === "scale" && !empty(t.scale)) parts.push(`scale(${fmt(t.scale)})`);
    else if (kind === "scale3d") {
      parts.push(`scale3d(${fmt(!empty(t.scale_x) ? t.scale_x : 1)}, ${fmt(!empty(t.scale_y) ? t.scale_y : 1)}, ` +
        `${fmt(!empty(t.scale_z) ? t.scale_z : 1)})`);
    } else if (kind === "skew") parts.push(`skew(${g("skew_x", "deg")}, ${g("skew_y", "deg")})`);
    else if (kind === "translate") parts.push(`translate3d(${g("translate_x")}, ${g("translate_y")}, ${g("translate_z")})`);
  }
  return parts.join(" ");
}

export function transition(v) {
  if (!Array.isArray(v)) return "";
  const parts = [];
  for (const t of v) {
    if (!isPlainObject(t) || empty(t.duration)) continue;
    const prop = t.property === "custom" && !empty(t.custom_property) ? fmt(t.custom_property) : "all";
    const bits = [prop, unit(t.duration, "ms"), fmt(t.timing_function || "ease")];
    if (!empty(t.delay)) bits.push(unit(t.delay, "ms"));
    parts.push(bits.join(" "));
  }
  return parts.join(", ");
}

export function backgroundLayers(v) {
  if (!Array.isArray(v)) return "";
  const images = [], sizes = [], repeats = [], attach = [], pos = [], blends = [];
  for (const layer of [...v].reverse()) {
    if (!isPlainObject(layer)) continue;
    const kind = layer.type || "image";
    if (kind === "none") continue;
    if (kind === "image") {
      const img = layer.image;
      const url = isPlainObject(img) ? img.url : img;
      if (empty(url)) continue;
      images.push(`url("${fmt(url)}")`);
    } else if (kind === "gradient") {
      let g = layer.gradient;
      g = isPlainObject(g) ? g.value : g;
      if (empty(g)) continue;
      images.push(fmt(g));
    } else if (kind === "overlay_color") {
      const c = layer.overlay_color;
      if (empty(c)) continue;
      images.push(`linear-gradient(${fmt(c)}, ${fmt(c)})`);
    } else continue;
    let size = layer.size || "auto";
    if (size === "custom") size = `${unit(layer.size_manual_width) || "auto"} ${unit(layer.size_manual_height) || "auto"}`;
    sizes.push(fmt(size));
    repeats.push(fmt(layer.repeat || (kind === "image" ? "no-repeat" : "repeat")));
    attach.push(fmt(layer.attachment || "scroll"));
    let p = layer.position || "center";
    if (p === "custom") p = `${unit(layer.position_manual_left) || "0"} ${unit(layer.position_manual_top) || "0"}`;
    pos.push(fmt(p));
    blends.push(fmt(layer.blend || "normal"));
  }
  if (!images.length) return "";
  return `background-image:${images.join(", ")};background-size:${sizes.join(", ")};` +
    `background-repeat:${repeats.join(", ")};background-attachment:${attach.join(", ")};` +
    `background-position:${pos.join(", ")};background-blend-mode:${blends.join(", ")};`;
}

/* A color, gradients included ({"value": "linear-gradient(...)"}), and one
   with a dark-mode twin ({"value": light, "dark": dark}), which the sheet
   splits into a rule for each mode (compiler.js, darkSplit). */
export const color = cssColor;

export function focus(v) {
  if (!isPlainObject(v) || (empty(v.x) && empty(v.y))) return "";
  return `${fmt(!empty(v.x) ? v.x : 50)}% ${fmt(!empty(v.y) ? v.y : 50)}%`;
}

export function atOrBelow(bp, target) {
  if (empty(target) || typeof target !== "string" || !IDS.includes(target) || !IDS.includes(bp)) return false;
  return IDS.indexOf(bp) >= IDS.indexOf(target);
}

export const CSS_HELPERS = { typography, spacing, border, radius, shadow, shadow_value: shadowValue,
  text_shadow: textShadow, filters, transforms, transition, background_layers: backgroundLayers };
export const HELPERS = { unit, font, color, focus, empty, at_or_below: atOrBelow, css: CSS_HELPERS };

/* ———— Rendering ———— */

/* A color with its dark-mode twin printed without color() prints as one
   (csstpl.py's _finalize, the same): nunjucks has no finalize of its own. */
function printTwins(nunjucks) {
  const rt = nunjucks.runtime;
  if (!rt || rt.suppressValue.twins) return;
  const orig = rt.suppressValue;
  rt.suppressValue = (v, autoescape) => orig(isPlainObject(v) && "dark" in v ? cssColor(v) : v, autoescape);
  rt.suppressValue.twins = true;
}

export class CssTemplates {
  constructor(sources) {
    const nunjucks = window.nunjucks;
    printTwins(nunjucks);
    this.sources = sources || {};
    const self = this;
    const loader = {
      getSource(name) {
        let src = self.sources[name];
        if (src === undefined) throw new Error("No CSS template " + name);
        if (!name.startsWith("_") && "_macros" in self.sources) src = '{% import "_macros" as macros %}' + src;
        return { src, path: name, noCache: false };
      },
    };
    this.env = new nunjucks.Environment([loader], { autoescape: false, trimBlocks: true, lstripBlocks: true });
    for (const [k, v] of Object.entries(HELPERS)) this.env.addGlobal(k, v);
    this.compiled = new Map();
  }

  has(name) { return name in this.sources; }

  template(name) {
    if (!this.compiled.has(name)) this.compiled.set(name, this.env.getTemplate(name, true));
    return this.compiled.get(name);
  }

  render(name, props, bp, extra = null) {
    const view = atBreakpoint(props || {}, bp);
    const ctx = { content: view.content || {}, design: view.design || {}, settings: view.settings || {},
      breakpoint: bp, isBaseBreakpoint: bp === "base" };
    if (extra) Object.assign(ctx, extra);
    return this.template(name).render(ctx);
  }

  elementCss(name, props, root, sheet, extra = null) {
    const texts = {};
    for (const bp of IDS) texts[bp] = this.render(name, props, bp, extra);
    addRendered(sheet, root, texts);
  }

  settingsCss(props, root, sheet, builder = false) {
    this.elementCss("_settings", props, root, sheet);
    const settings = (props && props.settings) || {};
    const advanced = settings.advanced || {};
    const custom = advanced.css;
    const done = new Set();
    for (const bp of IDS) {
      const text = atBreakpoint(custom, bp);
      if (typeof text === "string" && text.trim() && !done.has(text)) {
        done.add(text);
        sheet.raw(mediaQuery(bp) || "", text.split("%%SELECTOR%%").join(root));
      }
    }
    const hide = settings.hide_on_breakpoint || {};
    let chosen = hide.hide;
    if (typeof chosen === "string") chosen = [chosen];
    if (Array.isArray(chosen)) {
      const previewHidden = hide.builder_preview === "hide";
      for (const bp of IDS) {
        if (chosen.includes(bp)) {
          sheet.add(rangeQuery(bp), root, builder && !previewHidden ? [["opacity", ".35"]] : [["display", "none"]]);
        }
      }
    }
    // Conditions > In-Builder Preview: Always Hide hides it in the canvas.
    const cond = isPlainObject(settings.conditions) ? settings.conditions : {};
    const rules = cond.conditions;
    if (builder && cond.builder_preview === "hide" && ((Array.isArray(rules) && rules.some((g) => Array.isArray(g) && g.length))
        || (isPlainObject(rules) && Array.isArray(rules.rules) && rules.rules.length))) {
      sheet.add("", root, [["display", "none"]]);
    }
  }
}

/* ———— Reading the output ———— */

function matchBrace(text, i) {
  let depth = 0, quote = "";
  const n = text.length;
  while (i < n) {
    const ch = text[i];
    if (quote) {
      if (ch === "\\") { i += 2; continue; }
      if (ch === quote) quote = "";
    } else if (ch === '"' || ch === "'") quote = ch;
    else if (ch === "{") depth++;
    else if (ch === "}") {
      depth--;
      if (depth === 0) return i;
    }
    i++;
  }
  return n;
}

const squash = (s) => s.split(/\s+/).filter(Boolean).join(" ");
const PROP_RE = /^-{0,2}[a-zA-Z][a-zA-Z0-9-]*$/;

function declarations(body) {
  const out = [], pieces = [];
  let buf = "", depth = 0, quote = "";
  for (let i = 0; i < body.length; i++) {
    const ch = body[i];
    if (quote) {
      buf += ch;
      if (ch === "\\" && i + 1 < body.length) { buf += body[i + 1]; i++; continue; }
      if (ch === quote) quote = "";
    } else if (ch === '"' || ch === "'") { quote = ch; buf += ch; }
    else if (ch === "(") { depth++; buf += ch; }
    else if (ch === ")") { depth = Math.max(0, depth - 1); buf += ch; }
    else if (ch === ";" && depth === 0) { pieces.push(buf); buf = ""; }
    else buf += ch;
  }
  pieces.push(buf);
  for (const piece of pieces) {
    const at = piece.indexOf(":");
    if (at === -1) continue;
    const prop = piece.slice(0, at).trim();
    const value = squash(piece.slice(at + 1));
    if (!prop || !value || !PROP_RE.test(prop)) continue;
    out.push([prop, value]);
  }
  return out;
}

export function parse(text) {
  text = text.replace(/\/\*[\s\S]*?\*\//g, "");
  const out = [];
  let i = 0;
  const n = text.length;
  while (i < n) {
    const brace = text.indexOf("{", i);
    if (brace === -1) break;
    const selector = squash(text.slice(i, brace).split("}").join(" "));
    const end = matchBrace(text, brace);
    const body = text.slice(brace + 1, end);
    if (selector.startsWith("@")) out.push(["@", selector + "{" + squash(body) + "}"]);
    else if (selector) {
      const decls = declarations(body);
      if (decls.length) out.push([selector.split(",").map((p) => p.trim()).join(", "), decls]);
    }
    i = end + 1;
  }
  return out;
}

export function addRendered(sheet, root, texts) {
  const eff = new Map();
  const raws = new Set();
  for (const bp of IDS) {
    const text = texts[bp];
    if (!text) continue;
    const media = mediaQuery(bp) || "";
    for (const [selector, decls] of parse(text.split("%%SELECTOR%%").join(root))) {
      if (selector === "@") {
        if (!raws.has(decls)) { raws.add(decls); sheet.raw(media, decls); }
        continue;
      }
      const keep = [];
      for (const [prop, value] of decls) {
        const key = selector + "\u0000" + prop;
        if (eff.get(key) === value) continue;
        eff.set(key, value);
        keep.push([prop, value]);
      }
      sheet.add(media, selector, keep);
    }
  }
}
