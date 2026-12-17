/* The canvas: the frame the document is drawn in, and everything done with
   the pointer there: hovering, selecting, dragging, dropping and typing
   text in place.

   The frame is a real page of the site (its styles, its runtime). The
   builder renders each element into it and keeps one <style> per element, so
   a change redraws only what changed. Outlines, labels and the drop line are
   drawn in a layer of their own (#hw-ui) over the page. */
import { elementClass, Renderer } from "./render.js";
import { icons } from "./controls.js";
import { find, parentOf, def, state, hooks, canContain, insert, move, newElement, api, writeProp, getPath,
  pushHistory, changed, ancestors, toast } from "./store.js";
import { urls } from "./host.js";

/* TS Pro: every element at the top of a page sits in a section of its own,
   as each block at the top always did (app/builder/ts_render.py). The
   header, the footer and a mega menu draw theirs as they are. */
const FLAVOR = (window.HB_FLAVOR || "page");
function topLevel(node, html) {
  if (!html || node.type === "ts_section" || (FLAVOR !== "page" && FLAVOR !== "popup")) return html;
  return FLAVOR === "popup"
    ? `<section class="block-section" id="sec-">${html}</section>`
    : `<section class="fe-pp-section">${html}</section>`;
}

let frame = null;
let doc = null;
let win = null;
let renderer = null;
let ui = null;
let ssrCache = new Map();
let ssrPending = new Set();
let ssrTimer = null;
let rafId = 0;

export function setRenderer(r) {
  renderer = r;
}

export function getRenderer() {
  return renderer;
}

export function frameDoc() {
  return doc;
}

export function attach(iframe) {
  frame = iframe;
  return new Promise((resolve) => {
    const ready = () => {
      doc = frame.contentDocument;
      win = frame.contentWindow;
      ui = doc.getElementById("hw-ui");
      buildUi();
      bindEvents();
      hooks.redraw = redraw;
      hooks.redrawAll = redrawAll;
      hooks.select = (id) => scrollIntoView(id);
      redrawAll();
      loop();
      resolve();
    };
    if (frame.contentDocument && frame.contentDocument.readyState === "complete" &&
        frame.contentDocument.getElementById("hw-canvas-root")) ready();
    else frame.addEventListener("load", ready, { once: true });
  });
}

function rstate() {
  return {
    docId: state.doc.id, builder: true, dynamic: state.dynamic,
    ssr: (node) => ssrHtml(node),
  };
}

/* ———— Drawing ———— */

function styleFor(id) {
  let el = doc.getElementById("hw-css-" + id);
  if (!el) {
    el = doc.createElement("style");
    el.id = "hw-css-" + id;
    doc.head.appendChild(el);
  }
  return el;
}

function restyleTree(node) {
  if (!node || node.type === "root") return;
  const d = def(node.type);
  if (d && !d.ssr) styleFor(node.id).textContent = renderer.css(node, rstate(), true);
  for (const c of node.children || []) restyleTree(c);
}

export function redrawAll() {
  if (!doc) return;
  const root = doc.getElementById("hw-canvas-root");
  const st = rstate();
  const html = (state.tree.children || []).map((c) => topLevel(c, renderer.renderElement(c, st))).join("");
  // Styles of elements no longer in the tree go.
  const keep = new Set();
  const walk = (n) => { keep.add(n.id); (n.children || []).forEach(walk); };
  walk(state.tree);
  doc.querySelectorAll('style[id^="hw-css-"]').forEach((s) => {
    const id = s.id.slice(7).replace(/^ssr-/, "");
    if (!keep.has(id)) s.remove();
  });
  for (const c of state.tree.children || []) restyleTree(c);
  root.innerHTML = html;
  root.classList.toggle("is-empty", !(state.tree.children || []).length);
  afterDraw(root);
}

