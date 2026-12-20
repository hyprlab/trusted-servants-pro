/* The builder's state: the document, its tree, what is selected, the
   breakpoint being edited, undo history, and the global styles.

   Every change to the tree goes through a function here, which keeps the
   history, marks the document unsaved and tells the canvas what to redraw. */
import { at, effective, inherited, isEmpty, isPlainObject, isResponsive, IDS } from "./compiler.js";

const { reactive, markRaw } = window.Vue;

const BOOT = JSON.parse(document.getElementById("hb-boot").textContent);
const CSRF = document.querySelector('meta[name="csrf"]').content;

export const boot = BOOT;

export const state = reactive({
  doc: BOOT.document,
  tree: BOOT.document.tree,
  look: null,                 // a page's width, spacing and background (page-look.js)
  defs: {},
  categories: [],
  selectedId: null,
  hoverId: null,
  breakpoint: "base",
  customWidth: 0,
  panel: "add",
  tab: "content",
  openSections: {},
  structureOpen: true,
  dirty: false,
  saving: false,
  savedAt: BOOT.document.updated_at,
  error: "",
  styles: BOOT.styles,
  stylesDirty: false,
  preview: (BOOT.document.settings || {}).preview || "",
  dynamic: {},
  version: 0,                 // bumps whenever the tree changes
  history: [],
  historyIndex: -1,
  editingInline: null,
  contextMenu: null,
  modal: null,                // {type, ...} for pickers
  toasts: [],
  zoom: 1,
  hiddenInBuilder: {},
  collapsed: {},
  stateMode: "normal",        // normal | hover, for controls with a hover state
  query: "",
});

// The canvas registers itself here so the store can ask it to redraw.
export const hooks = { redraw: () => {}, redrawAll: () => {}, restyle: () => {}, select: () => {}, relook: () => {} };

/* ———— Index ———— */
let index = new Map();    // id -> {node, parent}

export function reindex() {
  index = new Map();
  const walk = (node, parent) => {
    index.set(node.id, { node, parent });
    for (const c of node.children || []) walk(c, node);
  };
  walk(state.tree, null);
}

export function find(id) {
  const e = index.get(id);
  return e ? e.node : null;
}

export function parentOf(id) {
  const e = index.get(id);
  return e ? e.parent : null;
}

export function ancestors(id) {
  const out = [];
  let p = parentOf(id);
  while (p && p.type !== "root") {
    out.unshift(p);
    p = parentOf(p.id);
  }
  return out;
}

export function selected() {
  return state.selectedId ? find(state.selectedId) : null;
}

export function def(type) {
  return state.defs[type];
}

/* ———— Ids ———— */
const ALPHA = "abcdefghijklmnopqrstuvwxyz";
const ALNUM = ALPHA + "0123456789";
export function newId() {
  let id;
  do {
    id = ALPHA[Math.floor(Math.random() * 26)];
    for (let i = 0; i < 5; i++) id += ALNUM[Math.floor(Math.random() * 36)];
  } while (index.has(id));
  return id;
}

export function clone(v) {
  return JSON.parse(JSON.stringify(v));
}

export function freshIds(node) {
  return { id: newId(), type: node.type, props: clone(node.props || {}), children: (node.children || []).map(freshIds) };
}

export function newElement(type) {
  const d = def(type);
  // Version 2 elements start from their defaults, as in Breakdance. An
  // entry of the Add panel may be another element set up a certain way
  // (TS Pro's two- and three-panel rows are containers): insert_as.
  const node = { id: newId(), type: (d && d.insert_as) || type, props: d && (d.v || 1) >= 2 ? clone(d.defaults || {}) : {}, children: [] };
  index.set(node.id, { node, parent: null });
  for (const child of (d && d.default_children) || []) {
    node.children.push(build(child));
  }
  return node;
}

