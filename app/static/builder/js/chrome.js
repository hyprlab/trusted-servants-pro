/* The builder's frame, laid out as Breakdance lays out its own: the menus of
   the top bar (the document switcher, the breakpoints, "..."), the keyboard
   shortcuts, export and import, hiding elements in the builder, and the
   Design tab's "Choose Design Preset". */
import { BREAKPOINTS, isEmpty, isPlainObject } from "./compiler.js";
import { HbIcon } from "./controls.js";
import { getRenderer, redrawAll } from "./canvas.js";
import { mergeTree } from "./render.js";
import {
  api, boot, changed, clone, def, designOf, find, freshIds, insert, pushHistory, reindex, setDesign, state, toast,
} from "./store.js";
import { urls } from "./host.js";

const { defineComponent, computed, reactive, ref, watch, nextTick } = window.Vue;

/* What the chrome shows: the open top-bar menu ("doc", "bp", "more"), the
   row being renamed in Structure. */
export const ui = reactive({ menu: null, renaming: null });

export function toggleMenu(name) { ui.menu = ui.menu === name ? null : name; }
export function closeMenus() { ui.menu = null; }

/* ———— Keyboard shortcuts (Ctrl is Cmd on a Mac) ———— */
export const SHORTCUTS = [
  ["Ctrl S", "Save"],
  ["Ctrl Z", "Undo"],
  ["Ctrl Shift Z, Ctrl Y", "Redo"],
  ["Ctrl C", "Copy the element"],
  ["Ctrl V", "Paste after the selected element"],
  ["Ctrl Shift C", "Copy the style"],
  ["Ctrl Shift V", "Paste the style"],
  ["Ctrl D", "Duplicate"],
  ["Delete, Backspace", "Delete"],
  ["F2", "Rename in Structure"],
  ["Ctrl Shift H", "Hide in the builder, or show again"],
  ["Ctrl Shift L", "Show or hide Structure"],
  ["Ctrl Shift E", "Open Add"],
  ["Ctrl Shift P", "Preview in a new tab"],
  ["Escape", "Back a page in the settings popover, or close it; close a menu or dialog; select the parent"],
  ["Alt ↑, Alt ↓", "Move up or down among its siblings"],
  ["Alt-drag", "Move an element on the canvas"],
  ["Double-click", "Edit text in place"],
  ["?", "This list"],
];

/* ———— Hide in the builder, kept in this browser per document ———— */
const HIDDEN_KEY = () => "hw-builder-hidden-" + state.doc.id;

export function loadHidden() {
  try {
    const ids = JSON.parse(localStorage.getItem(HIDDEN_KEY()) || "[]");
    for (const id of ids) if (find(id)) state.hiddenInBuilder[id] = true;
  } catch (_) { /* storage unavailable */ }
  watch(() => state.hiddenInBuilder, (h) => {
    try { localStorage.setItem(HIDDEN_KEY(), JSON.stringify(Object.keys(h).filter((k) => h[k]))); } catch (_) { /* */ }
  }, { deep: true });
}

export function toggleHidden(id) {
  if (!find(id)) return;
  if (state.hiddenInBuilder[id]) delete state.hiddenInBuilder[id];
  else state.hiddenInBuilder[id] = true;
  redrawAll();
}

/* Rename an element in Structure: opens Structure and its row's field. */
export function startRename(id) {
  if (!find(id)) return;
  state.structureOpen = true;
  // Unfold its ancestors so the row is there to rename.
  for (const a of ancestorsOf(id)) state.collapsed[a] = false;
  ui.renaming = id;
}

function ancestorsOf(id) {
  const out = [];
  const walk = (node, trail) => {
    if (node.id === id) { out.push(...trail); return true; }
    return (node.children || []).some((c) => walk(c, [...trail, node.id]));
  };
  walk(state.tree, []);
  return out.filter((x) => x !== "root");
}

/* ———— Design presets (builder/presets.py) ———— */
export const presets = reactive(Array.isArray(boot.presets) ? boot.presets : []);

export function attachPresets() {
  const r = getRenderer();
  if (r) r.presets = presets;
}

async function savePresets(list, message) {
  try {
    const data = await api("PUT", urls.presets, { presets: list });
    presets.splice(0, presets.length, ...data.presets);
    redrawAll();
    if (message) toast(message);
    return true;
  } catch (err) {
    toast(err.message, true);
    return false;
  }
}

function presetIdFor(name) {
  const base = name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 32) || "preset";
  let id = base;
  let n = 2;
  while (presets.some((p) => p.id === id)) id = `${base}-${n++}`;
  return id;
}