export function redraw(id) {
  if (!doc) return;
  let node = find(id);
  if (!node) return redrawAll();
  // A grid column is drawn by the container it is in.
  while (node && node.type === "ts_cell") node = parentOf(node.id);
  if (!node || node.type === "root") return redrawAll();
  id = node.id;
  // TS Pro blocks that read the whole page (the wiki sidebar lists its
  // headings) are drawn again with it.
  if (/^ts_(heading|toc_sidebar)$/.test(node.type)) return redrawAll();
  const el = doc.querySelector(`[data-hw-id="${id}"]`);
  if (!el) return redrawAll();
  const html = renderer.renderElement(node, rstate());
  restyleTree(node);
  const tmp = doc.createElement("template");
  tmp.innerHTML = html;
  const fresh = tmp.content.firstElementChild;
  if (!fresh) return redrawAll();
  el.replaceWith(tmp.content);
  afterDraw(doc.querySelector(`[data-hw-id="${id}"]`));
}

function runScripts(rootEl) {
  if (!rootEl || !rootEl.querySelectorAll) return;
  rootEl.querySelectorAll("script").forEach((old) => {
    if (old.dataset.hbRan) return;
    const s = doc.createElement("script");
    for (const a of old.attributes) s.setAttribute(a.name, a.value);
    s.dataset.hbRan = "1";
    if (!old.src) s.textContent = old.textContent;
    old.replaceWith(s);
  });
  if (win && win.tspBuilderCanvasRefresh) { try { win.tspBuilderCanvasRefresh(rootEl); } catch (err) { console.error(err); } }
}

function afterDraw(rootEl) {
  if (!rootEl) return;
  runScripts(rootEl);
  // Builder-only visibility toggles from the structure panel.
  for (const id of Object.keys(state.hiddenInBuilder)) {
    const el = doc.querySelector(`[data-hw-id="${id}"]`);
    if (el && state.hiddenInBuilder[id]) el.classList.add("hw-builder-hidden");
  }
  doc.querySelectorAll(".hw-ssr-pending").forEach((el) => scheduleSsr(el.getAttribute("data-hw-id")));
  if (win && win.HW && win.HW.init) {
    try { win.HW.init(rootEl === doc.getElementById("hw-canvas-root") ? rootEl : rootEl); } catch (err) { console.error(err); }
  }
}

export function setGlobalCss(css, fontsUrl) {
  if (!doc) return;
  doc.getElementById("hw-global-css").textContent = css;
  const link = doc.getElementById("hw-fonts");
  if (link && fontsUrl !== undefined && link.getAttribute("href") !== fontsUrl) {
    if (fontsUrl) link.setAttribute("href", fontsUrl);
  }
}

export function loadFonts(families) {
  // Fonts an element picks that the global stylesheet doesn't load yet.
  if (!doc || !families.length) return;
  const known = window.HB_FONTS || {};
  for (const fam of families) {
    const info = known[fam];
    if (!info || doc.querySelector(`link[data-font="${CSS.escape(fam)}"]`)) continue;
    const link = doc.createElement("link");
    link.rel = "stylesheet";
    link.dataset.font = fam;
    const w = (info.w && info.w.length ? info.w : [400]).join(";");
    link.href = `https://fonts.googleapis.com/css2?family=${encodeURIComponent(fam).replace(/%20/g, "+")}:wght@${w}&display=swap`;
    doc.head.appendChild(link);
  }
}

/* ———— Elements the server renders ———— */

/* What a server-drawn element's HTML depends on: its own props and, for
   one that holds others, which children it has where (it draws a marker in
   each child's place, render.js puts them in). Headings and the wiki
   sidebar depend on every heading on the page. */
function shape(node) {
  return { t: node.type, p: node.props, c: (node.children || []).map((c) => (c.type === "ts_cell" ? shape(c) : c.id)) };
}
function headings() {
  const out = [];
  const walk = (n) => { if (n.type === "ts_heading") out.push(n.props); (n.children || []).forEach(walk); };
  walk(state.tree);
  return out;
}
function ssrKey(node) {
  const ctxPart = /^ts_(heading|toc_sidebar)$/.test(node.type) ? headings() : null;
  // Its id too: the server's HTML carries it, so two alike elements are
  // drawn each with its own.
  return JSON.stringify([node.id, shape(node), ctxPart]);
}

