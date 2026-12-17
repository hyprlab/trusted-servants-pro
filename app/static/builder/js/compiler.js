/* Element props to CSS, in the builder's canvas.

   The same compiler as hyprweb/builder/css.py, line for line: the two must
   produce the same text for the same input (tests/test_builder_parity.py
   runs both). Keep every change mirrored there. */

// TS Pro's devices (app/builder/breakpoints.py): Tablet at 1024px and
// narrower, Phone at 720px and narrower, as its pages have always used.
export const BREAKPOINTS = [
  { id: "base", label: "Desktop", max: null, preview: 0, icon: "monitor" },
  { id: "tablet", label: "Tablet", max: 1024, preview: 768, icon: "tablet" },
  { id: "phone", label: "Phone", max: 720, preview: 390, icon: "smartphone" },
];
export const IDS = BREAKPOINTS.map((b) => b.id);
const GENERIC_FONTS = new Set(["serif", "sans-serif", "monospace", "cursive", "system-ui", "inherit", "initial"]);

export function isPlainObject(v) {
  if (v === null || typeof v !== "object" || Array.isArray(v)) return false;
  const proto = Object.getPrototypeOf(v);
  return proto === Object.prototype || proto === null;
}

export function isResponsive(v) {
  return isPlainObject(v) && Object.keys(v).some((k) => k.startsWith("@"));
}

export function at(v, bp = "base") {
  if (isResponsive(v)) return v["@" + bp] === undefined ? null : v["@" + bp];
  return bp === "base" ? v : null;
}

export function effective(v, bp = "base") {
  if (!isResponsive(v)) return v;
  const idx = Math.max(0, IDS.indexOf(bp));
  for (let i = idx; i >= 0; i--) {
    const x = v["@" + IDS[i]];
    if (!isEmpty(x)) return x;
  }
  return null;
}

/* The value a larger breakpoint passes down to this one, for placeholders. */
export function inherited(v, bp) {
  if (!isResponsive(v)) return bp === "base" ? null : v;
  const idx = IDS.indexOf(bp);
  for (let i = idx - 1; i >= 0; i--) {
    const x = v["@" + IDS[i]];
    if (!isEmpty(x)) return x;
  }
  return null;
}

export function mediaQuery(bp) {
  const b = BREAKPOINTS.find((x) => x.id === bp);
  return b && b.max ? `@media (max-width: ${b.max}px)` : null;
}

export function rangeQuery(bp) {
  const idx = IDS.indexOf(bp);
  const upper = BREAKPOINTS[idx].max;
  const lower = idx + 1 < BREAKPOINTS.length ? BREAKPOINTS[idx + 1].max + 1 : null;
  const parts = [];
  if (lower) parts.push(`(min-width: ${lower}px)`);
  if (upper) parts.push(`(max-width: ${upper}px)`);
  return parts.length ? "@media " + parts.join(" and ") : "@media all";
}

export function isEmpty(v) {
  return v === null || v === undefined || v === "" ||
    (Array.isArray(v) && v.length === 0) || (isPlainObject(v) && Object.keys(v).length === 0);
}

export function fmt(v) {
  if (v === true) return "true";
  if (v === false) return "false";
  return String(v);
}

export function px(v) {
  const s = fmt(v).trim();
  if (/^-?\d+(\.\d+)?$/.test(s)) return s !== "0" && s !== "-0" ? s + "px" : "0";
  return s;
}

/* A color with a dark-mode twin travels as a marker in its declaration
   until the sheet splits it: the light rule, and the same selector under
   html[data-theme="dark"] for the dark one (css.py, the same). */
const DARK_RE = /@@lt:(.*?):dk:(.*?):kd@@/g;
const DARK_SCOPE = 'html[data-theme="dark"] ';
export const darkMarker = (light, dark) => `@@lt:${light}:dk:${dark}:kd@@`;

export function darkSplit(value) {
  const v = String(value);
  if (!v.includes("@@lt:")) return [v, null];
  const light = [...v.matchAll(DARK_RE)].some((m) => !m[1].trim()) ? "" : v.replace(DARK_RE, (_, lt) => lt).trim();
  return [light, v.replace(DARK_RE, (_, lt, dk) => dk).trim()];
}

const darkSelector = (selector) => selector.split(",").map((p) => DARK_SCOPE + p.trim()).join(", ");

/* A color value as CSS: a gradient may come as {"value": ...}, and a color
   with a dark-mode twin as {"value", "dark"}, marked for the sheet. */
export function cssColor(v) {
  if (isPlainObject(v)) {
    const light = fmt(v.value || "");
    if (typeof v.dark === "string" && v.dark.trim()) return darkMarker(light, fmt(v.dark.trim()));
    return light;
  }
  return isEmpty(v) ? "" : fmt(v);
}