const presetOf = (node) => (isPlainObject(node.props.meta) && typeof node.props.meta.preset === "string" ? node.props.meta.preset : "");

function setPresetOf(node, id) {
  const meta = Object.assign({}, isPlainObject(node.props.meta) ? node.props.meta : {});
  if (id) meta.preset = id;
  else delete meta.preset;
  if (isEmpty(meta)) delete node.props.meta;
  else node.props.meta = meta;
}

export const DesignPresetPicker = defineComponent({
  name: "DesignPresetPicker",
  props: ["node"],
  components: { HbIcon },
  setup(props) {
    const open = ref(false);
    const d = computed(() => def(props.node.type) || { label: props.node.type });
    const pid = computed(() => { void state.version; return presetOf(props.node); });
    const list = computed(() => presets.filter((p) => p.type === props.node.type));
    const current = computed(() => presets.find((p) => p.id === pid.value) || null);
    const own = () => designOf(props.node);
    const hasOwn = computed(() => { void state.version; return !isEmpty(own()); });
    const effective = () => mergeTree(current.value ? current.value.design : {}, own());
    const done = (label) => { pushHistory(label); changed(props.node.id); open.value = false; };

    const apply = (p) => {
      setPresetOf(props.node, p.id);
      setDesign(props.node, {});
      done(`Applied the preset “${p.name}”`);
    };
    const detach = () => {
      const keep = effective();
      setPresetOf(props.node, "");
      setDesign(props.node, keep);
      done("Detached the preset");
    };
    const saveNew = async () => {
      open.value = false;
      const name = (prompt("Name the preset", `${d.value.label} ${list.value.length + 1}`) || "").trim();
      if (!name) return;
      const preset = { id: presetIdFor(name), name, type: props.node.type, design: effective() };
      if (!(await savePresets([...presets, preset], `Saved the preset “${name}”`))) return;
      setPresetOf(props.node, preset.id);
      setDesign(props.node, {});
      done(`Applied the preset “${name}”`);
    };
    const update = async () => {
      const p = current.value;
      if (!p) return;
      const next = presets.map((x) => (x.id === p.id ? Object.assign({}, x, { design: effective() }) : x));
      if (!(await savePresets(next, `Updated the preset “${p.name}”`))) return;
      setDesign(props.node, {});
      done(`Updated the preset “${p.name}”`);
    };
    const rename = async () => {
      const p = current.value;
      open.value = false;
      const name = (prompt("Rename the preset", p.name) || "").trim();
      if (!name || name === p.name) return;
      await savePresets(presets.map((x) => (x.id === p.id ? Object.assign({}, x, { name }) : x)), "Renamed the preset");
    };
    const remove = async () => {
      const p = current.value;
      open.value = false;
      if (!confirm(`Delete the preset “${p.name}”? Elements that use it keep only their own design.`)) return;
      if (!(await savePresets(presets.filter((x) => x.id !== p.id), `Deleted the preset “${p.name}”`))) return;
      setPresetOf(props.node, "");
      done("Deleted the preset");
    };
    const onDoc = () => { open.value = false; };
    watch(open, (o) => { if (o) nextTick(() => window.addEventListener("click", onDoc, { once: true })); });
    return { open, d, pid, list, current, hasOwn, apply, detach, saveNew, update, rename, remove };
  },
  template: `<div class="hb-preset" @click.stop>
    <button type="button" class="hb-preset__btn" :class="{ 'is-open': open }" @click="open = !open" aria-haspopup="menu" :aria-expanded="open">
      <span :class="{ 'is-placeholder': !current }">{{ current ? current.name : pid ? 'Missing preset' : 'Choose Design Preset' }}</span>
      <HbIcon name="chevron-down" :size="14"/></button>
    <div v-if="open" class="menupop hb-dropdown hb-preset__menu" role="menu">
      <div class="menupop-head">{{ d.label }} presets</div>
      <button v-for="p in list" :key="p.id" type="button" class="menuopt" :class="{ 'is-active': p.id === pid }" role="menuitem" @click="apply(p)">
        <HbIcon name="check" :size="15" class="tick"/><span>{{ p.name }}</span></button>
      <p v-if="!list.length" class="hb-help hb-dropdown__empty">No presets for this element yet.</p>
      <div class="hb-dropdown__sep"></div>
      <button type="button" class="menuopt" role="menuitem" @click="saveNew"><HbIcon name="bookmark-plus" :size="16"/><span>Save the design as a preset</span></button>
      <template v-if="current">
        <button type="button" class="menuopt" role="menuitem" :disabled="!hasOwn" @click="update"><HbIcon name="refresh-cw" :size="16"/><span>Update the preset with the changes</span></button>
        <button type="button" class="menuopt" role="menuitem" @click="detach"><HbIcon name="unlink" :size="16"/><span>Detach, keeping the look</span></button>
        <button type="button" class="menuopt" role="menuitem" @click="rename"><HbIcon name="pencil" :size="16"/><span>Rename the preset</span></button>
        <button type="button" class="menuopt menuopt--danger" role="menuitem" @click="remove"><HbIcon name="trash-2" :size="16"/><span>Delete the preset</span></button>
      </template>
      <button v-else-if="pid" type="button" class="menuopt" role="menuitem" @click="detach"><HbIcon name="unlink" :size="16"/><span>Stop using the missing preset</span></button>
    </div>
    <p v-if="current && hasOwn" class="hb-help hb-preset__note">This element changes some of the preset's settings.</p>
  </div>`,
});