function ssrHtml(node) {
  const key = ssrKey(node);
  if (ssrCache.has(key)) {
    const style = styleFor("ssr-" + node.id);
    if (style.textContent !== ssrCache.get(key).css) style.textContent = ssrCache.get(key).css;
    return ssrCache.get(key).html;
  }
  ssrPending.add(node.id);
  const d = def(node.type);
  // While it loads, a container's children show inside the placeholder.
  const kids = d && d.container ? (node.children || []).flatMap((c) => (c.type === "ts_cell" ? c.children || [] : [c]))
    .map((c) => `<!--tc:${c.id}-->`).join("") : "";
  return `<div class="hw-ssr-pending hw-${node.type.replace(/_/g, "-")} ${elementClass(state.doc.id, node.id)}" data-hw-id="${node.id}"><span>${d ? d.label : node.type}…</span>${kids}</div>`;
}

function scheduleSsr(id) {
  if (id) ssrPending.add(id);
  clearTimeout(ssrTimer);
  ssrTimer = setTimeout(runSsr, 120);
}

/* Every element waiting for the server, in one request with the whole
   content (the server draws each in the page's context). */
async function runSsr() {
  const ids = [...ssrPending].filter((id) => find(id));
  ssrPending.clear();
  if (!ids.length) return;
  const keys = Object.fromEntries(ids.map((id) => [id, ssrKey(find(id))]));
  let data;
  try {
    data = await api("POST", urls.ssr, { tree: state.tree, ids });
  } catch (err) {
    console.error(err);
    return;
  }
  for (const id of ids) {
    const item = data.items && data.items[id];
    if (!item) continue;
    ssrCache.set(keys[id], item);
    if (ssrCache.size > 600) ssrCache.delete(ssrCache.keys().next().value);
  }
  // Drawn again from the top, outermost first: an element's children
  // are drawn inside it.
  for (const id of ids) {
    const node = find(id);
    if (!node || !ssrCache.has(ssrKey(node)) || ssrKey(node) !== keys[id]) continue;
    const item = ssrCache.get(keys[id]);
    styleFor("ssr-" + id).textContent = item.css;
    if (item.fonts) loadFonts(item.fonts);
    const el = doc.querySelector(`[data-hw-id="${id}"].hw-ssr-pending`);
    if (!el) continue;
    const html = renderer.renderElement(node, rstate());
    const tmp = doc.createElement("template");
    tmp.innerHTML = html;
    el.replaceWith(tmp.content);
    afterDraw(doc.querySelector(`[data-hw-id="${id}"]`));
  }
}

export function clearSsr() {
  ssrCache = new Map();
}

/* ———— The UI layer ———— */
let hoverBox, hoverLabel, selBox, selBar, dropLine, dropBox;

// A Lucide icon for the toolbar (the builder has loaded them by now).
function uiIcon(name) {
  const i = icons.lucide && icons.lucide[name];
  return `<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${i ? i.s : ""}</svg>`;
}

/* The selected element's toolbar, as Breakdance's: drag it by its name,
   select its parent, duplicate it, delete it. */
function buildUi() {
  ui.innerHTML = `
    <div class="hwb-box hwb-hover"><span class="hwb-label"></span></div>
    <div class="hwb-box hwb-selected">
      <div class="hwb-bar">
        <button data-act="drag" class="hwb-drag" title="Drag to move">${uiIcon("move")}<span class="hwb-name" draggable="false"></span></button>
        <button data-act="parent" title="Select the parent (Escape)">${uiIcon("chevron-up")}</button>
        <button data-act="duplicate" title="Duplicate (Ctrl D)">${uiIcon("copy")}</button>
        <button data-act="delete" title="Delete (Delete)">${uiIcon("trash-2")}</button>
      </div>
    </div>
    <div class="hwb-drop-line"></div>
    <div class="hwb-drop-box"></div>`;
  hoverBox = ui.querySelector(".hwb-hover");
  hoverLabel = hoverBox.querySelector(".hwb-label");
  selBox = ui.querySelector(".hwb-selected");
  selBar = selBox.querySelector(".hwb-bar");
  dropLine = ui.querySelector(".hwb-drop-line");
  dropBox = ui.querySelector(".hwb-drop-box");
  selBar.addEventListener("pointerdown", (e) => {
    const btn = e.target.closest("button");
    if (!btn) return;
    e.preventDefault();
    e.stopPropagation();
    // The bar moves with what the action selects before the button comes
    // up, so the click that ends this press lands on whatever is under it.
    swallowClick = true;
    const act = btn.dataset.act;
    if (act === "drag") return startDrag(e, { kind: "move", id: state.selectedId }, true);
    window.dispatchEvent(new CustomEvent("hb:action", { detail: { act, id: state.selectedId } }));
  });
}