export class Sheet {
  constructor() { this.buckets = new Map(); }
  add(media, selector, decls) {
    if (!decls || !decls.length) return;
    const light = [], dark = [];
    for (const [p, v] of decls) {
      const [lt, dk] = darkSplit(v);
      if (dk === null) { light.push([p, v]); continue; }
      if (lt) light.push([p, lt]);
      dark.push([p, dk]);
    }
    this.put(media, selector, light);
    if (dark.length) this.put(media, darkSelector(selector), dark);
  }
  put(media, selector, decls) {
    if (!decls.length) return;
    if (!this.buckets.has(media)) this.buckets.set(media, new Map());
    const bucket = this.buckets.get(media);
    if (!bucket.has(selector)) bucket.set(selector, new Map());
    const rule = bucket.get(selector);
    for (const [p, v] of decls) rule.set(p, v);
  }
  raw(media, text) {
    if (!this.buckets.has(media)) this.buckets.set(media, new Map());
    const bucket = this.buckets.get(media);
    if (!bucket.has("\0raw")) bucket.set("\0raw", new Map());
    const r = bucket.get("\0raw");
    r.set(String(r.size), text);
  }
  text() {
    const order = [""].concat(IDS.slice(1).map(mediaQuery));
    const medias = order.concat([...this.buckets.keys()].filter((m) => !order.includes(m)));
    const out = [];
    for (const media of medias) {
      const bucket = this.buckets.get(media);
      if (!bucket || !bucket.size) continue;
      let body = "";
      for (const [sel, decls] of bucket) body += rule(sel, decls);
      out.push(media ? `${media}{${body}}` : body);
    }
    return out.join("");
  }
}

function rule(selector, decls) {
  if (selector === "\0raw") return [...decls.values()].join("");
  let s = selector + "{";
  for (const [p, v] of decls) s += `${p}:${v};`;
  return s + "}";
}

function joinSelector(root, part) {
  if (part.includes("%%SEL%%")) return part.split("%%SEL%%").join(root);
  return root + part;
}

function parts(selector) {
  return selector.split(",").map((p) => p.replace(/\s+$/, ""));
}

export function selectorFor(root, mapping, state) {
  const part = mapping.selector || "";
  if (state === "hover") {
    if (mapping.hover_selector !== undefined && mapping.hover_selector !== null) {
      return parts(mapping.hover_selector).map((p) => joinSelector(root, p)).join(",");
    }
    const ps = part ? parts(part) : [""];
    return ps.map((p) => joinSelector(root, p) + ":hover").join(",");
  }
  if (!part) return root;
  return parts(part).map((p) => joinSelector(root, p)).join(",");
}

export function fontFamily(v) {
  v = String(v).trim();
  if (!v || v.startsWith("var(") || v.includes(",") || GENERIC_FONTS.has(v) || v.startsWith("'") || v.startsWith('"')) return v;
  return `"${v}", sans-serif`;
}

export const TYPO = [["family", "font-family"], ["size", "font-size"], ["weight", "font-weight"],
  ["line_height", "line-height"], ["letter_spacing", "letter-spacing"], ["transform", "text-transform"],
  ["style", "font-style"], ["decoration", "text-decoration"], ["color", "color"]];
const SIDES = ["top", "right", "bottom", "left"];
const CORNERS = [["tl", "top-left"], ["tr", "top-right"], ["br", "bottom-right"], ["bl", "bottom-left"]];
const FILTERS = [["blur", "blur({}px)"], ["brightness", "brightness({}%)"], ["contrast", "contrast({}%)"],
  ["grayscale", "grayscale({}%)"], ["hue", "hue-rotate({}deg)"], ["invert", "invert({}%)"],
  ["saturate", "saturate({}%)"], ["sepia", "sepia({}%)"]];