/* ———— What is being edited ————
   TS Pro: the edit screen around the builder chooses the page; this names it. */
export const DocMenu = defineComponent({
  name: "DocMenu",
  setup() {
    const kindLabel = ((boot.kinds || {})[state.doc.kind] || state.doc.kind).toLowerCase();
    return { state, kindLabel };
  },
  template: `<div class="hb-docmenu">
    <div class="hb-docmenu__btn is-static">
      <span class="hb-docmenu__text"><small>Editing {{ kindLabel }}</small><strong>{{ state.doc.title || 'Untitled' }}</strong></span></div>
  </div>`,
});

/* ———— The builder's name, and what its "(alpha)" means ————
   The text is TS Pro's own (templates/_builder_alpha.html). */
export const AlphaMenu = defineComponent({
  name: "AlphaMenu",
  setup() {
    return { open: computed(() => ui.menu === "alpha"), title: boot.tspro.title, about: boot.tspro.about, toggle: () => toggleMenu("alpha") };
  },
  template: `<div class="hb-alpha" @click.stop>
    <button type="button" class="hb-alpha__name" @click="toggle" aria-haspopup="dialog" :aria-expanded="open" title="Why it's in alpha">{{ title }}</button>
    <div v-if="open" class="menupop hb-dropdown hb-alpha__pop" role="dialog" aria-label="Why it's in alpha"><div class="hb-alpha__text" v-html="about"></div></div>
  </div>`,
});

/* ———— The breakpoint switcher, with a width of one's own ———— */
export const BreakpointMenu = defineComponent({
  name: "BreakpointMenu",
  components: { HbIcon },
  props: ["frameWidth"],
  setup() {
    const open = computed(() => ui.menu === "bp");
    const bp = computed(() => BREAKPOINTS.find((b) => b.id === state.breakpoint) || BREAKPOINTS[0]);
    const width = ref("");
    watch(open, (o) => { if (o) width.value = state.customWidth ? String(state.customWidth) : ""; });
    const pick = (id) => { state.breakpoint = id; state.customWidth = 0; ui.menu = null; };
    // The breakpoint whose styles apply at a width: the smallest that still
    // reaches it.
    const bpAt = (w) => {
      let found = "base";
      for (const b of BREAKPOINTS) if (b.max && w <= b.max) found = b.id;
      return found;
    };
    const setWidth = () => {
      const w = Math.round(Number(width.value));
      if (!w) { state.customWidth = 0; return; }
      const clamped = Math.min(Math.max(w, 280), 3840);
      state.customWidth = clamped;
      state.breakpoint = bpAt(clamped);
    };
    const range = (b) => (b.max ? `${b.max} px and below` : "All widths");
    return { open, bp, BREAKPOINTS, pick, width, setWidth, range, state, toggle: () => toggleMenu("bp") };
  },
  template: `<div class="hb-bpmenu" @click.stop>
    <div class="hb-bps" v-seg role="radiogroup" aria-label="Breakpoint">
      <button v-for="b in BREAKPOINTS" :key="b.id" type="button" class="hb-bp" role="radio" :aria-checked="state.breakpoint === b.id"
        :class="{ 'is-on': state.breakpoint === b.id }" :title="b.label + (b.max ? ' (' + range(b) + ')' : '')" @click="pick(b.id)">
        <HbIcon :name="b.icon" :size="17"/></button>
    </div>
    <button type="button" class="hb-bpmenu__more" :class="{ 'is-open': open, 'is-custom': state.customWidth }" @click="toggle" aria-haspopup="dialog" :aria-expanded="open"
      :title="state.customWidth ? 'Custom width: ' + state.customWidth + ' px' : 'Custom width'">
      <span v-if="state.customWidth">{{ state.customWidth }}</span><HbIcon name="chevron-down" :size="14"/></button>
    <div v-if="open" class="menupop hb-dropdown hb-bpmenu__pop" role="dialog" aria-label="Custom width">
      <div class="menupop-head">{{ bp.label }}<small class="hb-sub">{{ range(bp) }}</small></div>
      <label class="hb-bpmenu__custom"><span>Custom width</span>
        <span class="hb-unit is-compact"><input class="hb-input" type="number" min="280" max="3840" step="1" v-model="width" placeholder="Auto"
          @keydown.enter="setWidth(); $event.target.blur()" @change="setWidth"><span class="hb-unit__sel hb-unit__fixed">px</span></span></label>
    </div>
  </div>`,
});

