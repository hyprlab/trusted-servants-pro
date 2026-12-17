/* The builder: the bar along the top, the panel on the left (closed when
   there is nothing to show), the canvas in the middle and Structure on the
   right, placed as Breakdance places them. Starts the app, loads the
   elements and wires up the keyboard. */
import { BREAKPOINTS } from "./compiler.js";
import { attach, setRenderer, endInline, inlineCommand, clearSsr, redrawAll, frameDoc } from "./canvas.js";
import { HbIcon, loadIcons, loadFonts, segDirective } from "./controls.js";
import { AddPanel, StructurePanel, PropsPanel, StylesPanel, DocPanel, HistoryPanel, RevisionsPanel,
  MediaModal, IconModal, DynamicModal, ContextMenu } from "./panels.js";
import { BreakpointMenu, DocMenu, ExportImportModal, KeysModal, MoreMenu, attachPresets, closeMenus, loadHidden, startRename,
  toggleHidden, ui } from "./chrome.js";
import { Renderer } from "./render.js";
import { PopoutLayer, closePopouts, popouts, popoutBack } from "./props.js";
import { api, boot, copy, copyStyle, def, duplicate, find, initHistory, paste, pasteStyle, parentOf, pushHistory, redo, reindex, remove,
  state, toast, undo, moveBy, selected, newElement, insert } from "./store.js";
import { attachHost, exitBuilder, host, openPreview, publishDraft, saveVia, urls } from "./host.js";

const { createApp, computed, ref, onMounted, watch } = window.Vue;

// The Add panel holds the design library as its second tab ("library").
// TS Pro: a page's settings and its saved versions (History) are on its
// edit screen, and its look follows Design; the builder edits content.
const PANELS = {
  add: ["Add", AddPanel], library: ["Add", AddPanel], props: ["Properties", PropsPanel], history: ["History", HistoryPanel],
};
void StylesPanel; void DocPanel; void RevisionsPanel;

/* TS Pro's two- and three-panel rows: a grid Div holding a Div per panel,
   in their Site style, as the old builder made them with containers. */
function addPanelRows(defs) {
  const base = defs.div;
  if (!base) return;
  const clone = (v) => JSON.parse(JSON.stringify(v || {}));
  const named = (p, label) => {
    p.content = Object.assign({}, p.content, { ts_container: Object.assign({}, (p.content || {}).ts_container, { label }) });
    return p;
  };
  for (const n of [2, 3]) {
    const props = named(clone(base.defaults), n === 2 ? "Two panels" : "Three panels");
    props.design = clone(props.design);
    props.design.ts_layout = Object.assign({}, props.design.ts_layout, { display: "grid", grid_columns: `repeat(${n}, minmax(0, 1fr))`, gap: "2rem" });
    props.design.ts_spacing = Object.assign({}, props.design.ts_spacing, { padding: "0" });
    const panel = (i) => {
      const p = named(clone(base.defaults), "Panel " + i);
      p.design = Object.assign({}, p.design, { ts_layout: Object.assign({}, (p.design || {}).ts_layout, { gap: "1rem" }) });
      return { type: "div", props: p };
    };
    defs["ts_row" + n] = Object.assign({}, base, {
      type: "ts_row" + n, label: n === 2 ? "Two-panel row" : "Three-panel row", icon: n === 2 ? "columns-2" : "columns-3",
      order: n - 2, insert_as: "div", defaults: props,
      default_children: Array.from({ length: n }, (_, i) => panel(i + 1)),
    });
  }
}