export function declarations(type, mapping, v) {
  const prop = mapping.property;
  if (mapping.map) {
    v = mapping.map[fmt(v)];
    if (isEmpty(v)) return [];
  }
  if (type === "typography") {
    if (!isPlainObject(v)) return [];
    const out = [];
    for (const [key, cssProp] of TYPO) {
      const val = key === "color" ? cssColor(v[key]) : v[key];
      if (isEmpty(val)) continue;
      out.push([cssProp, key === "family" ? fontFamily(fmt(val)) : fmt(val)]);
    }
    return out;
  }
  if (type === "spacing") {
    if (!isPlainObject(v)) return [];
    return SIDES.filter((s) => !isEmpty(v[s])).map((s) => [`${prop}-${s}`, px(v[s])]);
  }
  if (type === "border") {
    if (!isPlainObject(v)) return [];
    // Sides left empty are 0 once any is set (see css.py).
    const out = SIDES.some((s) => !isEmpty(v[s])) ? SIDES.map((s) => [`border-${s}-width`, !isEmpty(v[s]) ? px(v[s]) : "0"]) : [];
    if (out.length || !isEmpty(v.style)) out.push(["border-style", fmt(v.style || "solid")]);
    if (!isEmpty(cssColor(v.color))) out.push(["border-color", cssColor(v.color)]);
    return out;
  }
  if (type === "radius") {
    if (!isPlainObject(v)) return isEmpty(v) ? [] : [["border-radius", px(v)]];
    return CORNERS.filter(([k]) => !isEmpty(v[k])).map(([k, name]) => [`border-${name}-radius`, px(v[k])]);
  }
  if (type === "shadow") {
    if (!Array.isArray(v)) return [];
    const ps = [];
    for (const s of v) {
      if (!isPlainObject(s) || isEmpty(s.color)) continue;
      const bits = [px(s.x || 0), px(s.y || 0), px(s.blur || 0)];
      if (prop !== "text-shadow") bits.push(px(s.spread || 0));
      bits.push(cssColor(s.color));
      if (s.inset && prop !== "text-shadow") bits.unshift("inset");
      ps.push(bits.join(" "));
    }
    return ps.length ? [[prop || "box-shadow", ps.join(", ")]] : [];
  }
  if (type === "filter") {
    if (!isPlainObject(v)) return [];
    const ps = FILTERS.filter(([k]) => !isEmpty(v[k])).map(([k, tpl]) => tpl.replace("{}", fmt(v[k])));
    return ps.length ? [[prop || "filter", ps.join(" ")]] : [];
  }
  if (type === "transform") {
    if (!isPlainObject(v)) return [];
    const ps = [];
    if (!isEmpty(v.x) || !isEmpty(v.y)) ps.push(`translate(${px(v.x || 0)}, ${px(v.y || 0)})`);
    if (!isEmpty(v.rotate)) ps.push(`rotate(${fmt(v.rotate)}deg)`);
    if (!isEmpty(v.scale)) ps.push(`scale(${fmt(v.scale)})`);
    if (!isEmpty(v.skew_x) || !isEmpty(v.skew_y)) ps.push(`skew(${fmt(v.skew_x || 0)}deg, ${fmt(v.skew_y || 0)}deg)`);
    return ps.length ? [["transform", ps.join(" ")]] : [];
  }
  if (type === "background") return background(v);
  if (type === "color" && isPlainObject(v)) {
    v = cssColor(v);
    if (isEmpty(v)) return [];
  }
  if (isPlainObject(v) || Array.isArray(v)) return [];
  let value = fmt(v);
  if (mapping.template) {
    const num = value.match(/-?\d*\.?\d+/);
    value = mapping.template.split("{v}").join(value).split("{n}").join(num ? num[0] : "0");
  }
  return prop ? [[prop, value]] : [];
}

function background(v) {
  if (!isPlainObject(v)) return [];
  const out = [];
  const kind = v.type || "color";
  if (!isEmpty(cssColor(v.color))) out.push(["background-color", cssColor(v.color)]);
  const layers = [];
  if (kind === "gradient" && !isEmpty(v.gradient)) layers.push(fmt(v.gradient));
  const image = v.image;
  const url = isPlainObject(image) ? image.url : image;
  if (kind === "image" && !isEmpty(url)) {
    if (!isEmpty(v.gradient)) layers.push(fmt(v.gradient));
    layers.push(`url("${fmt(url)}")`);
  }
  if (layers.length) out.push(["background-image", layers.join(", ")]);
  if (kind === "image" && !isEmpty(url)) {
    for (const [key, cssProp] of [["position", "background-position"], ["size", "background-size"],
      ["repeat", "background-repeat"], ["attachment", "background-attachment"]]) {
      if (!isEmpty(v[key])) out.push([cssProp, fmt(v[key])]);
    }
  }
  return out;
}

function overlay(sheet, media, root, v) {
  if (!isPlainObject(v)) return;
  const ov = v.overlay;
  if (isEmpty(ov)) return;
  sheet.add(media, root, [["position", "relative"], ["isolation", "isolate"]]);
  const decls = [["content", '""'], ["position", "absolute"], ["inset", "0"], ["z-index", "-1"],
    ["pointer-events", "none"], ["border-radius", "inherit"], ["background", fmt(ov)]];
  if (!isEmpty(v.overlay_opacity)) decls.push(["opacity", fmt(v.overlay_opacity)]);
  sheet.add(media, root + "::before", decls);
}

export function emitControl(ctl, props, root, sheet) {
  const states = [null].concat(ctl.states || []);
  for (const state of states) {
    const key = state === null ? ctl.key : `${ctl.key}:${state}`;
    const value = props[key];
    if (isEmpty(value)) continue;
    const bps = isResponsive(value) ? IDS : ["base"];
    for (const bp of bps) {
      const v = at(value, bp);
      if (isEmpty(v)) continue;
      const media = mediaQuery(bp) || "";
      for (const mapping of ctl.css) {
        const sel = selectorFor(root, mapping, state);
        sheet.add(media, sel, declarations(ctl.type, mapping, v));
        if (ctl.type === "background" && state === null) overlay(sheet, media, sel, v);
      }
    }
  }
}

export function elementCss(cssControls, props, root, sheet) {
  for (const ctl of cssControls) emitControl(ctl, props, root, sheet);
}