/* ———— "...": everything else the builder does ———— */
export const MoreMenu = defineComponent({
  name: "MoreMenu",
  components: { HbIcon },
  props: ["viewUrl"],
  setup() {
    const open = computed(() => ui.menu === "more");
    const kindLabel = ((boot.kinds || {})[state.doc.kind] || "Document");
    const go = (panel) => { state.panel = panel; ui.menu = null; };
    const modal = (type) => { state.modal = { type }; ui.menu = null; };
    return { open, kindLabel, go, modal, why: () => { ui.menu = "alpha"; }, hasLook: !!state.look, close: closeMenus, toggle: () => toggleMenu("more") };
  },
  template: `<div class="hb-moremenu" @click.stop>
    <button type="button" class="hb-topbtn" :class="{ 'is-open': open }" @click="toggle" aria-haspopup="menu" :aria-expanded="open" title="More"><HbIcon name="ellipsis" :size="20"/></button>
    <div v-if="open" class="menupop hb-dropdown hb-moremenu__pop" role="menu">
      <button type="button" class="menuopt" role="menuitem" @click="go('library')"><HbIcon name="layout-template" :size="16"/><span>Design library</span></button>
      <button v-if="hasLook" type="button" class="menuopt" role="menuitem" @click="go('page')"><HbIcon name="sliders-horizontal" :size="16"/><span>Page settings</span></button>
      <button type="button" class="menuopt" role="menuitem" @click="go('history')"><HbIcon name="history" :size="16"/><span>Undo history</span></button>
      <div class="hb-dropdown__sep"></div>
      <button type="button" class="menuopt" role="menuitem" @click="modal('export')"><HbIcon name="download" :size="16"/><span>Export</span></button>
      <button type="button" class="menuopt" role="menuitem" @click="modal('import')"><HbIcon name="upload" :size="16"/><span>Import</span></button>
      <button type="button" class="menuopt" role="menuitem" @click="modal('keys')"><HbIcon name="keyboard" :size="16"/><span>Keyboard shortcuts</span><kbd>?</kbd></button>
      <button type="button" class="menuopt" role="menuitem" @click="why"><HbIcon name="info" :size="16"/><span>Why it's in alpha</span></button>
      <template v-if="viewUrl"><div class="hb-dropdown__sep"></div>
        <a class="menuopt" role="menuitem" :href="viewUrl" target="_blank" rel="noopener" @click="close"><HbIcon name="external-link" :size="16"/><span>View the page</span></a></template>
    </div>
  </div>`,
});

/* ———— Export and import ———— */
export function exportData() {
  return { hyprweb: "document", version: 1, kind: state.doc.kind, title: state.doc.title, tree: clone(state.tree) };
}

/* What an import file holds: an export, a tree, one element, or a list of
   elements. Returns the elements, or throws. */
export function importNodes(data) {
  if (isPlainObject(data) && isPlainObject(data.tree)) data = data.tree;
  let nodes;
  if (Array.isArray(data)) nodes = data;
  else if (isPlainObject(data) && data.type === "root") nodes = data.children || [];
  else if (isPlainObject(data) && typeof data.type === "string") nodes = [data];
  else throw new Error("That isn't a document or an element exported from the builder.");
  const bad = [];
  const check = (n) => {
    if (!isPlainObject(n) || typeof n.type !== "string") throw new Error("An element in it has no type.");
    if (!def(n.type)) bad.push(n.type);
    for (const c of n.children || []) check(c);
  };
  nodes.forEach(check);
  if (bad.length) throw new Error(`Unknown element types: ${[...new Set(bad)].join(", ")}.`);
  return nodes;
}

