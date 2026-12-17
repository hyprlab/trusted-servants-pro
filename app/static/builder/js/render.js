/* Elements to HTML and CSS in the builder's canvas.

   The twin of hyprweb/builder/render.py: the same templates (Nunjucks here,
   Jinja2 there), the same names in them, the same attributes on each
   element's root. Elements marked "ssr" (global blocks, post loops, the
   post's content) need the database; the canvas asks the server for them. */
import { Sheet, elementCss, fmt, isPlainObject } from "./compiler.js";
import { CssTemplates } from "./csstpl.js";
import { resolveDyn } from "./dyndata.js";

const nunjucks = window.nunjucks;
const CLASS_RE = /^-?[_a-zA-Z][_a-zA-Z0-9-]*$/;
const ATTR_RE = /^[a-zA-Z_:][-a-zA-Z0-9_:.]*$/;
const VIEWBOX_RE = /^-?[\d.]+(?:[ ,]+-?[\d.]+){3}$/;

export function esc(v) {
  return String(v === null || v === undefined ? "" : v)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

const safe = (s) => nunjucks.runtime.markSafe(s);

export function toJson(v) {
  return JSON.stringify(v);
}

export function iconSvg(v, cls = "") {
  if (!isPlainObject(v)) return safe("");
  const klass = ("hw-ico " + (cls || "")).trim();
  if (v.url) return safe(`<img class="${esc(klass)}" src="${esc(v.url)}" alt="">`);
  const inner = v.svg || "";
  if (!inner) return safe("");
  if (v.kind === "custom") {
    // An uploaded SVG: its own view box, its own fills where it sets them.
    const box = VIEWBOX_RE.test(String(v.viewBox || "")) ? String(v.viewBox) : "0 0 24 24";
    return safe(`<svg class="${esc(klass)}" viewBox="${box}" fill="currentColor" aria-hidden="true">${inner}</svg>`);
  }
  if (v.kind === "fill") {
    return safe(`<svg class="${esc(klass)}" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">${inner}</svg>`);
  }
  return safe(`<svg class="${esc(klass)}" viewBox="0 0 24 24" fill="none" stroke="currentColor" ` +
    `stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${inner}</svg>`);
}

export function elementClass(docId, elId) {
  return `hw-${docId}-${elId}`;
}

/* Defaults under props (twin of tree.merge): nested objects merge, anything
   else replaces; a responsive value ({"@base": ...}) counts as one value. */
const isRespValue = (v) => isPlainObject(v) && Object.keys(v).some((k) => k.startsWith("@"));
export function mergeTree(base, over) {
  const out = Object.assign({}, base || {});
  for (const [k, v] of Object.entries(over || {})) {
    const b = out[k];
    if (isPlainObject(v) && isPlainObject(b) && !isRespValue(v) && !isRespValue(b) && !("$dyn" in v) && !("$dyn" in b)) out[k] = mergeTree(b, v);
    else out[k] = v;
  }
  return out;
}

/* ———— Links ———— */
const obj = (v) => (isPlainObject(v) ? v : {});
const text = (v) => (v === null || v === undefined || typeof v === "object" || typeof v === "boolean" ? "" : fmt(v));

/* A link value in Breakdance's shape ({type: url | lightbox | contact |
   action, url, openInNewTab, nofollow, ref, lightbox, contact, action,
   html}), from either shape: Hyprweb's older {type: url | page | post |
   entry | anchor | email | phone | popup | close_popup, url, id, new_tab}
   too. Null for anything that isn't a link. Twin of render.py's. */
export function normalizeLink(v) {
  if (typeof v === "string") return v ? { type: "url", url: v } : null;
  if (!isPlainObject(v)) return null;
  const t = v.type || "url";
  const n = Object.assign({}, v, { type: t });
  if (v.new_tab) n.openInNewTab = true;
  if (t === "page" || t === "post" || t === "entry") Object.assign(n, { type: "url", ref: { kind: t, id: v.id } });
  else if (t === "anchor") n.type = "url";
  else if (t === "email") Object.assign(n, { type: "contact", contact: { type: "email", email: text(v.url).replace(/^mailto:/, "") } });
  else if (t === "phone") Object.assign(n, { type: "contact", contact: { type: "tel", phoneNumber: text(v.url) } });
  else if (t === "popup") Object.assign(n, { type: "action", action: { type: "popup", popupOptions: { popupId: v.id, popupAction: "open" } } });
  else if (t === "close_popup") Object.assign(n, { type: "action", action: { type: "popup", popupOptions: { popupAction: "close" } } });
  else if (!["url", "lightbox", "contact", "action"].includes(t)) return null;
  return n;
}

/* A Contact link's address: mailto, tel, sms or WhatsApp. */
export function contactHref(c) {
  const kind = c.type;
  const phone = text(c.phoneNumber).trim();
  if (kind === "email") {
    const email = text(c.email).trim().replace(/^mailto:/, "");
    if (!email) return "";
    const query = [["subject", "subject"], ["body", "message"]].filter(([, f]) => text(c[f])).map(([k, f]) => `${k}=${encodeURIComponent(text(c[f]))}`);
    return "mailto:" + email + (query.length ? "?" + query.join("&") : "");
  }
  if (kind === "tel" || kind === "sms") return phone ? `${kind}:` + phone.replace(/[^0-9+]/g, "") : "";
  if (kind === "whatsapp") {
    if (!phone) return "";
    const msg = text(c.message);
    return "https://api.whatsapp.com/send?phone=" + phone.replace(/[^0-9]/g, "") + (msg ? "&text=" + encodeURIComponent(msg) : "");
  }
  return "";
}

/* What a link adds to its <a> after the href: target, rel, its HTML id,
   what static/site/components/link_actions.js reads, and its own
   attributes. */
export function linkExtraAttrs(v) {
  const n = normalizeLink(v);
  if (!n || typeof v === "string") return "";
  const t = n.type;
  let out = "";
  const newTab = !!n.openInNewTab && (t === "url" || t === "contact");
  if (newTab) out += ' target="_blank"';
  const rel = [...(newTab ? ["noopener"] : []), ...(n.nofollow && t === "url" ? ["nofollow"] : [])];
  if (rel.length) out += ` rel="${rel.join(" ")}"`;
  const html = obj(n.html);
  if (text(html.id).trim()) out += ` id="${esc(text(html.id).trim())}"`;
  if (t === "lightbox") {
    const lb = obj(n.lightbox);
    out += ` data-type="lightbox" data-lightbox="${lb.type === "video" ? "video" : "image"}"`;
    if (lb.disableAutoplay) out += ' data-lightbox-autoplay="false"';
  } else if (t === "action") {
    const a = obj(n.action);
    out += ' data-type="action"';
    if (a.type === "slider") {
      const so = obj(a.sliderOptions);
      out += ` data-hw-slider="${esc(text(so.elementId))}"`;
      out += ` data-hw-slider-action="${esc(text(so.actionType) || "next")}"`;
      if (text(so.slideIndex)) out += ` data-hw-slide="${esc(text(so.slideIndex))}"`;
    }
  }
  if (Array.isArray(html.attributes)) {
    for (const a of html.attributes) {
      if (isPlainObject(a) && typeof a.name === "string" && ATTR_RE.test(a.name)) out += ` ${a.name}="${esc(text(a.value))}"`;
    }
  }
  return out;
}

export class Renderer {
  constructor({ definitions, templates, cssTemplates = {}, pages = [], dynamicKinds = {} }) {
    this.cssTpl = new CssTemplates(cssTemplates);
    this.defs = definitions;
    this.pages = new Map(pages.map((p) => [String(p.id), p.url]));
    this.dynamicKinds = dynamicKinds;
    const sources = templates;
    const loader = {
      getSource(name) {
        const type = name.replace(/\.html$/, "");
        if (!(type in sources)) throw new Error("No template for " + type);
        return { src: sources[type], path: name, noCache: false };
      },
    };
    this.env = new nunjucks.Environment([loader], { autoescape: true, trimBlocks: true, lstripBlocks: true });
    this.compiled = new Map();
    this.cssControlsCache = new Map();
    this.controlTypesCache = new Map();
  }

  template(type) {
    if (!this.compiled.has(type)) this.compiled.set(type, this.env.getTemplate(type + ".html", true));
    return this.compiled.get(type);
  }

  controls(type) {
    const d = this.defs[type];
    if (!d) return [];
    const out = [];
    const walk = (nodes) => {
      for (const n of nodes || []) {
        if (n.type === "section") walk(n.children);
        else out.push(n);
      }
    };
    for (const tab of ["content", "design", "settings"]) walk(d.tabs[tab]);
    return out;
  }

  cssControls(type) {
    if (!this.cssControlsCache.has(type)) this.cssControlsCache.set(type, this.controls(type).filter((c) => c.css));
    return this.cssControlsCache.get(type);
  }

  controlTypes(type) {
    if (!this.controlTypesCache.has(type)) {
      const m = {};
      for (const c of this.controls(type)) {
        m[c.path || c.key] = c.html ? "richtext" : c.type;
        const walkFields = (fields) => {
          for (const f of fields || []) {
            if (f.type === "section") walkFields(f.children);
            else m[`${c.path || c.key}[].${f.path || f.key}`] = f.html ? "richtext" : f.type;
          }
        };
        walkFields(c.fields);
      }
      this.controlTypesCache.set(type, m);
    }
    return this.controlTypesCache.get(type);
  }

  isV2(type) { const d = this.defs[type]; return !!(d && (d.v || 1) >= 2); }

  merged(type, props) {
    const d = this.defs[type] || { defaults: {} };
    props = this.withPreset(d, props || {});
    if ((d.v || 1) >= 2) return Object.assign({}, props);
    return Object.assign({}, d.defaults || {}, props);
  }

  /* A design preset the element uses, under its own design (twin of
     presets.apply). `this.presets` is set by the builder. */
  withPreset(d, props) {
    const meta = props.meta;
    const pid = isPlainObject(meta) && typeof meta.preset === "string" ? meta.preset : "";
    if (!pid) return props;
    const preset = (this.presets || []).find((p) => p.id === pid);
    if (!preset || preset.type !== d.type) return props;
    const design = isPlainObject(preset.design) ? preset.design : {};
    if ((d.v || 1) >= 2) return Object.assign({}, props, { design: mergeTree(design, isPlainObject(props.design) ? props.design : {}) });
    return Object.assign({}, design, props);
  }

  /* ———— Dynamic data ———— */
  dynValue(dyn, state, controlType) {
    return resolveDyn(dyn, (state && state.dynamic) || {}, controlType, { esc, safe, kinds: this.dynamicKinds });
  }

  /* A version 2 element's nested props, dynamic values resolved (twin of
     dynamic.resolve_tree). */
  resolveTree(v, types, state, prefix = "") {
    if (isPlainObject(v) && "$dyn" in v) {
      const base = prefix.endsWith("_hover") ? prefix.slice(0, -6) : prefix;
      return this.dynValue(v, state, types[prefix] || types[base] || "text");
    }
    if (isPlainObject(v)) {
      const out = {};
      const resp = Object.keys(v).some((k) => k.startsWith("@"));
      for (const [k, x] of Object.entries(v)) out[k] = this.resolveTree(x, types, state, resp ? prefix : (prefix ? `${prefix}.${k}` : k));
      return out;
    }
    if (Array.isArray(v)) {
      const itemPrefix = types[prefix] === "repeater" ? prefix + "[]" : prefix;
      return v.map((x) => this.resolveTree(x, types, state, itemPrefix));
    }
    return v;
  }

  resolveProps(type, props, state) {
    const types = this.controlTypes(type);
    if (this.isV2(type)) return this.resolveTree(props, types, state);
    const out = {};
    for (const [key, v] of Object.entries(props)) {
      if (key === "settings") { out.settings = this.resolveTree(v, types, state, "settings"); continue; }
      const ctype = types[key.split(":")[0]] || "text";
      if (isPlainObject(v) && "$dyn" in v) out[key] = this.dynValue(v, state, ctype);
      else if (isPlainObject(v) && isPlainObject(v.image) && "$dyn" in v.image) {
        out[key] = Object.assign({}, v, { image: this.dynValue(v.image, state, "image") });
      } else if (Array.isArray(v) && v.length && v.every((x) => isPlainObject(x))) {
        out[key] = v.map((item) => {
          const o = {};
          for (const [k, x] of Object.entries(item)) o[k] = isPlainObject(x) && "$dyn" in x ? this.dynValue(x, state, "text") : x;
          return o;
        });
      } else out[key] = v;
    }
    return out;
  }

  /* ———— Links (twin of render.py's LinkResolver) ———— */
  href(v) {
    if (typeof v === "string") return v;
    const n = normalizeLink(v);
    if (!n) return "";
    const t = n.type;
    if (t === "url") {
      const ref = obj(n.ref);
      if (["page", "post", "entry"].includes(ref.kind) && ref.id !== undefined && ref.id !== null && ref.id !== "") {
        if (ref.kind === "page") return this.pages.get(String(ref.id)) || text(n.url);
        return text(n.url) || "#";
      }
      return text(n.url);
    }
    if (t === "lightbox") {
      const lb = obj(n.lightbox);
      if (lb.type === "video") return isPlainObject(lb.video) ? text(lb.video.embedUrl || lb.video.url) : text(lb.video);
      return isPlainObject(lb.image) ? text(lb.image.url) : text(lb.image);
    }
    if (t === "contact") return contactHref(obj(n.contact));
    if (t === "action") {
      const a = obj(n.action);
      if (a.type === "popup") {
        const po = obj(a.popupOptions);
        const pid = text(po.popupId).trim();
        const act = po.popupAction || po.action || "open";
        if (act === "close") return "#hw-close-popup";
        if (!pid) return "#";
        return act === "toggle" ? `#hw-toggle-popup-${pid}` : `#hw-popup-${pid}`;
      }
      return "#";
    }
    return "";
  }

  helpers() {
    const self = this;
    return {
      link: (v) => self.href(v),
      link_attrs: (v) => {
        const href = self.href(v);
        if (!href) return safe("");
        return safe(` href="${esc(href)}"` + linkExtraAttrs(v));
      },
      icon: iconSvg,
      img: (v) => (isPlainObject(v) ? v.url || "" : v || ""),
      alt: (v) => (isPlainObject(v) ? v.alt || "" : ""),
      rich: (v) => safe(isPlainObject(v) || Array.isArray(v) ? "" : (v === null || v === undefined ? "" : String(v))),
      nl2br: (v) => safe(esc(v || "").replace(/\n/g, "<br>")),
      json: toJson,
    };
  }

  attrs(type, elId, docId, p, builder) {
    const obj = (v) => (isPlainObject(v) ? v : {});
    const str = (v) => (v === null || v === undefined || typeof v === "object" || typeof v === "boolean" ? "" : fmt(v));
    const settings = obj(p.settings);
    const adv = obj(settings.advanced);
    const anims = obj(settings.animations);
    return (extra = "") => {
      const classes = ["hw-" + type.replace(/_/g, "-"), elementClass(docId, elId)];
      // The site runtime's resets apply under this class only (hw.css).
      if (!type.startsWith("ts_")) classes.unshift("hw-el");
      classes.push(...String(extra || "").split(/\s+/).filter(Boolean));
      if (Array.isArray(adv.classes)) classes.push(...adv.classes.filter((c) => typeof c === "string" && CLASS_RE.test(c)));
      const parts = [`class="${esc(classes.join(" "))}"`];
      if (typeof adv.id === "string" && adv.id.trim()) parts.push(`id="${esc(adv.id.trim())}"`);
      if (builder) parts.push(`data-hw-id="${esc(elId)}"`);
      const entrance = obj(anims.entrance_animation);
      const kind = str(entrance.animation_type);
      if (kind) {
        parts.push(`data-hw-anim="${esc(kind)}"`);
        const advanced = obj(entrance.advanced);
        for (const [attr, v] of [["duration", entrance.duration], ["delay", entrance.delay], ["distance", advanced.distance],
          ["offset", advanced.offset], ["ease", advanced.ease], ["disable", advanced.disable_at]]) {
          if (str(v)) parts.push(`data-hw-anim-${attr}="${esc(str(v))}"`);
        }
        if (advanced.once) parts.push('data-hw-anim-once=""');
      }
      const scroll = obj(anims.scrolling_animation);
      if (scroll.enabled) parts.push(`data-hw-scroll="${esc(toJson(scroll))}"`);
      const sticky = obj(anims.sticky);
      if (str(sticky.position) && (sticky.relative_to === "viewport" || sticky.relative_to === "custom" || sticky.position === "center")) {
        parts.push(`data-hw-sticky="${esc(toJson(sticky))}"`);
      }
      const ix = obj(settings.interactions).interactions;
      if (Array.isArray(ix) && ix.length) parts.push(`data-hw-ix="${esc(toJson(ix))}"`);
      if (Array.isArray(adv.attributes)) {
        for (const a of adv.attributes) {
          if (isPlainObject(a) && typeof a.name === "string" && ATTR_RE.test(a.name)) parts.push(`${a.name}="${esc(str(a.value))}"`);
        }
      }
      return safe(parts.join(" "));
    };
  }

  /* ———— Rendering ———— */

  // state: {docId, builder, dynamic, ssr(node) -> html|null, sheet?}
  renderChildren(node, state) {
    const items = [];
    for (const child of node.children || []) {
      const html = this.renderElement(child, state);
      if (html === null) continue;
      const p = this.resolveProps(child.type, this.merged(child.type, child.props), state);
      items.push({ id: child.id, type: child.type, p, html: safe(html) });
    }
    return { html: items.map((i) => String(i.html)).join(""), items };
  }

  renderElement(node, state) {
    const type = node.type;
    const def = this.defs[type];
    if (!def) return `<!-- unknown element: ${esc(type)} -->`;
    if (def.ssr) {
      let html = state.ssr ? state.ssr(node) : "";
      // A TS Pro block drawn by the server with a marker in each child's
      // place (app/builder/ts_render.py): the children go in from here.
      if (html && def.container && html.indexOf("<!--tc:") !== -1) {
        const byId = {};
        for (const c of node.children || []) {
          if (c.type === "ts_cell") for (const g of c.children || []) byId[g.id] = g;
          else byId[c.id] = c;
        }
        html = html.replace(/<!--tc:([A-Za-z0-9_-]+)-->/g, (m, id) => (byId[id] ? this.renderElement(byId[id], state) || "" : ""));
      }
      return html;
    }
    const p = this.resolveProps(type, this.merged(type, node.props), state);
    const elId = node.id || "x";
    const cls = elementClass(state.docId, elId);
    const { html: children, items } = def.container ? this.renderChildren(node, state) : { html: "", items: [] };
    let html;
    try {
      html = this.template(type).render(Object.assign({
        p, el: { id: elId, type, cls }, children: safe(children), items,
        content: p.content || {}, design: p.design || {}, settings: p.settings || {},
        ctx: { builder: state.builder, doc: state.docId },
        attrs: this.attrs(type, elId, state.docId, p, state.builder),
      }, this.helpers()));
    } catch (err) {
      console.error("render", type, err);
      html = `<div class="hw-render-error" data-hw-id="${esc(elId)}">${esc(def.label)}: ${esc(err.message)}</div>`;
    }
    if (state.onStyle) state.onStyle(node, p, cls);
    return html.trim();
  }

  css(node, state, builder = true) {
    const p = this.resolveProps(node.type, this.merged(node.type, node.props), state);
    const sheet = new Sheet();
    const root = "." + elementClass(state.docId, node.id);
    if (this.isV2(node.type)) {
      if (this.cssTpl.has(node.type)) this.cssTpl.elementCss(node.type, p, root, sheet);
    } else elementCss(this.cssControls(node.type), p, root, sheet, builder);
    this.cssTpl.settingsCss(p, root, sheet, builder);
    return sheet.text();
  }
}