function rectOf(id) {
  const el = doc.querySelector(`[data-hw-id="${id}"]`);
  if (!el) return null;
  let r = el.getBoundingClientRect();
  if (r.width === 0 && r.height === 0 && el.firstElementChild) r = el.firstElementChild.getBoundingClientRect();
  return r;
}

function place(box, r) {
  box.style.display = r ? "block" : "none";
  if (!r) return;
  box.style.transform = `translate(${r.left}px, ${r.top}px)`;
  box.style.width = r.width + "px";
  box.style.height = r.height + "px";
}

function loop() {
  cancelAnimationFrame(rafId);
  let lastZoom = 0;
  const tick = () => {
    if (doc && state.zoom !== lastZoom) {
      // Labels and the toolbar keep their size however the canvas is scaled.
      lastZoom = state.zoom;
      doc.documentElement.style.setProperty("--hwb-z", String(1 / (state.zoom || 1)));
    }
    if (doc) {
      const hr = state.hoverId && state.hoverId !== state.selectedId && !dragging ? rectOf(state.hoverId) : null;
      place(hoverBox, hr);
      if (hr) {
        const n = find(state.hoverId);
        hoverLabel.textContent = n ? labelOf(n) : "";
      }
      const sr = state.selectedId && !state.editingInline ? rectOf(state.selectedId) : null;
      place(selBox, sr);
      if (sr) {
        const n = find(state.selectedId);
        selBox.querySelector(".hwb-name").textContent = n ? labelOf(n) : "";
        selBox.classList.toggle("is-low", sr.top < 26);
      }
    }
    rafId = requestAnimationFrame(tick);
  };
  rafId = requestAnimationFrame(tick);
}

export function labelOf(n) {
  if (n.props && n.props._label) return n.props._label;
  // A TS Pro container's own name (its Name field), as Structure showed it:
  // a Div in its Site style (app/builder/merged.py) keeps it there.
  const ct = n.props && n.props.content;
  const c = ct && (n.type === "ts_container" ? ct.container : n.type === "div" ? ct.ts_container : null);
  if (c && typeof c.label === "string" && c.label.trim()) return c.label.trim();
  const d = def(n.type);
  // An element named by one of its choices (a footer group by its layout)
  // or by its text (a mega menu's link).
  if (d && d.label_from) {
    const { key: k, group: gk = "site", labels, text } = d.label_from;
    const g = (ct && ct[gk]) || {};
    const v = g[k] !== undefined ? g[k] : d.defaults?.content?.[gk]?.[k];
    if (labels && labels[v]) return labels[v];
    if (text && typeof v === "string" && v.trim()) return v.trim();
  }
  return d ? d.label : n.type;
}

function idFrom(target) {
  let el = target && target.closest ? target.closest("[data-hw-id]") : null;
  while (el) {
    const id = el.getAttribute("data-hw-id");
    if (find(id)) return id;
    el = el.parentElement ? el.parentElement.closest("[data-hw-id]") : null;
  }
  return null;
}

export function scrollIntoView(id) {
  if (!doc) return;
  const el = doc.querySelector(`[data-hw-id="${id}"]`);
  if (!el) return;
  const r = el.getBoundingClientRect();
  if (r.top < 0 || r.bottom > win.innerHeight) el.scrollIntoView({ block: "nearest", behavior: "smooth" });
}