function build(spec) {
  const sd = def(spec.type);
  const start = sd && (sd.v || 1) >= 2 && !spec.props ? clone(sd.defaults || {}) : clone(spec.props || {});
  const node = { id: newId(), type: spec.type, props: start, children: [] };
  index.set(node.id, { node, parent: null });
  const d = def(spec.type);
  const kids = spec.children && spec.children.length ? spec.children : ((d && d.default_children) || []);
  for (const c of kids) node.children.push(build(c));
  return node;
}

/* ———— History ———— */
const HISTORY_MAX = 120;
let lastPush = { key: "", time: 0 };

const snapshot = () => ({ tree: JSON.stringify(state.tree), look: JSON.stringify(state.look), selectedId: state.selectedId });

export function pushHistory(label, coalesceKey = "") {
  const now = Date.now();
  if (coalesceKey && lastPush.key === coalesceKey && now - lastPush.time < 900 && state.historyIndex === state.history.length - 1) {
    Object.assign(state.history[state.historyIndex], snapshot());
    lastPush.time = now;
    return;
  }
  lastPush = { key: coalesceKey, time: now };
  state.history.splice(state.historyIndex + 1);
  state.history.push(markRaw({ label, ...snapshot(), time: now }));
  if (state.history.length > HISTORY_MAX) state.history.shift();
  state.historyIndex = state.history.length - 1;
}

export function initHistory() {
  state.history = [];
  state.historyIndex = -1;
  pushHistory("Opened");
}

export function goHistory(i) {
  if (i < 0 || i >= state.history.length) return;
  state.historyIndex = i;
  const h = state.history[i];
  state.tree = JSON.parse(h.tree);
  if (h.look !== JSON.stringify(state.look)) {
    state.look = JSON.parse(h.look);
    hooks.relook();
  }
  reindex();
  if (state.selectedId && !find(state.selectedId)) state.selectedId = null;
  lastPush = { key: "", time: 0 };
  changed(null, true);
}

export function undo() { goHistory(state.historyIndex - 1); }
export function redo() { goHistory(state.historyIndex + 1); }

/* ———— Changes ———— */

// Elements whose template lays out their children itself (tabs, sliders):
// a change to a child redraws them.
function redrawTarget(id) {
  let target = id;
  let p = parentOf(target);
  while (p && p.type !== "root" && def(p.type) && def(p.type).uses_items) {
    target = p.id;
    p = parentOf(p.id);
  }
  return target;
}

export function changed(id, structural = false) {
  state.dirty = true;
  state.version++;
  if (structural || !id) hooks.redrawAll();
  else hooks.redraw(redrawTarget(id));
}

/* ———— Props ———— */

/* Values live at dotted paths: "design.button.style" in a version 2
   element's props, a bare key in an older one's. */
export function getPath(obj, path) {
  let cur = obj;
  for (const part of String(path).split(".")) {
    if (cur === null || typeof cur !== "object" || Array.isArray(cur)) return undefined;
    cur = cur[part];
  }
  return cur;
}

const isResp = (v) => v !== null && typeof v === "object" && !Array.isArray(v) && Object.keys(v).some((k) => k.startsWith("@"));

export function setPath(obj, path, value) {
  const parts = String(path).split(".");
  const chain = [obj];
  let cur = obj;
  for (const part of parts.slice(0, -1)) {
    let nxt = cur[part];
    if (nxt === null || typeof nxt !== "object" || Array.isArray(nxt) || isResp(nxt)) {
      if (isEmpty(value)) return;
      nxt = {};
      cur[part] = nxt;
    }
    cur = nxt;
    chain.push(cur);
  }
  const last = parts[parts.length - 1];
  if (isEmpty(value)) delete cur[last];
  else cur[last] = value;
  // Sections left empty go too.
  for (let i = chain.length - 1; i > 0; i--) {
    if (Object.keys(chain[i]).length) break;
    delete chain[i - 1][parts[i - 1]];
  }
}

const hoverOf = (path, hoverPath) => hoverPath || path + ":hover";

export function propValue(node, path, { bp = state.breakpoint, hover = false, responsive = false, hoverPath = "" } = {}) {
  const raw = getPath(node.props, hover ? hoverOf(path, hoverPath) : path);
  if (!responsive) return raw;
  return at(raw, bp);
}