export const ExportImportModal = defineComponent({
  name: "ExportImportModal",
  components: { HbIcon },
  setup() {
    const mode = computed(() => (state.modal && state.modal.type) || "export");
    const text = ref(mode.value === "export" ? JSON.stringify(exportData(), null, 2) : "");
    const how = ref("append");
    const error = ref("");
    const close = () => { state.modal = null; };
    const filename = () => (state.doc.title || "document").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") + ".json";
    const download = () => {
      const blob = new Blob([text.value], { type: "application/json" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = filename();
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    };
    const copyText = async () => {
      try { await navigator.clipboard.writeText(text.value); toast("Copied"); } catch (_) { toast("Couldn't copy", true); }
    };
    const readFile = (e) => {
      const f = e.target.files[0];
      if (!f) return;
      const r = new FileReader();
      r.onload = () => { text.value = String(r.result || ""); error.value = ""; };
      r.readAsText(f);
      e.target.value = "";
    };
    const run = () => {
      error.value = "";
      let nodes;
      try { nodes = importNodes(JSON.parse(text.value)); } catch (err) { error.value = err instanceof SyntaxError ? "That isn't valid JSON." : err.message; return; }
      if (!nodes.length) { error.value = "There is nothing in it to import."; return; }
      if (how.value === "replace") {
        if (state.tree.children.length && !confirm("Replace everything in this document with what is imported?")) return;
        state.tree.children = [];
        reindex();
      }
      let added = 0;
      let refused = 0;
      for (const n of nodes) {
        const fresh = freshIds(n);
        reindex();
        if (insert(fresh, null, state.tree.children.length, "Imported")) added++;
        else refused++;
      }
      if (how.value === "replace") pushHistory("Imported");
      changed(null, true);
      state.modal = null;
      toast(refused ? `Imported ${added}; ${refused} can't stand on their own and were left out` : `Imported ${added} ${added === 1 ? "element" : "elements"}`, !!refused);
    };
    return { mode, text, how, error, close, download, copyText, readFile, run };
  },
  template: `<div class="hb-modal" @click.self="close"><div class="hb-modal__box hb-modal__box--mid">
    <div class="hb-modal__head"><h3>{{ mode === 'export' ? 'Export' : 'Import' }}</h3><button type="button" class="iconbtn" @click="close" aria-label="Close"><HbIcon name="x"/></button></div>
    <div class="hb-modal__body">
      <template v-if="mode === 'export'">
        <p class="hb-help">The whole document as JSON: import it into another page, template or site.</p>
        <textarea class="hb-input hb-code hb-export" readonly :value="text"></textarea>
        <div class="hb-row"><button type="button" class="btn btn--primary btn--xs" @click="download"><HbIcon name="download"/>Download</button>
          <button type="button" class="btn btn--xs" @click="copyText"><HbIcon name="copy"/>Copy</button></div>
      </template>
      <template v-else>
        <p class="hb-help">Paste JSON exported from the builder, or choose its file: a whole document, one element, or a list of them. Copy as JSON from the right-click menu gives an element.</p>
        <textarea class="hb-input hb-code hb-export" v-model="text" placeholder='{"tree": …}' spellcheck="false"></textarea>
        <div class="hb-bar" v-seg role="radiogroup" aria-label="Where it goes">
          <button type="button" class="hb-bar__btn" :class="{ 'is-on': how === 'append' }" role="radio" :aria-checked="how === 'append'" @click="how = 'append'">Add to the end</button>
          <button type="button" class="hb-bar__btn" :class="{ 'is-on': how === 'replace' }" role="radio" :aria-checked="how === 'replace'" @click="how = 'replace'">Replace everything</button></div>
        <p v-if="error" class="hb-alert hb-alert--warning" role="alert">{{ error }}</p>
        <div class="hb-row"><button type="button" class="btn btn--primary btn--xs" :disabled="!text.trim()" @click="run">Import</button>
          <label class="btn btn--xs"><input type="file" hidden accept=".json,application/json" @change="readFile"><HbIcon name="file-up"/>Choose a file</label></div>
      </template>
    </div>
  </div></div>`,
});

export const KeysModal = defineComponent({
  name: "KeysModal",
  components: { HbIcon },
  setup() { return { SHORTCUTS, close: () => { state.modal = null; } }; },
  template: `<div class="hb-modal" @click.self="close"><div class="hb-modal__box">
    <div class="hb-modal__head"><h3>Keyboard shortcuts</h3><button type="button" class="iconbtn" @click="close" aria-label="Close"><HbIcon name="x"/></button></div>
    <dl class="hb-keys"><template v-for="k in SHORTCUTS" :key="k[0]"><dt>{{ k[0] }}</dt><dd>{{ k[1] }}</dd></template></dl>
    <p class="hb-help hb-keys__foot">On a Mac, Cmd stands in for Ctrl. Except Ctrl S, none act while typing in a field.</p>
  </div></div>`,
});