/* ———— Events ———— */

let swallowClick = false;

function bindEvents() {
  doc.addEventListener("pointerdown", (e) => { if (!e.target.closest("#hw-ui")) swallowClick = false; }, true);
  doc.addEventListener("mouseover", (e) => {
    if (state.editingInline) return;
    state.hoverId = idFrom(e.target);
  });
  doc.addEventListener("mouseleave", () => { state.hoverId = null; });
  doc.addEventListener("click", (e) => {
    if (swallowClick) { swallowClick = false; e.preventDefault(); return; }
    if (e.target.closest("#hw-ui")) return;
    if (state.editingInline && e.target.closest("[contenteditable]")) return;
    e.preventDefault();
    if (state.editingInline) endInline();
    const id = idFrom(e.target);
    state.selectedId = id;
    if (id) {
      state.panel = "props";
    }
    state.contextMenu = null;
  }, true);
  doc.addEventListener("dblclick", (e) => {
    const id = idFrom(e.target);
    if (id) startInline(id, e.target);
  });
  doc.addEventListener("contextmenu", (e) => {
    const id = idFrom(e.target);
    if (!id) return;
    e.preventDefault();
    state.selectedId = id;
    const fr = frame.getBoundingClientRect();
    const z = state.zoom || 1;
    state.contextMenu = { id, x: fr.left + e.clientX * z, y: fr.top + e.clientY * z };
  });
  doc.addEventListener("submit", (e) => e.preventDefault(), true);
  doc.addEventListener("keydown", (e) => {
    if (state.editingInline) {
      if (e.key === "Escape") { e.preventDefault(); endInline(); }
      return;
    }
    window.dispatchEvent(new KeyboardEvent("keydown", {
      key: e.key, code: e.code, ctrlKey: e.ctrlKey, metaKey: e.metaKey, shiftKey: e.shiftKey, altKey: e.altKey,
    }));
    if ((e.ctrlKey || e.metaKey) && ["s", "z", "y", "c", "v", "d"].includes(e.key.toLowerCase())) e.preventDefault();
    if ((e.ctrlKey || e.metaKey) && e.shiftKey && ["h", "l"].includes(e.key.toLowerCase())) e.preventDefault();
    if (e.key === "F2") e.preventDefault();
  });
  doc.addEventListener("pointerdown", (e) => {
    // Alt-drag (or a press held on the selected element) moves it.
    const id = idFrom(e.target);
    if (!id || state.editingInline) return;
    if (e.altKey) {
      e.preventDefault();
      startDrag(e, { kind: "move", id }, true);
    }
  });
}

/* ———— Typing in place ———— */
const INLINE_TAGS = new Set(["B", "STRONG", "I", "EM", "U", "S", "A", "BR", "SPAN", "SUB", "SUP", "CODE", "MARK", "SMALL"]);
const RICH_TAGS = new Set([...INLINE_TAGS, "P", "H1", "H2", "H3", "H4", "H5", "H6", "UL", "OL", "LI", "BLOCKQUOTE", "PRE", "HR", "DIV", "FIGURE", "IMG", "FIGCAPTION", "TABLE", "THEAD", "TBODY", "TR", "TD", "TH"]);
const KEEP_ATTRS = { A: ["href", "target", "rel", "title"], IMG: ["src", "alt", "width", "height"], SPAN: ["class"], TD: ["colspan", "rowspan"], TH: ["colspan", "rowspan"] };

export function cleanHtml(html, rich) {
  const tpl = document.createElement("template");
  tpl.innerHTML = html;
  const allowed = rich ? RICH_TAGS : INLINE_TAGS;
  const walk = (node) => {
    for (const child of [...node.childNodes]) {
      if (child.nodeType === 1) {
        walk(child);
        if (!allowed.has(child.tagName)) {
          child.replaceWith(...child.childNodes);
          continue;
        }
        for (const attr of [...child.attributes]) {
          const keep = KEEP_ATTRS[child.tagName] || [];
          if (!keep.includes(attr.name) || (attr.name === "href" && /^\s*javascript:/i.test(attr.value))) child.removeAttribute(attr.name);
        }
      } else if (child.nodeType !== 3) child.remove();
    }
  };
  walk(tpl.content);
  return tpl.innerHTML.replace(/<br>$/, "");
}

