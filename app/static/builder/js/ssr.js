/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Elements the server draws, on the canvas.

   An element stays on the page as it was last drawn until the server
   answers, and then only what differs changes (patch.js), so typing in the
   panel shows in place. Only an element that was never drawn has a
   placeholder. */
import { elementClass } from "./render.js";
import { find, def, state, api } from "./store.js";
import { urls } from "./host.js";
import { patch } from "./patch.js";

const CACHE_MAX = 600;
// Changes made this close together go in one request, in milliseconds.
const GATHER = 60;
const READS_PAGE = /^ts_(heading|toc_sidebar)$/;

let cache = new Map(); // an element's content -> {html, css, fonts}
let drawn = new Map(); // an element's id -> the one of those it shows
const pending = new Set();
let timer = null;
let busy = false;
let canvas = null;

/* What the canvas lends: doc(), render(node, html), styleFor(id),
   loadFonts(names), afterDraw(element), redrawAll(). */
export function useCanvas(lent) {
  canvas = lent;
}

/* What a server-drawn element's HTML depends on: its own props and, for
   one that holds others, which children it has where (it draws a marker in
   each child's place, render.js puts them in). Headings and the wiki
   sidebar depend on every heading on the page. */
function shape(node) {
  return { t: node.type, p: node.props, c: (node.children || []).map((c) => (c.type === "ts_cell" ? shape(c) : c.id)) };
}

function onPage(test) {
  const out = [];
  const walk = (n) => { if (test(n)) out.push(n); (n.children || []).forEach(walk); };
  walk(state.tree);
  return out;
}

function keyOf(node) {
  const page = READS_PAGE.test(node.type) ? onPage((n) => n.type === "ts_heading").map((n) => n.props) : null;
  // Its id too: the server's HTML carries it, so two alike elements are
  // drawn each with its own.
  return JSON.stringify([node.id, shape(node), page]);
}

const onCanvas = (id) => canvas.doc().querySelector(`[data-hw-id="${id}"]`);

/* The element shows this one from now on. */
function wear(id, item) {
  drawn.set(id, item);
  const style = canvas.styleFor("ssr-" + id);
  if (style.textContent !== item.css) style.textContent = item.css;
}

function placeholder(node) {
  const d = def(node.type);
  // A container's children show inside it.
  const kids = d && d.container ? (node.children || []).flatMap((c) => (c.type === "ts_cell" ? c.children || [] : [c]))
    .map((c) => `<!--tc:${c.id}-->`).join("") : "";
  return `<div class="hw-ssr-pending hw-${node.type.replace(/_/g, "-")} ${elementClass(state.doc.id, node.id)}" data-hw-id="${node.id}"><span>${d ? d.label : node.type}…</span>${kids}</div>`;
}

/* An element's HTML now: the server's, else what it showed before. */
export function ssrHtml(node) {
  const hit = cache.get(keyOf(node));
  if (!hit) pending.add(node.id);
  const item = hit || drawn.get(node.id);
  if (!item) return placeholder(node);
  wear(node.id, item);
  return item.html;
}

/* Asks for what is waiting, if anything is. */
export function askServer() {
  if (pending.size && !timer) timer = setTimeout(run, GATHER);
}

/* A change to an element's own content. False when the canvas has to draw
   it: it isn't there yet, or it holds other elements. */
function updateOne(node) {
  const d = def(node.type);
  const last = drawn.get(node.id);
  if (!d || !d.ssr || d.container || !last || !onCanvas(node.id)) return false;
  const hit = cache.get(keyOf(node));
  if (hit) show(node, last, hit);
  else pending.add(node.id);
  return true;
}

export function updateInPlace(node) {
  // The wiki sidebar lists the page's headings: they are drawn together.
  const nodes = READS_PAGE.test(node.type) ? onPage((n) => READS_PAGE.test(n.type)) : [node];
  const done = nodes.every(updateOne);
  askServer();
  return done;
}

function show(node, last, item) {
  wear(node.id, item);
  if (item.fonts) canvas.loadFonts(item.fonts);
  const el = onCanvas(node.id);
  if (!el) { canvas.redrawAll(); return; }
  const html = canvas.render(node, item.html);
  if (last && !el.classList.contains("hw-ssr-pending") && patch(el, canvas.render(node, last.html), html)) return;
  const fresh = document.createElement("template");
  fresh.innerHTML = html;
  el.replaceWith(fresh.content);
  canvas.afterDraw(onCanvas(node.id));
}

function keep(key, item) {
  cache.set(key, item);
  if (cache.size > CACHE_MAX) cache.delete(cache.keys().next().value);
}

async function fetchItems(ids) {
  try {
    return (await api("POST", urls.ssr, { tree: state.tree, ids })).items || {};
  } catch (err) {
    console.error(err);
    return null;
  }
}

/* Every element waiting for the server, in one request with the whole
   content (the server draws each in the page's context). One request at a
   time: what changes during it goes in the next. */
async function run() {
  timer = null;
  if (busy) return;
  const nodes = [...pending].map(find).filter(Boolean);
  pending.clear();
  if (!nodes.length) return;
  busy = true;
  const keys = nodes.map(keyOf);
  const from = cache;
  const items = await fetchItems(nodes.map((n) => n.id));
  busy = false;
  if (items && from === cache) take(nodes.map((n) => n.id), keys, items);
  askServer();
  // What failed is asked for again with the next change.
  if (!items) nodes.forEach((n) => pending.add(n.id));
}

function take(ids, keys, items) {
  const before = new Map(ids.map((id) => [id, drawn.get(id)]));
  ids.forEach((id, i) => { if (items[id]) keep(keys[i], items[id]); });
  // Outermost first: an element's children are drawn inside it.
  for (const id of ids) {
    const node = find(id);
    if (node && items[id]) show(node, before.get(id), items[id]);
  }
}

export function clearSsr() {
  cache = new Map();
  drawn = new Map();
}