export function propInherited(node, path, { bp = state.breakpoint, hover = false, hoverPath = "" } = {}) {
  const raw = getPath(node.props, hover ? hoverOf(path, hoverPath) : path);
  const d = def(node.type);
  const fromDefault = d && !hover && (d.v || 1) < 2 ? getPath(d.defaults, path) : undefined;
  const inh = inherited(raw, bp);
  if (!isEmpty(inh)) return inh;
  if (bp === "base" || !isResponsive(raw)) return isResponsive(fromDefault) ? at(fromDefault, "base") : fromDefault;
  return isResponsive(fromDefault) ? inherited(fromDefault, bp) : fromDefault;
}

/* Write a prop at the current breakpoint (responsive controls) or as a whole. */
export function writeProp(node, path, value, { bp = state.breakpoint, hover = false, responsive = false, label = "", silent = false, hoverPath = "" } = {}) {
  const k = hover ? hoverOf(path, hoverPath) : path;
  if (responsive) {
    let raw = getPath(node.props, k);
    if (bp === "base" && !isResponsive(raw)) {
      raw = value;
    } else {
      const r = isResponsive(raw) ? Object.assign({}, raw) : (isEmpty(raw) ? {} : { "@base": raw });
      if (isEmpty(value)) delete r["@" + bp];
      else r["@" + bp] = value;
      const keys = Object.keys(r).filter((x) => !isEmpty(r[x]));
      if (!keys.length) raw = undefined;
      else if (keys.length === 1 && keys[0] === "@base") raw = r["@base"];
      else {
        raw = {};
        for (const b of IDS) if (!isEmpty(r["@" + b])) raw["@" + b] = r["@" + b];
      }
    }
    value = raw;
  }
  setPath(node.props, k, value);
  if (!silent) {
    pushHistory(label || "Changed " + (def(node.type) ? def(node.type).label : node.type), `${node.id}:${k}:${bp}`);
    changed(node.id);
  }
}

export function resetProp(node, path, { bp = state.breakpoint, hover = false, responsive = false, hoverPath = "" } = {}) {
  writeProp(node, path, "", { bp, hover, responsive, hoverPath, label: "Reset" });
}

/* ———— Conditions on controls (builder/tree.py) ———— */

function loose(a, b) {
  if (a === b) return true;
  if (a === undefined || a === null) a = "";
  if (b === undefined || b === null) b = "";
  return String(a) === String(b);
}

export function condHolds(cond, get) {
  if (!cond) return true;
  if (Array.isArray(cond)) {
    return cond.some((group) => (Array.isArray(group) ? group : [group]).every((c) => condHolds(c, get)));
  }
  let v = get(cond.path || "");
  if (isResp(v)) v = effective(v, state.breakpoint);
  const want = cond.value;
  switch (cond.op) {
    case "equals": return loose(v, want) || (want === true && v === true);
    case "not_equals": return !loose(v, want);
    case "set": return !isEmpty(v) && v !== false;
    case "unset": return isEmpty(v) || v === false;
    case "in": return Array.isArray(want) && want.some((w) => loose(v, w));
    case "not_in": return !(Array.isArray(want) && want.some((w) => loose(v, w)));
    case "includes": return Array.isArray(v) && v.some((x) => loose(x, want));
    case "contains": return typeof v === "string" && typeof want === "string" && v.includes(want);
    default: return true;
  }
}

/* ———— Structure ———— */

export function canContain(parentType, childType) {
  if (parentType === "root") {
    // An element with parents named goes only in those ("root" among
    // them: at the top, as a mega menu's columns).
    const cd = def(childType);
    return !(cd && cd.parent && cd.parent.length && !cd.parent.includes("root"));
  }
  const pd = def(parentType);
  if (!pd || !pd.container) return false;
  if (pd.children && !pd.children.includes(childType)) return false;
  const cd = def(childType);
  if (cd && cd.parent && !cd.parent.includes(parentType)) return false;
  return true;
}