let inline = null;

function startInline(id, target) {
  const node = find(id);
  const d = node && def(node.type);
  if (!d || !d.inline) return;
  const root = doc.querySelector(`[data-hw-id="${id}"]`);
  if (!root) return;
  let el = d.inline.selector ? root.querySelector(d.inline.selector) : root;
  if (!d.inline.selector && root.firstElementChild && root.firstElementChild.tagName === "A" && root.children.length === 1) el = root.firstElementChild;
  if (!el) return;
  const mode = d.inline.mode;
  el.setAttribute("contenteditable", mode === "plain" ? "plaintext-only" : "true");
  el.classList.add("hwb-editing");
  el.focus();
  const sel = win.getSelection();
  if (target && el.contains(target) && doc.caretRangeFromPoint) {
    // Leave the caret where the double-click put the selection.
  } else {
    const range = doc.createRange();
    range.selectNodeContents(el);
    sel.removeAllRanges();
    sel.addRange(range);
  }
  inline = { id, el, key: d.inline.key, mode, before: getPath(node.props, d.inline.key) };
  state.editingInline = id;
  const onInput = () => {
    const value = mode === "plain" ? el.innerText.replace(/\n+$/, "") : cleanHtml(el.innerHTML, mode === "rich");
    writeProp(node, inline.key, value, { silent: true });
    state.dirty = true;
    state.version++;
  };
  el.addEventListener("input", onInput);
  el.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && mode !== "rich" && !e.shiftKey) { e.preventDefault(); endInline(); }
  });
  el.addEventListener("paste", (e) => {
    e.preventDefault();
    const text = (e.clipboardData || window.clipboardData).getData("text/plain");
    doc.execCommand("insertText", false, text);
  });
  inline.onInput = onInput;
  window.dispatchEvent(new CustomEvent("hb:inline", { detail: { editing: true, mode } }));
}

export function inlineCommand(cmd, value) {
  if (!inline) return;
  inline.el.focus();
  doc.execCommand(cmd, false, value || null);
  inline.onInput();
}

export function endInline() {
  if (!inline) return;
  const { id, el, key, before } = inline;
  el.removeAttribute("contenteditable");
  el.classList.remove("hwb-editing");
  el.removeEventListener("input", inline.onInput);
  const node = find(id);
  inline = null;
  state.editingInline = null;
  window.dispatchEvent(new CustomEvent("hb:inline", { detail: { editing: false } }));
  if (node && getPath(node.props, key) !== before) {
    pushHistory("Edited text", "");
    changed(id);
  }
}

/* ———— Drag and drop ———— */
let dragging = null;
let ghost = null;

/* source: {kind: "new", type} | {kind: "move", id} |
   {kind: "library", type, label, load}: a design library item, whose
   elements load() resolves with fresh ids when it is dropped. */