const App = {
  components: { HbIcon, StructurePanel, MediaModal, IconModal, DynamicModal, ContextMenu, PopoutLayer, DocMenu, BreakpointMenu,
    MoreMenu, ExportImportModal, KeysModal },
  setup() {
    const frame = ref(null);
    const ready = ref(false);
    const inlineOn = ref(false);
    const inlineMode = ref("");
    // The panel closes (state.panel null) and slides shut; what it showed
    // stays inside while it does.
    const shownPanel = ref(state.panel || "add");
    watch(() => state.panel, (p) => { if (p) shownPanel.value = p; });
    const panelTitle = computed(() => (shownPanel.value === "doc" ? `${boot.kinds[state.doc.kind]} settings` : (PANELS[shownPanel.value] || PANELS.add)[0]));
    const panelComp = computed(() => (PANELS[shownPanel.value] || PANELS.add)[1]);
    const panelKey = computed(() => (shownPanel.value === "library" ? "add" : shownPanel.value));
    // Nothing selected: the element's panel closes, as in Breakdance.
    watch(() => state.selectedId, (id) => { if (!id && state.panel === "props") state.panel = null; });
    const bp = computed(() => BREAKPOINTS.find((b) => b.id === state.breakpoint));
    // The canvas renders at the breakpoint's real width, so its media queries
    // match what visitors get, and shrinks to fit the stage when that is wider
    // than the room there is. Desktop is at least 1280 px wide.
    const stage = ref(null);
    const room = ref({ w: 1200, h: 800 });
    const frameWidth = computed(() => state.customWidth || bp.value.preview || Math.max(room.value.w, 1280));
    const scale = computed(() => Math.min(1, room.value.w / frameWidth.value));
    const stageStyle = computed(() => ({ width: frameWidth.value * scale.value + "px" }));
    const frameStyle = computed(() => ({
      width: frameWidth.value + "px", height: room.value.h / scale.value + "px",
      transform: scale.value < 1 ? `scale(${scale.value})` : "none", transformOrigin: "0 0",
    }));
    watch(scale, (v) => { state.zoom = v; }, { immediate: true });
    watch(() => [state.selectedId, state.tab, state.panel], () => closePopouts());
    watch(() => [state.panel, state.selectedId, state.breakpoint], () => closeMenus());
    const kind = state.doc.kind;
    const viewUrl = computed(() => (kind === "page" ? state.doc.url : ""));
    const canvasUrl = computed(() => urls.canvas);
    const previews = boot.previews;
    // The canvas in light or dark mode, as visitors may see the page.
    const canvasTheme = ref("light");
    const setTheme = (t) => {
      canvasTheme.value = t;
      const d = frameDoc();
      if (d) d.documentElement.setAttribute("data-theme", t);
    };

    onMounted(async () => {
      if (window.ResizeObserver) {
        new ResizeObserver(() => {
          const r = stage.value.getBoundingClientRect();
          room.value = { w: Math.max(320, r.width - 32), h: r.height - 32 };
        }).observe(stage.value);
      }
      const [elements] = await Promise.all([api("GET", urls.elements), loadIcons(), loadFonts()]);
      state.defs = elements.elements;
      state.categories = elements.categories;
      addPanelRows(state.defs);
      const kinds = {};
      for (const g of boot.dynamic) for (const f of g.fields) kinds[f.path] = f.kind;
      setRenderer(new Renderer({ definitions: elements.elements, templates: elements.templates, cssTemplates: elements.css_templates, pages: boot.pages, dynamicKinds: kinds }));
      attachPresets();
      reindex();
      loadHidden();
      initHistory();
      await loadDynamic();
      ready.value = true;
      attachHost();
      await attach(frame.value);
      const d = frameDoc();
      if (d) canvasTheme.value = d.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
      if (location.hash === "#styles") state.panel = "styles";
      if (!state.tree.children.length) state.panel = location.hash === "#styles" ? "styles" : "library";
    });

    /* Unsaved work is kept in this browser until it is saved, and offered
       back if the builder is closed or crashes before that. */
    const DRAFT_KEY = "hw-builder-draft-" + state.doc.id;
    const recovered = ref(null);
    try {
      const d = JSON.parse(localStorage.getItem(DRAFT_KEY) || "null");
      if (d && d.basedOn === state.savedAt && JSON.stringify(d.tree) !== JSON.stringify(state.tree)) recovered.value = d;
      else localStorage.removeItem(DRAFT_KEY);
    } catch (_) { /* storage unavailable */ }
    let draftTimer = null;
    watch(() => state.version, () => {
      clearTimeout(draftTimer);
      draftTimer = setTimeout(() => {
        try {
          if (state.dirty) localStorage.setItem(DRAFT_KEY, JSON.stringify({ tree: state.tree, basedOn: state.savedAt, time: Date.now() }));
          else localStorage.removeItem(DRAFT_KEY);
        } catch (_) { /* full or unavailable */ }
      }, 1500);
    });
    watch(() => state.dirty, (d) => { if (!d) { try { localStorage.removeItem(DRAFT_KEY); } catch (_) { /* */ } } });
    const restoreDraft = () => {
      state.tree = recovered.value.tree;
      reindex();
      pushHistory("Restored unsaved changes");
      state.dirty = true;
      redrawAll();
      recovered.value = null;
    };
    const dropDraft = () => { try { localStorage.removeItem(DRAFT_KEY); } catch (_) { /* */ } recovered.value = null; };

    // TS Pro pages have no dynamic data (app/builder/dynamic.py).
    async function loadDynamic() { state.dynamic = {}; }

    watch(() => state.preview, async () => {
      state.doc.settings.preview = state.preview;
      state.dirty = true;
      clearSsr();
      await loadDynamic();
      frame.value.src = canvasUrl.value;
      await attach(frame.value);
    });

    // An element's "Add slide", "Add tab"... buttons add that child to it.
    window.addEventListener("hb:add-child", (e) => {
      const parent = selected();
      if (!parent || !e.detail || !e.detail.type || !def(e.detail.type)) return;
      const child = newElement(e.detail.type);
      insert(child, parent.id, parent.children.length, "Added " + (def(child.type).label || child.type));
      state.selectedId = child.id;
    });
    // Elements that show one child at a time (tabs, sliders, toggles) open
    // the one holding what is selected: the canvas tells them.
    watch(() => state.selectedId, (id) => {
      const d = frameDoc();
      const el = id && d ? d.querySelector(`[data-hw-id="${id}"]`) : null;
      if (el) el.dispatchEvent(new CustomEvent("hw:select", { bubbles: true }));
    });
    window.addEventListener("hb:inline", (e) => { inlineOn.value = e.detail.editing; inlineMode.value = e.detail.mode || ""; });
    window.addEventListener("hb:action", async (e) => {
      const { act, id } = e.detail;
      if (act === "parent") { const p = parentOf(id); if (p && p.type !== "root") state.selectedId = p.id; }
      if (act === "duplicate") duplicate(id);
      if (act === "delete") remove(id);
      if (act === "rename") startRename(id);
      if (act === "hide") toggleHidden(id);
    });

    function onKey(e) {
      const mod = e.ctrlKey || e.metaKey;
      const typing = /^(INPUT|TEXTAREA|SELECT)$/.test((document.activeElement || {}).tagName || "") || (document.activeElement && document.activeElement.isContentEditable);
      if (mod && e.key.toLowerCase() === "s") { e.preventDefault(); saveVia("draft"); return; }
      if (e.key === "Escape" && ui.menu) { ui.menu = null; return; }
      if (typing) return;
      const sel = state.selectedId;
      const key = e.key.toLowerCase();
      if (mod && e.shiftKey && key === "c" && sel) { e.preventDefault(); copyStyle(sel); }
      else if (mod && e.shiftKey && key === "h" && sel) { e.preventDefault(); toggleHidden(sel); }
      else if (mod && e.shiftKey && key === "l") { e.preventDefault(); state.structureOpen = !state.structureOpen; }
      else if (e.key === "F2" && sel) { e.preventDefault(); startRename(sel); }
      else if (mod && key === "z" && !e.shiftKey) { e.preventDefault(); undo(); }
      else if ((mod && key === "y") || (mod && e.shiftKey && key === "z")) { e.preventDefault(); redo(); }
      else if (mod && key === "c" && sel) { e.preventDefault(); copy(sel); }
      else if (mod && e.shiftKey && key === "v" && sel) { e.preventDefault(); pasteStyle(sel); }
      else if (mod && key === "v") { e.preventDefault(); paste(sel, false); }
      else if (mod && key === "d" && sel) { e.preventDefault(); duplicate(sel); }
      else if ((e.key === "Delete" || e.key === "Backspace") && sel) { e.preventDefault(); remove(sel); }
      else if (e.key === "Escape") {
        if (state.contextMenu) state.contextMenu = null;
        else if (state.modal) state.modal = null;
        else if (popouts.stack.length) popoutBack();
        else if (sel) { const p = parentOf(sel); state.selectedId = p && p.type !== "root" ? p.id : null; }
      }
      else if (e.altKey && e.key === "ArrowUp" && sel) { e.preventDefault(); moveBy(sel, -1); }
      else if (e.altKey && e.key === "ArrowDown" && sel) { e.preventDefault(); moveBy(sel, 1); }
      else if (e.key === "?") state.modal = { type: "keys" };
    }
    window.addEventListener("keydown", onKey);
    window.addEventListener("click", () => { state.contextMenu = null; ui.menu = null; });
    window.addEventListener("hb:save", (e) => saveVia((e.detail && e.detail.action) || "draft"));

    const togglePanel = (p) => { state.panel = state.panel === p || (p === "add" && state.panel === "library") ? null : p; };
    const editPanel = () => { state.panel = state.panel === "props" ? null : "props"; };
    const forceSave = () => { state.modal = null; saveVia("publish"); };
    const back = () => exitBuilder();
    const canSave = computed(() => host.connected && (host.dirty || state.dirty) && !host.saving);
    const inlineLink = () => { const url = window.prompt("Link address", "https://"); if (url) inlineCommand("createLink", url); };
    return { recovered, restoreDraft, dropDraft, inlineLink, state, boot, frame, ready, panelTitle, panelComp, panelKey, shownPanel, stage, stageStyle,
      frameStyle, frameWidth, scale, undo, redo, kind, viewUrl, canvasUrl, previews, inlineOn, inlineMode, inlineCommand, endInline,
      forceSave, back, togglePanel, editPanel, host, saveVia, publishDraft, openPreview, canSave, canvasTheme, setTheme };
  },
  template: `<div class="hb" :class="{ 'is-ready': ready }">
    <header class="hb-top">
      <div class="hb-top__cell hb-top__cell--add">
        <button type="button" class="hb-addbtn" :class="{ 'is-on': state.panel === 'add' || state.panel === 'library' }" @click="togglePanel('add')" title="Add elements">Add</button></div>
      <div class="hb-top__cell">
        <button type="button" class="hb-topbtn" :class="{ 'is-on': state.panel === 'props' }" @click="editPanel" :disabled="!state.selectedId" title="Edit the selected element"><HbIcon name="square-pen" :size="19"/></button></div>
      <div class="hb-top__fill"></div>
      <div class="hb-top__cell hb-top__cell--doc"><DocMenu/></div>
      <div class="hb-top__cell"><BreakpointMenu/></div>
      <div class="hb-top__cell hb-top__cell--group">
        <div class="hb-bps" v-seg role="radiogroup" aria-label="Light or dark mode">
          <button type="button" class="hb-bp" :class="{ 'is-on': canvasTheme === 'light' }" role="radio" :aria-checked="canvasTheme === 'light'" @click="setTheme('light')" title="Light mode"><HbIcon name="sun" :size="17"/></button>
          <button type="button" class="hb-bp" :class="{ 'is-on': canvasTheme === 'dark' }" role="radio" :aria-checked="canvasTheme === 'dark'" @click="setTheme('dark')" title="Dark mode"><HbIcon name="moon" :size="17"/></button>
        </div></div>
      <div class="hb-top__fill"></div>
      <div class="hb-top__cell hb-top__cell--group">
        <button type="button" class="hb-topbtn" @click="undo" :disabled="state.historyIndex <= 0" title="Undo (Ctrl Z)"><HbIcon name="undo-2" :size="19"/></button>
        <button type="button" class="hb-topbtn" @click="redo" :disabled="state.historyIndex >= state.history.length - 1" title="Redo (Ctrl Shift Z)"><HbIcon name="redo-2" :size="19"/></button></div>
      <div class="hb-top__cell hb-top__cell--group">
        <button type="button" class="hb-topbtn" :class="{ 'is-on': state.structureOpen }" @click="state.structureOpen = !state.structureOpen" title="Structure (Ctrl Shift L)"><HbIcon name="layers" :size="19"/></button>
        <MoreMenu :viewUrl="viewUrl"/>
        <button v-if="host.connected" type="button" class="hb-topbtn" @click="openPreview" title="Preview your unsaved changes in a new tab"><HbIcon name="play" :size="19"/></button></div>
      <div class="hb-top__cell hb-top__cell--save">
        <span class="hb-savestate" :class="{ 'is-unsaved': canSave }">{{ host.saving ? 'Saving…' : canSave ? 'Unsaved changes' : (host.hasDraft ? 'Draft saved' : '') }}</span>
        <button v-if="kind === 'page' && host.published" type="button" class="btn btn--sm" @click="saveVia('draft')" :disabled="!canSave" title="Keep the changes as a draft; the live page doesn't change">Save draft</button>
        <button v-if="host.hasDraft && !canSave && !host.saving" type="button" class="btn btn--primary btn--sm hb-savebtn" @click="publishDraft" title="Publish the saved draft as it is">Publish draft</button>
        <button v-else type="button" class="btn btn--primary btn--sm hb-savebtn" @click="saveVia('publish')" :disabled="!canSave">{{ kind === 'page' ? 'Publish' : 'Save' }}</button></div>
      <div class="hb-top__cell">
        <button type="button" class="hb-topbtn hb-exitbtn" @click="back" title="Back to the edit screen"><HbIcon name="log-out" :size="18"/><span>Exit</span></button></div>
    </header>
    <div class="hb-main" :class="{ 'has-structure': state.structureOpen, 'has-panel': !!state.panel }">
      <div class="hb-panel-wrap" :aria-hidden="!state.panel" :inert="!state.panel || null"><aside class="hb-panel" aria-label="Panel">
        <div v-if="shownPanel !== 'props'" class="hb-panel__head"><h3>{{ panelTitle }}</h3>
          <button type="button" class="hb-mini" @click="state.panel = null" title="Close"><HbIcon name="x" :size="15"/></button></div>
        <component :is="panelComp" v-if="ready" :key="panelKey"/>
      </aside></div>
      <main class="hb-stage" ref="stage" @click.self="state.selectedId = null">
        <div class="hb-stage__frame" :style="stageStyle">
          <iframe ref="frame" class="hb-canvas" :src="canvasUrl" title="Canvas" :style="frameStyle"></iframe>
        </div>
        <span class="hb-stage__size">{{ frameWidth }} px{{ scale < 1 ? ' at ' + Math.round(scale * 100) + '%' : '' }}</span>
      </main>
      <div class="hb-structure-wrap" :aria-hidden="!state.structureOpen"><StructurePanel v-if="ready"/></div>
    </div>
    <div v-if="inlineOn && inlineMode !== 'plain'" class="hb-inlinebar">
      <button type="button" @mousedown.prevent="inlineCommand('bold')"><b>B</b></button>
      <button type="button" @mousedown.prevent="inlineCommand('italic')"><i>I</i></button>
      <button type="button" @mousedown.prevent="inlineCommand('underline')"><u>U</u></button>
      <button type="button" @mousedown.prevent="inlineLink">Link</button>
      <button type="button" @mousedown.prevent="inlineCommand('unlink')">Unlink</button>
      <button type="button" @mousedown.prevent="inlineCommand('removeFormat')">Clear</button>
      <button type="button" class="is-done" @mousedown.prevent="endInline()">Done</button>
    </div>
    <div v-if="recovered" class="hb-recover" role="alert">
      <span>This browser kept changes that weren't saved ({{ new Date(recovered.time).toLocaleString() }}).</span>
      <button type="button" class="btn btn--primary btn--xs" @click="restoreDraft">Bring them back</button>
      <button type="button" class="btn btn--xs" @click="dropDraft">Discard</button>
    </div>
    <PopoutLayer v-if="ready"/>
    <ContextMenu/>
    <MediaModal v-if="state.modal && state.modal.type === 'media'" :key="'m' + state.modal.kind"/>
    <IconModal v-if="state.modal && state.modal.type === 'icon'"/>
    <DynamicModal v-if="state.modal && state.modal.type === 'dynamic'"/>
    <ExportImportModal v-if="state.modal && (state.modal.type === 'export' || state.modal.type === 'import')" :key="state.modal.type"/>
    <KeysModal v-if="state.modal && state.modal.type === 'keys'"/>
    <div v-if="state.modal && state.modal.type === 'conflict'" class="hb-modal"><div class="hb-modal__box">
      <div class="hb-modal__head"><h3>Saved elsewhere</h3></div>
      <div class="hb-modal__body"><p>{{ state.modal.message }}</p>
        <div class="hb-row"><button type="button" class="btn btn--danger" @click="forceSave">Save mine over it</button><button type="button" class="btn" @click="state.modal = null">Cancel</button></div></div>
    </div></div>
    <TransitionGroup tag="div" name="hb-toast" class="hb-toasts" aria-live="polite"><div v-for="t in state.toasts" :key="t.id" class="toast" :class="{ 'toast--error': t.isError }">{{ t.message }}</div></TransitionGroup>
  </div>`,
};

const app = createApp(App);
app.directive("seg", segDirective);
app.mount("#builder");
document.getElementById("builder").classList.remove("hb-loading");
window.HB = { state, redrawAll };