function isInside(id, ancestorId) {
  let p = find(id);
  while (p) {
    if (p.id === ancestorId) return true;
    p = parentOf(p.id);
  }
  return false;
}

export function insert(node, parentId, idx, label = "Added") {
  const parent = parentId ? find(parentId) : state.tree;
  if (!parent) return false;
  if (!canContain(parent.type, node.type)) return false;
  parent.children = parent.children || [];
  if (idx === undefined || idx === null || idx > parent.children.length) idx = parent.children.length;
  parent.children.splice(idx, 0, node);
  reindex();
  pushHistory(label + " " + (def(node.type) ? def(node.type).label : node.type));
  changed(parent.id === "root" ? null : parent.id, parent.id === "root");
  return true;
}

export function move(id, parentId, idx) {
  const node = find(id);
  const from = parentOf(id);
  const to = parentId ? find(parentId) : state.tree;
  if (!node || !from || !to || id === parentId || isInside(parentId, id)) return false;
  if (!canContain(to.type, node.type)) return false;
  const oldIdx = from.children.indexOf(node);
  from.children.splice(oldIdx, 1);
  if (from === to && oldIdx < idx) idx--;
  to.children.splice(Math.min(idx, to.children.length), 0, node);
  reindex();
  pushHistory("Moved " + (def(node.type) ? def(node.type).label : node.type));
  changed(null, true);
  return true;
}

export function remove(id) {
  const node = find(id);
  const parent = parentOf(id);
  if (!node || !parent) return;
  const i = parent.children.indexOf(node);
  parent.children.splice(i, 1);
  if (state.selectedId && (state.selectedId === id || !index.has(state.selectedId) || isInside(state.selectedId, id))) {
    state.selectedId = parent.type === "root" ? (parent.children[Math.min(i, parent.children.length - 1)] || {}).id || null : parent.id;
  }
  reindex();
  if (state.selectedId && !find(state.selectedId)) state.selectedId = null;
  pushHistory("Deleted " + (def(node.type) ? def(node.type).label : node.type));
  changed(null, true);
}

export function duplicate(id) {
  const node = find(id);
  const parent = parentOf(id);
  if (!node || !parent) return;
  const copy = freshIds(node);
  parent.children.splice(parent.children.indexOf(node) + 1, 0, copy);
  reindex();
  state.selectedId = copy.id;
  pushHistory("Duplicated " + (def(node.type) ? def(node.type).label : node.type));
  changed(null, true);
}

export function wrap(id, type = "div") {
  const node = find(id);
  const parent = parentOf(id);
  if (!node || !parent || !canContain(parent.type, type) || !canContain(type, node.type)) return;
  const wrapper = { id: newId(), type, props: {}, children: [node] };
  parent.children.splice(parent.children.indexOf(node), 1, wrapper);
  reindex();
  state.selectedId = wrapper.id;
  pushHistory("Wrapped in " + (def(type) ? def(type).label : type));
  changed(null, true);
}

export function moveBy(id, delta) {
  const parent = parentOf(id);
  const node = find(id);
  if (!parent || !node) return;
  const i = parent.children.indexOf(node);
  const j = i + delta;
  if (j < 0 || j >= parent.children.length) return;
  parent.children.splice(i, 1);
  parent.children.splice(j, 0, node);
  reindex();
  pushHistory("Moved " + (def(node.type) ? def(node.type).label : node.type));
  changed(null, true);
}

/* Where a new element goes when picked from the Add panel without dragging:
   inside the selected container, else after the selected element. */