export function startDrag(e, source, immediate = false) {
  let started = false;
  const toParent = (ev) => {
    if (ev.view === win) {
      const fr = frame.getBoundingClientRect();
      const z = state.zoom || 1;
      return { x: fr.left + ev.clientX * z, y: fr.top + ev.clientY * z };
    }
    return { x: ev.clientX, y: ev.clientY };
  };
  const start = toParent(e);
  const begin = () => {
    started = true;
    dragging = { source, drop: null };
    ghost = document.createElement("div");
    ghost.className = "hb-ghost";
    ghost.textContent = source.kind === "new" ? (def(source.type) || {}).label : source.kind === "move" ? labelOf(find(source.id)) : source.label;
    document.body.appendChild(ghost);
    document.body.classList.add("is-dragging");
    frame.style.pointerEvents = "none";
  };
  const onMove = (ev) => {
    const p = toParent(ev);
    if (!started) {
      if (Math.hypot(p.x - start.x, p.y - start.y) < 5) return;
      begin();
    }
    ghost.style.transform = `translate(${p.x + 12}px, ${p.y + 12}px)`;
    const fr = frame.getBoundingClientRect();
    const inFrame = p.x >= fr.left && p.x <= fr.right && p.y >= fr.top && p.y <= fr.bottom;
    const z = state.zoom || 1;
    dragging.drop = inFrame ? computeDrop((p.x - fr.left) / z, (p.y - fr.top) / z, source) : null;
    if (!inFrame) {
      const treeDrop = window.HB_TREE_DROP ? window.HB_TREE_DROP(p.x, p.y, source) : null;
      dragging.drop = treeDrop;
    } else if (window.HB_TREE_DROP) window.HB_TREE_DROP(null);
    showDrop(inFrame ? dragging.drop : null);
    autoscroll(inFrame ? (p.y - fr.top) / z : null, fr.height / z);
  };
  const onUp = () => {
    cleanup();
    if (!started) return;
    const drop = dragging && dragging.drop;
    dragging = null;
    if (drop) applyDrop(drop, source);
  };
  const cleanup = () => {
    window.removeEventListener("pointermove", onMove, true);
    window.removeEventListener("pointerup", onUp, true);
    if (win) {
      win.removeEventListener("pointermove", onMove, true);
      win.removeEventListener("pointerup", onUp, true);
    }
    if (ghost) ghost.remove();
    ghost = null;
    document.body.classList.remove("is-dragging");
    if (frame) frame.style.pointerEvents = "";
    showDrop(null);
    if (window.HB_TREE_DROP) window.HB_TREE_DROP(null);
    stopAutoscroll();
  };
  window.addEventListener("pointermove", onMove, true);
  window.addEventListener("pointerup", onUp, true);
  if (win) {
    win.addEventListener("pointermove", onMove, true);
    win.addEventListener("pointerup", onUp, true);
  }
  if (immediate) begin();
}

let scrollTimer = null;
let scrollSpeed = 0;
function autoscroll(y, h) {
  scrollSpeed = y === null ? 0 : y < 50 ? -14 : y > h - 50 ? 14 : 0;
  if (scrollSpeed && !scrollTimer) {
    scrollTimer = setInterval(() => { if (win) win.scrollBy(0, scrollSpeed); }, 16);
  } else if (!scrollSpeed) stopAutoscroll();
}
function stopAutoscroll() {
  clearInterval(scrollTimer);
  scrollTimer = null;
}

export function draggedType(source) {
  if (source.kind === "move") return (find(source.id) || {}).type;
  return source.type || null;
}

function axisOf(el) {
  if (!el) return "y";
  const cs = win.getComputedStyle(el);
  if ((cs.display.includes("flex")) && cs.flexDirection.startsWith("row")) return "x";
  if (cs.display.includes("grid")) return "grid";
  return "y";
}

function childBox(parentEl) {
  // Where a container's children live: a section's inner box, not the section.
  return parentEl.querySelector(":scope > .hw-section__inner") || parentEl;
}

function computeDrop(x, y, source) {
  const type = draggedType(source);
  if (!type) return null;
  const target = doc.elementFromPoint(x, y);
  let id = idFrom(target);
  const movingId = source.kind === "move" ? source.id : null;
  // Over what is being moved: measure against its parent instead.
  if (movingId && id && (id === movingId || ancestors(id).some((a) => a.id === movingId))) {
    const p = parentOf(movingId);
    id = p && p.type !== "root" ? p.id : null;
  }
  if (!id) {
    // Below everything: at the end of the document.
    if (!canContain("root", type)) return null;
    const last = state.tree.children[state.tree.children.length - 1];
    return { parentId: null, idx: state.tree.children.length, lineFor: last ? last.id : null, where: "after" };
  }
  let node = find(id);
  while (node) {
    const el = doc.querySelector(`[data-hw-id="${node.id}"]`);
    const d = def(node.type);
    if (el && d && d.container && (!d.ssr || d.site_part) && canContain(node.type, type)) {
      const r = el.getBoundingClientRect();
      const edge = Math.min(14, r.height / 4);
      const nearEdge = y - r.top < edge || r.bottom - y < edge;
      if (!nearEdge || !parentOf(node.id) || !canContain(parentOf(node.id).type, type)) {
        return dropInside(node, el, x, y, movingId);
      }
    }
    const parent = parentOf(node.id);
    if (parent && canContain(parent.type, type)) {
      const pEl = parent.type === "root" ? doc.getElementById("hw-canvas-root") : doc.querySelector(`[data-hw-id="${parent.id}"]`);
      const axis = axisOf(parent.type === "root" ? null : childBox(pEl));
      const r = el ? el.getBoundingClientRect() : null;
      if (!r) return null;
      const after = axis === "x" ? x > r.left + r.width / 2 : y > r.top + r.height / 2;
      const idx = parent.children.indexOf(node) + (after ? 1 : 0);
      return { parentId: parent.type === "root" ? null : parent.id, idx, lineFor: node.id, where: after ? "after" : "before", axis };
    }
    node = parent && parent.type !== "root" ? parent : null;
  }
  return null;
}

function dropInside(node, el, x, y, movingId) {
  const box = childBox(el);
  const axis = axisOf(box);
  const kids = (node.children || []).filter((c) => c.id !== movingId);
  if (!kids.length) return { parentId: node.id, idx: 0, boxFor: node.id };
  let idx = node.children.length;
  let lineFor = kids[kids.length - 1].id;
  let where = "after";
  for (const k of kids) {
    const kel = doc.querySelector(`[data-hw-id="${k.id}"]`);
    if (!kel) continue;
    const r = kel.getBoundingClientRect();
    const before = axis === "x" ? x < r.left + r.width / 2 : axis === "grid" ? (y < r.top + r.height / 2 && (y < r.top || x < r.left + r.width / 2)) : y < r.top + r.height / 2;
    if (before) {
      idx = node.children.indexOf(k);
      lineFor = k.id;
      where = "before";
      break;
    }
  }
  return { parentId: node.id, idx, lineFor, where, axis };
}

function showDrop(drop) {
  if (!dropLine) return;
  dropLine.style.display = "none";
  dropBox.style.display = "none";
  if (!drop) return;
  if (drop.boxFor) {
    place(dropBox, rectOf(drop.boxFor));
    return;
  }
  if (!drop.lineFor) {
    const root = doc.getElementById("hw-canvas-root").getBoundingClientRect();
    place(dropLine, { left: root.left, top: Math.max(root.bottom - 3, 0), width: root.width, height: 4 });
    return;
  }
  const r = rectOf(drop.lineFor);
  if (!r) return;
  if (drop.axis === "x") {
    const left = drop.where === "before" ? r.left - 2 : r.right - 2;
    place(dropLine, { left, top: r.top, width: 4, height: r.height });
  } else {
    const top = drop.where === "before" ? r.top - 2 : r.bottom - 2;
    place(dropLine, { left: r.left, top, width: r.width, height: 4 });
  }
}

export function applyDrop(drop, source) {
  if (source.kind === "library") return dropLibrary(drop, source);
  if (source.kind === "move") {
    const ok = move(source.id, drop.parentId, drop.idx);
    if (ok) state.selectedId = source.id;
    else toast("That can't go there", true);
    return;
  }
  const node = newElement(source.type);
  if (insert(node, drop.parentId, drop.idx)) {
    state.selectedId = node.id;
    state.panel = "props";
  } else toast("That can't go there", true);
}

async function dropLibrary(drop, source) {
  let nodes;
  try {
    nodes = await source.load();
  } catch {
    return toast("Couldn't load that design", true);
  }
  let idx = drop.idx;
  let first = null;
  for (const node of nodes) {
    if (!insert(node, drop.parentId, idx++)) return toast("That can't go there", true);
    first = first || node;
  }
  if (!first) return;
  state.selectedId = first.id;
  state.panel = "props";
  scrollIntoView(first.id);
}

export function setFrameWidth() {
  // Handled by the stage's style; kept for symmetry with older callers.
}

export { find };