export function insertionPoint(type) {
  const sel = selected();
  if (sel) {
    if (canContain(sel.type, type)) return { parentId: sel.id, idx: sel.children.length };
    let node = sel;
    while (node) {
      const p = parentOf(node.id);
      if (!p) break;
      if (canContain(p.type, type)) return { parentId: p.id === "root" ? null : p.id, idx: p.children.indexOf(node) + 1 };
      node = p;
    }
  }
  // Nothing selected: into the last section, if it takes this element.
  const last = state.tree.children[state.tree.children.length - 1];
  if (last && def(type) && !def(type).container && canContain(last.type, type)) {
    return { parentId: last.id, idx: last.children.length };
  }
  if (canContain("root", type)) return { parentId: null, idx: state.tree.children.length };
  // A heading on an empty page: give it a section to live in.
  return null;
}

export function addElement(type) {
  const node = newElement(type);
  const point = insertionPoint(type);
  if (point) {
    insert(node, point.parentId, point.idx);
  } else {
    const section = newElement("section");
    section.children.push(node);
    insert(section, null, state.tree.children.length);
  }
  state.selectedId = node.id;
  state.panel = "props";
  hooks.select(node.id);
  return node;
}

/* ———— Clipboard ———— */
const CLIP_KEY = "hw-builder-clipboard";

export function copy(id) {
  const node = find(id);
  if (!node) return;
  try {
    localStorage.setItem(CLIP_KEY, JSON.stringify(node));
    localStorage.removeItem("hw-builder-style");   // Paste style now takes this element's design
  } catch (_) { /* private mode */ }
  toast("Copied");
}

export function clipboard() {
  try { return JSON.parse(localStorage.getItem(CLIP_KEY) || "null"); } catch (_) { return null; }
}

export function paste(targetId, inside = false) {
  const data = clipboard();
  if (!data || !data.type) return toast("Nothing to paste", true);
  const node = freshIds(data);
  reindex();
  const target = targetId ? find(targetId) : null;
  let ok = false;
  if (target && inside && canContain(target.type, node.type)) ok = insert(node, target.id, target.children.length, "Pasted");
  else if (target) {
    const p = parentOf(target.id);
    ok = p && insert(node, p.id === "root" ? null : p.id, p.children.indexOf(target) + 1, "Pasted");
  }
  if (!ok) ok = insert(node, null, state.tree.children.length, "Pasted");
  if (ok) state.selectedId = node.id;
  else toast("That can't go here", true);
}

/* An element's design: what its Design tab holds. A version 2 element keeps
   it under props.design; an older one keeps it in flat props, under its
   Design tab's control keys (and their ":hover" twins). */
function flatDesignKeys(d) {
  const keys = new Set();
  const walk = (nodes) => {
    for (const n of nodes || []) {
      if (n.type === "section") walk(n.children);
      else if (n.path) { keys.add(n.path); if (n.hover_path) keys.add(n.hover_path); }
    }
  };
  walk(d.tabs.design);
  return keys;
}

export function designOf(node) {
  const d = node && def(node.type);
  if (!d) return {};
  if ((d.v || 1) >= 2) return clone(node.props.design || {});
  const keys = flatDesignKeys(d);
  const out = {};
  for (const [k, v] of Object.entries(node.props || {})) if (keys.has(k)) out[k] = clone(v);
  return out;
}

/* Replace an element's design (no history; the caller pushes it). For
   another type's design, only what this element has the controls for. */
export function setDesign(node, design, fromType = node.type) {
  const d = def(node.type);
  if (!d) return 0;
  design = clone(design || {});
  if ((d.v || 1) >= 2) {
    if (fromType !== node.type) {
      const own = new Set((d.tabs.design || []).filter((n) => n.type === "section").map((n) => n.key));
      for (const k of Object.keys(design)) if (!own.has(k)) delete design[k];
    }
    if (isEmpty(design)) delete node.props.design;
    else node.props.design = design;
    return Object.keys(design).length;
  }
  const keys = flatDesignKeys(d);
  for (const k of Object.keys(node.props)) if (keys.has(k)) delete node.props[k];
  let n = 0;
  for (const [k, v] of Object.entries(design)) if (keys.has(k)) { node.props[k] = v; n++; }
  return n;
}

const STYLE_KEY = "hw-builder-style";

/* Copy style: the element's design alone, for Paste style. */
export function copyStyle(id) {
  const node = find(id);
  if (!node) return;
  try { localStorage.setItem(STYLE_KEY, JSON.stringify({ type: node.type, design: designOf(node), time: Date.now() })); } catch (_) { /* private mode */ }
  toast("Style copied");
}

/* Paste style: the design last copied with Copy style, or else the design
   of the element last copied, onto this one. */
export function pasteStyle(targetId) {
  const target = find(targetId);
  if (!target) return;
  let src = null;
  try { src = JSON.parse(localStorage.getItem(STYLE_KEY) || "null"); } catch (_) { /* */ }
  const el = clipboard();
  if (!src && el && el.type) src = { type: el.type, design: designOf(el) };
  if (!src) return toast("Copy an element or its style first", true);
  const n = setDesign(target, src.design, src.type);
  pushHistory("Pasted style");
  changed(target.id);
  toast(n ? "Style pasted" : "Nothing to paste: the copied style has nothing this element uses");
}

/* ———— Server ———— */

export async function api(method, url, body) {
  const opts = { method, headers: { "X-CSRFToken": CSRF, Accept: "application/json" } };
  if (body !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  let resp;
  try { resp = await fetch(url, opts); } catch (_) { throw new Error("Can't reach the server."); }
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    const err = new Error(data.error || `The server answered ${resp.status}.`);
    err.status = resp.status;
    err.data = data;
    throw err;
  }
  return data;
}

/* TS Pro: the page's edit screen saves the content with the page's other
   settings (host.js); the builder asks it to. */
export function save({ action = "draft" } = {}) {
  window.dispatchEvent(new CustomEvent("hb:save", { detail: { action } }));
}

/* ———— Toasts ———— */
let toastId = 0;
export function toast(message, isError = false) {
  const t = { id: ++toastId, message, isError };
  state.toasts.push(t);
  setTimeout(() => {
    const i = state.toasts.indexOf(t);
    if (i !== -1) state.toasts.splice(i, 1);
  }, isError ? 5000 : 2200);
}

/* ———— The global settings, for controls ———— */
const NAMED_COLORS = [["brand", "brand", "Brand"], ["text", "text", "Text"], ["headings", "headings", "Headings"],
  ["links", "links", "Links"], ["links-hover", "links_hover", "Links hover"], ["background", "background", "Background"]];

/* The global colors a color control offers, each {id, name, value} used as
   var(--hw-color-<id>): Colors' named colors, then the palette's colors and
   gradients. A value naming another global color is followed to its own. */
export function globalPalette() {
  const c = (state.styles && state.styles.colors) || {};
  if (Array.isArray(c)) return c;
  const pal = c.palette || {};
  const list = [];
  for (const [id, key, name] of NAMED_COLORS) if (!isEmpty(c[key])) list.push({ id, name, value: c[key] });
  for (const x of [...(pal.colors || []), ...(pal.gradients || [])]) {
    if (x && x.id) list.push({ id: x.id, name: x.name || x.id, value: x.value || "" });
  }
  const byId = new Map(list.map((x) => [x.id, x]));
  const resolve = (v, depth = 0) => {
    const s = isPlainObject(v) ? v.value || "" : typeof v === "string" ? v.trim() : "";
    const m = /^var\(--hw-color-([a-z0-9-]+)\)$/.exec(s);
    const t = m && byId.get(m[1]);
    return t && depth < 6 ? resolve(t.value, depth + 1) : s;
  };
  return list.map((x) => Object.assign({}, x, { value: resolve(x.value) }));
}

/* The global typography presets, each {id, name, value}. */
export function typographyPresets() {
  const t = (state.styles && state.styles.typography) || {};
  if (Array.isArray(t.presets)) return t.presets;
  return ((t.global_typography || {}).typography_presets || []).filter((p) => p && p.preset && p.preset.id)
    .map((p) => ({ id: p.preset.id, name: p.preset.label || p.preset.id, value: p.custom || {} }));
}

export { isPlainObject, isEmpty };
