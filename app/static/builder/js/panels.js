/* The builder's panels: Add, Structure, the selected element's properties,
   Global styles, the document's settings, History, Revisions, the design
   library, and the pickers (media, icons, dynamic data). */
import { BREAKPOINTS, isEmpty, isPlainObject } from "./compiler.js";
import { ControlRow, HbCollapse, HbIcon, icons, loadIcons, INPUTS } from "./controls.js";
import { LocationInput, PopupTriggersInput } from "./conditions.js";
import { startDrag, draggedType, labelOf, scrollIntoView, setGlobalCss } from "./canvas.js";
import {
  ancestors, api, boot, canContain, def, find, freshIds, goHistory, insert, newId, parentOf, propInherited, pushHistory,
  reindex, remove, selected, state, toast, writeProp, changed, addElement, clone, duplicate, copy, copyStyle, paste, pasteStyle, wrap,
  globalPalette,
} from "./store.js";
import { startRename, toggleHidden, ui } from "./chrome.js";
import { urls } from "./host.js";

const { defineComponent, computed, ref, reactive, watch, onMounted, nextTick, onBeforeUnmount } = window.Vue;

/* ———— Bindings ———— */
import { elementBinding, objectBinding, shown, HbNodes, PropsPanel, closePopouts } from "./props.js";
export { elementBinding, objectBinding, PropsPanel };

const visible = (ctl, binding) => shown(ctl, binding);

/* ———— Add ———— */
/* Breakdance's elements in the order its Add panel lists them, category by
   category; an element is placed by its label. Hyprweb's own come after
   them, by name. */
const ADD_ORDER = [
  "Section", "Columns", "Grid", "Column", "Div", "Heading", "Text", "Rich Text", "Text Link", "Button", "Image", "Video", "Icon",
  "Icon Boxes", "Icon Box", "Image Box", "Basic List", "Checkmark List", "Icon List", "Pricing Table", "Badge", "Blockquote",
  "Hover Swapper", "Stats Grid", "Business Hours", "Frequently Asked Questions", "Gallery", "Social Icons", "Star Rating", "Tooltip",
  "Fancy Divider", "Progress Bar", "Basic Slider", "Circle Counter", "Simple Counter", "Tabs", "Countdown Timer", "Lottie Animation",
  "Overlapped Images", "Pulse Dot", "Scrolling Image", "Image Accordion", "Logo List", "Dual Heading", "Animated Heading",
  "Simple Testimonial", "Fancy Testimonial", "Image Comparison", "Notification Bar", "Image Hover Card", "Image With Zoom", "Masker",
  "Table Of Contents", "Scroll Progress", "Back To Top", "Google Map", "Facebook Comments", "Facebook Like Button",
  "Facebook Page Plugin", "Facebook Post", "Facebook Share Button", "Facebook Video", "Twitter Button", "Twitter Embed Tweet",
  "Twitter Timeline", "Instagram Post", "Social Share Buttons",
  "Header Builder", "Menu Custom Dropdown", "Menu Dropdown", "Menu Builder", "Menu Link", "Menu Button", "Menu Custom Area",
  "Search Form", "Popup",
  "Content Toggle", "Fancy Container", "Tab Link", "Wrapper Link", "Code Block", "Advanced Tabs", "Tab Content", "Advanced Slider",
  "Advanced Slide", "Advanced Accordion", "Content Reveal", "Global Block",
  "Comment Form", "Comments List", "Post Meta", "Template Content Area", "Post Title", "Post Excerpt", "Post Content",
  "Post Featured Image", "Author", "Adjacent Posts", "Archive Title", "Post List", "Post Loop Builder", "Repeater Field",
  "Term Loop Builder", "Breadcrumbs",
  "Forgot Password Form", "Form Builder", "Login Form", "Register Form",
].map((n) => n.toLowerCase().replace(/[^a-z0-9]/g, ""));
// Blocks a popup can't show (TS Pro's page-only sections), left out there.
const HIDDEN_HERE = (boot.tspro && boot.tspro.hiddenTypes) || [];
const addRank = (d) => {
  const i = ADD_ORDER.indexOf(String(d.label || "").toLowerCase().replace(/[^a-z0-9]/g, ""));
  return i === -1 ? ADD_ORDER.length : i;
};

export const AddPanel = defineComponent({
  components: { HbIcon, HbCollapse },  // and LibraryPanel, below
  setup() {
    const q = ref("");
    const tab = computed(() => (state.panel === "library" ? "library" : "elements"));
    const setTab = (t) => { state.panel = t === "library" ? "library" : "add"; };
    const groups = computed(() => {
      const s = q.value.trim().toLowerCase();
      return state.categories.map((c) => ({
        ...c,
        items: Object.values(state.defs).filter((d) => d.category === c.id && !d.hidden && !HIDDEN_HERE.includes(d.type) &&
          (!s || d.label.toLowerCase().includes(s) || d.type.includes(s) || (d.keywords || "").includes(s)))
          // TS Pro's own blocks keep the old builder's order (d.order).
          .sort((a, b) => (a.order ?? addRank(a)) - (b.order ?? addRank(b)) || a.label.localeCompare(b.label)),
      })).filter((g) => g.items.length);
    });
    const isOpen = (g) => !!q.value.trim() || state.openSections["add:" + g.id] !== false;
    const toggle = (g) => { state.openSections["add:" + g.id] = !isOpen(g); };
    const down = (e, type) => startDrag(e, { kind: "new", type });
    const add = (type) => addElement(type);
    return { q, tab, setTab, groups, isOpen, toggle, down, add };
  },
  template: `<div class="hb-add">
    <div class="hb-add__top">
      <div class="hb-bar hb-add__tabs" v-seg role="tablist">
        <button type="button" role="tab" class="hb-bar__btn" :class="{ 'is-on': tab === 'elements' }" :aria-selected="tab === 'elements'" @click="setTab('elements')">Elements</button>
        <button type="button" role="tab" class="hb-bar__btn" :class="{ 'is-on': tab === 'library' }" :aria-selected="tab === 'library'" @click="setTab('library')">Library</button>
      </div>
      <label v-if="tab === 'elements'" class="hb-searchbox"><HbIcon name="search" :size="15"/><input v-model="q" placeholder="Search elements" aria-label="Search elements" autofocus></label>
    </div>
    <div v-if="tab === 'elements'" class="hb-panel__body hb-add__body">
      <section v-for="g in groups" :key="g.id" class="hb-sec" :class="{ 'is-open': isOpen(g) }">
        <button type="button" class="hb-sec__head" @click="toggle(g)" :aria-expanded="isOpen(g)"><span class="hb-sec__name">{{ g.label }}</span><HbIcon name="chevron-down" :size="14" class="hb-sec__caret"/></button>
        <HbCollapse><div v-if="isOpen(g)" class="hb-addlist">
          <button v-for="d in g.items" :key="d.type" type="button" class="hb-addel" @pointerdown="down($event, d.type)" @click="add(d.type)"
            :title="(d.description || d.label) + ': click to add, or drag onto the page'">
            <HbIcon :name="d.icon" :size="17"/><span>{{ d.label }}</span>
          </button>
        </div></HbCollapse>
      </section>
      <p v-if="!groups.length" class="hb-help hb-add__none">No element matches “{{ q }}”.</p>
    </div>
    <LibraryPanel v-else/>
  </div>`,
});

/* ———— Structure ———— */
const TreeNode = defineComponent({
  name: "TreeNode",
  props: ["node", "depth"],
  components: { HbIcon, HbCollapse },
  setup(props) {
    const d = computed(() => def(props.node.type) || { label: props.node.type, icon: "square" });
    const open = computed(() => !state.collapsed[props.node.id]);
    // A leaf's pill starts at its icon: the caret's slot (16px and the gap) moves outside it.
    const hasKids = computed(() => !!(props.node.children && props.node.children.length));
    const renaming = computed(() => ui.renaming === props.node.id);
    const toggle = () => { state.collapsed[props.node.id] = open.value; };
    const select = () => { state.selectedId = props.node.id; state.panel = "props"; scrollIntoView(props.node.id); };
    const down = (e) => { if (e.button === 0 && !renaming.value) startDrag(e, { kind: "move", id: props.node.id }); };
    const rename = (v) => {
      if (!renaming.value) return;
      ui.renaming = null;
      const val = v.trim();
      if (val === labelOf(props.node)) return;
      writeProp(props.node, "_label", val === d.value.label ? "" : val, { label: "Renamed" });
    };
    const cancel = () => { ui.renaming = null; };
    const hideToggle = () => toggleHidden(props.node.id);
    const ctx = (e) => { e.preventDefault(); state.selectedId = props.node.id; state.contextMenu = { id: props.node.id, x: e.clientX, y: e.clientY }; };
    const more = (e) => {
      const r = e.currentTarget.getBoundingClientRect();
      state.selectedId = props.node.id;
      state.contextMenu = { id: props.node.id, x: r.left, y: r.bottom + 2 };
    };
    return { d, open, hasKids, toggle, select, down, renaming, rename, cancel, labelOf, state, hideToggle, ctx, more, startRename };
  },
  template: `<li class="hb-tree__item">
    <div class="hb-tree__row" :data-tree-id="node.id" :class="{ 'is-selected': state.selectedId === node.id, 'is-hover': state.hoverId === node.id, 'is-hidden': state.hiddenInBuilder[node.id] }"
      :style="{ marginLeft: depth * 14 + (hasKids ? 0 : 22) + 'px' }" @click="select" @pointerdown="down" @mouseenter="state.hoverId = node.id" @mouseleave="state.hoverId = null"
      @dblclick.stop="startRename(node.id)" @contextmenu="ctx" :aria-selected="state.selectedId === node.id" role="treeitem" :aria-expanded="hasKids ? open : null">
      <button v-if="hasKids" type="button" class="hb-tree__caret" :class="{ 'is-open': open }" @click.stop="toggle" @pointerdown.stop
        :aria-label="open ? 'Fold' : 'Unfold'"><HbIcon name="chevron-right" :size="13"/></button>
      <HbIcon :name="d.icon" :size="15"/>
      <input v-if="renaming" class="hb-input hb-tree__rename" :value="labelOf(node)" @blur="rename($event.target.value)" @keydown.enter="$event.target.blur()"
        @keydown.esc.stop="cancel" @pointerdown.stop @click.stop v-focus aria-label="Name in Structure">
      <span v-else class="hb-tree__label">{{ labelOf(node) }}</span>
      <button type="button" class="hb-tree__act hb-tree__eye" @click.stop="hideToggle" @pointerdown.stop
        :title="state.hiddenInBuilder[node.id] ? 'Show in the builder' : 'Hide in the builder only'"><HbIcon :name="state.hiddenInBuilder[node.id] ? 'eye-off' : 'eye'" :size="14"/></button>
      <button type="button" class="hb-tree__act" @click.stop="more" @pointerdown.stop title="More"><HbIcon name="ellipsis" :size="14"/></button>
    </div>
    <HbCollapse><ul v-if="open && node.children && node.children.length" class="hb-tree__list" role="group">
      <TreeNode v-for="c in node.children" :key="c.id" :node="c" :depth="depth + 1"/>
    </ul></HbCollapse>
  </li>`,
  directives: { focus: { mounted(el) { el.focus(); el.select(); } } },
});

export const StructurePanel = defineComponent({
  components: { TreeNode, HbIcon },
  setup() {
    const marker = ref(null);
    // Dropping onto the tree: before, after or inside a row.
    window.HB_TREE_DROP = (x, y, source) => {
      if (x === null) { marker.value = null; return null; }
      const el = document.elementFromPoint(x, y);
      const row = el && el.closest("[data-tree-id]");
      if (!row) { marker.value = null; return null; }
      const id = row.getAttribute("data-tree-id");
      const node = find(id);
      const type = draggedType(source);
      if (source.kind === "move" && (source.id === id || ancestors(id).some((a) => a.id === source.id))) { marker.value = null; return null; }
      const r = row.getBoundingClientRect();
      const rel = (y - r.top) / r.height;
      const d = def(node.type);
      const parent = parentOf(id);
      let drop = null;
      if (d && d.container && !d.ssr && rel > 0.3 && rel < 0.7 && canContain(node.type, type)) {
        drop = { parentId: id, idx: node.children.length, mark: { id, where: "inside" } };
      } else if (parent && canContain(parent.type, type)) {
        const after = rel >= 0.5;
        drop = { parentId: parent.type === "root" ? null : parent.id, idx: parent.children.indexOf(node) + (after ? 1 : 0), mark: { id, where: after ? "after" : "before" } };
      }
      marker.value = drop ? drop.mark : null;
      return drop;
    };
    watch(marker, (m) => {
      document.querySelectorAll(".hb-tree__row.is-drop-before, .hb-tree__row.is-drop-after, .hb-tree__row.is-drop-inside")
        .forEach((r) => r.classList.remove("is-drop-before", "is-drop-after", "is-drop-inside"));
      if (m) {
        const row = document.querySelector(`[data-tree-id="${m.id}"]`);
        if (row) row.classList.add("is-drop-" + m.where);
      }
    });
    // What is selected on the canvas shows in the tree: its ancestors unfold
    // and its row scrolls into view.
    watch(() => state.selectedId, async (id) => {
      if (!id || !find(id)) return;
      for (const a of ancestors(id)) if (state.collapsed[a.id]) state.collapsed[a.id] = false;
      await nextTick();
      setTimeout(() => {
        const row = document.querySelector(`.hb-structure [data-tree-id="${id}"]`);
        if (row) row.scrollIntoView({ block: "nearest", behavior: "smooth" });
      }, 60);
    });
    const each = (fn) => { const walk = (n) => { for (const c of n.children || []) { if (c.children && c.children.length) fn(c); walk(c); } }; walk(state.tree); };
    const collapseAll = () => each((n) => { state.collapsed[n.id] = true; });
    const expandAll = () => each((n) => { state.collapsed[n.id] = false; });
    return { state, collapseAll, expandAll };
  },
  template: `<aside class="hb-structure" aria-label="Structure">
    <div class="hb-panel__head"><h3>Structure</h3>
      <button type="button" class="hb-mini" title="Unfold all" @click="expandAll"><HbIcon name="chevrons-up-down" :size="15"/></button>
      <button type="button" class="hb-mini" title="Fold all" @click="collapseAll"><HbIcon name="chevrons-down-up" :size="15"/></button>
      <button type="button" class="hb-mini" title="Close" @click="state.structureOpen = false"><HbIcon name="x" :size="15"/></button></div>
    <p v-if="!state.tree.children.length" class="hb-help hb-structure__empty">Nothing here yet. Add a section to start.</p>
    <ul class="hb-tree__list hb-tree" role="tree">
      <TreeNode v-for="c in state.tree.children" :key="c.id" :node="c" :depth="0"/>
    </ul>
  </aside>`,
});

/* ———— Global settings ———— */
/* Breakdance's Global Settings: the tree in builder/schema/global.json
   (boot.styleControls), laid out like an element's panel and edited by
   path in state.styles. The canvas gets the stylesheet from the server. */
let stylesTimer = null;
export function stylesChanged() {
  state.stylesDirty = true;
  state.dirty = true;
  clearTimeout(stylesTimer);
  stylesTimer = setTimeout(async () => {
    try {
      const data = await api("POST", urls.styles, { styles: state.styles });
      setGlobalCss(data.css, data.fonts_url);
    } catch (err) { toast(err.message, true); }
  }, 120);
}

const nextId = (taken, prefix) => {
  let n = 1;
  while (taken.has(`${prefix}-${n}`)) n++;
  return `${prefix}-${n}`;
};
const without = (list, i) => { const l = list.slice(); l.splice(i, 1); return l; };
const moved = (list, i, d) => {
  const j = i + d;
  if (j < 0 || j >= list.length) return list;
  const l = list.slice();
  const [x] = l.splice(i, 1);
  l.splice(j, 0, x);
  return l;
};

/* Colors > Palette: named colors (or gradients), each used as
   var(--hw-color-<id>). */
const GlobalColorsInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  components: { ControlRow },
  setup(props, ctx) {
    const list = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []));
    const put = (l) => ctx.emit("update:modelValue", l);
    const gradient = computed(() => !!props.ctl.gradient);
    const add = () => {
      const taken = new Set(globalPalette().map((c) => c.id));
      const id = nextId(taken, gradient.value ? "gradient" : "color");
      const n = id.split("-").pop();
      put([...list.value, gradient.value
        ? { id, name: "Gradient " + n, value: "linear-gradient(90deg, #3b82f6 0%, #db2777 100%)" }
        : { id, name: "Color " + n, value: "#888888" }]);
    };
    const update = (i, k, v) => put(list.value.map((c, j) => (j === i ? Object.assign({}, c, { [k]: v }) : c)));
    const rowBinding = (i) => ({
      raw: (k) => (list.value[i] || {})[k],
      get: (k) => (list.value[i] || {})[k],
      set: (k, v) => update(i, k, v),
      inherited: () => undefined,
    });
    const valueCtl = computed(() => ({ key: "value", label: "", type: gradient.value ? "gradient" : "color", layout: gradient.value ? "vertical" : "inline" }));
    return { list, add, update, del: (i) => put(without(list.value, i)), rowBinding, valueCtl, gradient };
  },
  template: `<div class="hb-repeater">
    <div v-for="(c, i) in list" :key="c.id" :class="gradient ? 'hb-rep hb-rep__body' : 'hb-colorrow'">
      <div v-if="gradient" class="hb-row"><input class="hb-input" :value="c.name" :title="'var(--hw-color-' + c.id + ')'" @change="update(i, 'name', $event.target.value)">
        <button type="button" class="hb-mini" title="Remove" @click="del(i)">✕</button></div>
      <input v-else class="hb-input" :value="c.name" :title="'var(--hw-color-' + c.id + ')'" @change="update(i, 'name', $event.target.value)">
      <ControlRow :ctl="valueCtl" :binding="rowBinding(i)" :bare="true"/>
      <button v-if="!gradient" type="button" class="hb-mini" title="Remove" @click="del(i)">✕</button>
    </div>
    <button type="button" class="btn btn--xs" @click="add">{{ gradient ? 'Add Gradient' : 'Add Color' }}</button>
  </div>`,
});

/* Typography > Presets: each preset's name and typography, which elements'
   typography can pick (var(--hw-typo-<id>-...)). */
const TypographyPresetsInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  components: { ControlRow },
  setup(props, ctx) {
    const list = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []));
    const put = (l) => ctx.emit("update:modelValue", l);
    const open = ref(-1);
    const add = () => {
      const id = nextId(new Set(list.value.map((p) => (p.preset || {}).id)), "preset");
      open.value = list.value.length;
      put([...list.value, { preset: { id, label: "Preset " + id.split("-").pop() }, custom: {} }]);
    };
    const rename = (i, label) => put(list.value.map((p, j) => (j === i ? Object.assign({}, p, { preset: Object.assign({}, p.preset, { label }) }) : p)));
    const mv = (i, d) => { put(moved(list.value, i, d)); if (open.value === i) open.value = i + d; };
    const del = (i) => { put(without(list.value, i)); open.value = -1; };
    const binding = (i) => objectBinding(() => list.value[i] || {}, () => put(list.value.slice()));
    const typoCtl = { key: "custom", path: "custom", label: "Typography", type: "typography", responsive: true, layout: "vertical" };
    return { list, open, add, rename, mv, del, binding, typoCtl };
  },
  template: `<div class="hb-repeater">
    <div v-for="(p, i) in list" :key="(p.preset || {}).id || i" class="hb-rep" :class="{ 'is-open': open === i }">
      <div class="hb-rep__head" @click="open = open === i ? -1 : i">
        <span class="hb-rep__title">{{ (p.preset || {}).label || 'Preset' }}</span>
        <button type="button" class="hb-mini" @click.stop="mv(i, -1)" title="Up">↑</button>
        <button type="button" class="hb-mini" @click.stop="mv(i, 1)" title="Down">↓</button>
        <button type="button" class="hb-mini" @click.stop="del(i)" title="Delete">✕</button>
      </div>
      <div v-if="open === i" class="hb-rep__body">
        <div class="hb-ctl hb-ctl--vertical is-wide"><div class="hb-ctl__head"><span class="hb-ctl__label">Preset Name</span></div>
          <input class="hb-input" :value="(p.preset || {}).label" @change="rename(i, $event.target.value)"></div>
        <ControlRow :ctl="typoCtl" :binding="binding(i)" :bare="true"/>
        <p class="hb-help">Class: .hw-text-{{ (p.preset || {}).id }}</p>
      </div>
    </div>
    <button type="button" class="btn btn--xs" @click="add">Add Preset</button>
  </div>`,
});

/* Typography > Custom Fonts: font files uploaded to the media library. */
const CustomFontsInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const list = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []));
    const add = async () => {
      const m = await new Promise((resolve) => { state.modal = { type: "media", kind: "font", resolve }; });
      if (!m) return;
      const family = prompt("Font family name", m.original_name ? m.original_name.replace(/\.[a-z0-9]+$/i, "") : "My font");
      if (!family) return;
      ctx.emit("update:modelValue", [...list.value, { family, url: m.url, weight: "100 900", style: "normal" }]);
    };
    return { list, add, del: (i) => ctx.emit("update:modelValue", without(list.value, i)) };
  },
  template: `<div class="hb-repeater">
    <div v-for="(f, i) in list" :key="i" class="hb-row"><span>{{ f.family }}</span>
      <button type="button" class="hb-mini" title="Remove" @click="del(i)">✕</button></div>
    <button type="button" class="btn btn--xs" @click="add">Upload Font</button>
  </div>`,
});

/* Classes: global classes, each styled with the Wrapper's sections
   (boot.classControls) and given to elements in Settings > Advanced. */
const GlobalClassesInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  components: { HbNodes },
  setup(props, ctx) {
    const list = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []));
    const put = (l) => ctx.emit("update:modelValue", l);
    const sel = ref(null);
    const cls = computed(() => list.value.find((c) => c.name === sel.value));
    const add = () => {
      const name = prompt("Class name (letters, digits, - and _)", "card");
      if (!name || !/^-?[_a-zA-Z][_a-zA-Z0-9-]*$/.test(name)) return;
      if (list.value.find((c) => c.name === name)) { toast("That class exists", true); return; }
      put([...list.value, { name, v: 2, props: {} }]);
      sel.value = name;
    };
    const del = () => { put(list.value.filter((c) => c !== cls.value)); sel.value = null; };
    const binding = computed(() => {
      const c = cls.value;
      if (!c) return null;
      return objectBinding(() => { if (!isPlainObject(c.props)) c.props = {}; return c.props; }, () => put(list.value.slice()));
    });
    return { list, sel, cls, add, del, binding, nodes: boot.classControls || [] };
  },
  template: `<div class="hb-classes">
    <p class="hb-help">Style a class once and give it to any element (Settings › Advanced › Classes).</p>
    <div class="hb-chips"><button v-for="c in list" :key="c.name" type="button" class="hb-chip" :class="{ 'is-on': sel === c.name }" @click="sel = sel === c.name ? null : c.name">.{{ c.name }}</button></div>
    <button type="button" class="btn btn--xs" @click="add">Add Class</button>
    <div v-if="cls && binding" class="hb-classedit">
      <div class="hb-row"><strong>.{{ cls.name }}</strong><button type="button" class="btn btn--xs btn--danger" @click="del">Delete</button></div>
      <HbNodes :nodes="nodes" :binding="binding" :level="1" :popLevel="0" :tabKey="'class:' + cls.name"/>
    </div>
  </div>`,
});

Object.assign(INPUTS, { global_colors: GlobalColorsInput, typography_presets: TypographyPresetsInput,
  custom_fonts: CustomFontsInput, global_classes: GlobalClassesInput });

export const StylesPanel = defineComponent({
  components: { HbNodes },
  setup() {
    const binding = objectBinding(() => state.styles, () => stylesChanged());
    onBeforeUnmount(() => closePopouts());
    return { nodes: boot.styleControls || [], binding };
  },
  template: `<div class="hb-panel__body hb-styles">
    <p class="hb-help">Global settings apply across the whole site. Elements and classes override them.</p>
    <HbNodes :nodes="nodes" :binding="binding" :level="0" :popLevel="0" tabKey="global:content"/>
  </div>`,
});

/* ———— Document settings ———— */
export const DocPanel = defineComponent({
  components: { ControlRow, LocationInput, PopupTriggersInput },
  setup() {
    const doc = state.doc;
    doc.settings = doc.settings || {};
    const sb = objectBinding(() => doc.settings, () => { state.dirty = true; }, { responsiveKeys: false });
    const kind = doc.kind;
    // Location, triggers and limits (conditions.js) send what changed.
    const setMany = (patch) => {
      for (const [k, v] of Object.entries(patch)) {
        if (v === null || v === undefined) delete doc.settings[k]; else doc.settings[k] = v;
      }
      state.dirty = true;
    };
    const isHome = ref(boot.site.homepage_id === doc.id);
    const setHome = async (on) => {
      try {
        const data = await api("PATCH", `/api/v1/documents/${doc.id}`, { is_home: on });
        state.savedAt = data.document.updated_at;
        isHome.value = on;
        boot.site.homepage_id = on ? doc.id : null;
        toast(on ? "This page is now the homepage" : "This page is no longer the homepage");
      } catch (err) { toast(err.message, true); }
    };
    const docChanged = () => { state.dirty = true; };
    return { doc, sb, kind, setMany, isHome, setHome, docChanged, boot, state };
  },
  template: `<div class="hb-panel__body hb-docset">
    <label class="hb-ctl is-wide"><span class="hb-ctl__label">Title</span><input class="hb-input" v-model="doc.title" @input="docChanged"></label>
    <template v-if="kind === 'page'">
      <label class="hb-ctl is-wide"><span class="hb-ctl__label">Address</span><input class="hb-input" v-model="doc.slug" @input="docChanged" spellcheck="false"><span class="hb-help">{{ doc.url }}</span></label>
      <label class="hb-ctl is-wide"><span class="hb-ctl__label">Parent page</span><select class="hb-input" v-model="doc.parent_id" @change="docChanged"><option :value="null">None</option>
        <option v-for="p in boot.pages.filter((x) => x.id !== doc.id)" :key="p.id" :value="p.id">{{ p.title }}</option></select></label>
      <label class="hb-ctl"><span class="hb-ctl__label">Published</span><input class="switch" type="checkbox" :checked="doc.status === 'published'" @change="doc.status = $event.target.checked ? 'published' : 'draft'; docChanged()"></label>
      <label class="hb-ctl"><span class="hb-ctl__label">Homepage</span><input class="switch" type="checkbox" :checked="isHome" @change="setHome($event.target.checked)"></label>
      <h4 class="hb-label">Search and sharing</h4>
      <ControlRow :ctl="{ key: 'meta_title', label: 'Title for search engines', type: 'text' }" :binding="sb"/>
      <ControlRow :ctl="{ key: 'meta_description', label: 'Description', type: 'textarea' }" :binding="sb"/>
      <ControlRow :ctl="{ key: 'og_image', label: 'Image when shared', type: 'text', placeholder: '/media/…' }" :binding="sb"/>
      <ControlRow :ctl="{ key: 'canonical_url', label: 'Canonical address', type: 'text' }" :binding="sb"/>
      <ControlRow :ctl="{ key: 'noindex', label: 'Hide from search engines', type: 'toggle' }" :binding="sb"/>
      <h4 class="hb-label">Around the page</h4>
      <label class="hb-ctl is-wide"><span class="hb-ctl__label">Header</span><select class="hb-input" :value="doc.settings.header || ''" @change="doc.settings.header = $event.target.value; docChanged()">
        <option value="">The one its rules choose</option><option value="none">No header</option><option v-for="x in boot.headers" :key="x.id" :value="String(x.id)">{{ x.title }}</option></select></label>
      <label class="hb-ctl is-wide"><span class="hb-ctl__label">Footer</span><select class="hb-input" :value="doc.settings.footer || ''" @change="doc.settings.footer = $event.target.value; docChanged()">
        <option value="">The one its rules choose</option><option value="none">No footer</option><option v-for="x in boot.footers" :key="x.id" :value="String(x.id)">{{ x.title }}</option></select></label>
    </template>
    <template v-if="['header', 'footer', 'template', 'popup'].includes(kind)">
      <h4 class="hb-label">Where it applies</h4>
      <LocationInput :settings="doc.settings" :kind="kind" @change="setMany"/>
    </template>
    <template v-if="kind === 'header'">
      <h4 class="hb-label">Behavior</h4>
      <ControlRow :ctl="{ key: 'sticky', label: 'Stays at the top when scrolling', type: 'toggle' }" :binding="sb"/>
      <ControlRow :ctl="{ key: 'overlay', label: 'Over the page (transparent header)', type: 'toggle' }" :binding="sb"/>
      <ControlRow :ctl="{ key: 'hide_on_scroll', label: 'Hide while scrolling down', type: 'toggle' }" :binding="sb"/>
      <ControlRow :ctl="{ key: 'sticky_background', label: 'Background once scrolled', type: 'color' }" :binding="sb"/>
      <ControlRow :ctl="{ key: 'sticky_shadow', label: 'Shadow once scrolled', type: 'toggle' }" :binding="sb"/>
    </template>
    <template v-if="kind === 'popup'">
      <h4 class="hb-label">Opens when</h4>
      <PopupTriggersInput :settings="doc.settings" @change="setMany"/>
      <p class="hb-help">How it looks and closes: select the Popup element.</p>
    </template>
    <template v-if="kind === 'template'">
      <h4 class="hb-label">Preview with</h4>
      <p class="hb-help">Dynamic data in the builder shows this post or entry.</p>
    </template>
    <h4 class="hb-label">Code for this {{ boot.kinds[kind].toLowerCase() }}</h4>
    <ControlRow :ctl="{ key: 'custom_css', label: 'CSS', type: 'code', lang: 'css' }" :binding="sb"/>
    <ControlRow :ctl="{ key: 'custom_js', label: 'JavaScript', type: 'code', lang: 'js', help: 'Runs after the page loads.' }" :binding="sb"/>
    <ControlRow :ctl="{ key: 'head_code', label: 'In <head>', type: 'code', lang: 'html' }" :binding="sb"/>
  </div>`,
});

/* ———— History and revisions ———— */
export const HistoryPanel = defineComponent({
  setup() {
    const ago = (t) => { const s = Math.round((Date.now() - t) / 1000); return s < 60 ? `${s}s ago` : `${Math.round(s / 60)}m ago`; };
    return { state, goHistory, ago };
  },
  template: `<div class="hb-panel__body">
    <p class="hb-help">Every change since the builder opened. Click one to go back to it.</p>
    <ol class="hb-history">
      <li v-for="(h, i) in state.history.slice().reverse()" :key="state.history.length - 1 - i"
        :class="{ 'is-current': state.history.length - 1 - i === state.historyIndex, 'is-future': state.history.length - 1 - i > state.historyIndex }">
        <button type="button" @click="goHistory(state.history.length - 1 - i)"><span>{{ h.label }}</span><span class="hb-sub">{{ ago(h.time) }}</span></button>
      </li>
    </ol>
  </div>`,
});

export const RevisionsPanel = defineComponent({
  setup() {
    const list = ref(null);
    const load = async () => {
      try { list.value = (await api("GET", `/api/v1/documents/${state.doc.id}/revisions`)).revisions; } catch (err) { toast(err.message, true); }
    };
    onMounted(load);
    const restore = async (r) => {
      const data = await api("GET", `/api/v1/documents/${state.doc.id}/revisions/${r.id}`);
      state.tree = data.revision.tree;
      reindex();
      state.selectedId = null;
      pushHistory("Loaded the version of " + new Date(r.created_at).toLocaleString());
      changed(null, true);
      toast("Loaded. Save to keep it.");
    };
    const when = (iso) => new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
    return { list, restore, when };
  },
  template: `<div class="hb-panel__body">
    <p class="hb-help">A version is kept every time this is saved. Loading one puts it in the builder; nothing changes on the site until you save.</p>
    <p v-if="list === null" class="hb-help">Loading…</p>
    <p v-else-if="!list.length" class="hb-help">No earlier versions yet.</p>
    <ul class="hb-revs"><li v-for="r in list" :key="r.id"><div><strong>{{ when(r.created_at) }}</strong><span class="hb-sub">{{ r.created_by }} · {{ r.elements }} elements{{ r.note ? ' · ' + r.note : '' }}</span></div>
      <button type="button" class="btn btn--xs" @click="restore(r)">Load</button></li></ul>
  </div>`,
});

/* ———— Design library ———— */
// Each item's elements load once; every use gets them with fresh ids.
const libraryTrees = new Map();
function loadLibraryItem(item) {
  if (!libraryTrees.has(item.id)) {
    libraryTrees.set(item.id, api("GET", urls.library + item.id).then((data) => {
      const tree = data.item.tree;
      return tree.type === "root" ? tree.children : [tree];
    }).catch((err) => { libraryTrees.delete(item.id); throw err; }));
  }
  return libraryTrees.get(item.id).then((nodes) => nodes.map(freshIds));
}

export const LibraryPanel = defineComponent({
  setup() {
    const cat = ref("");
    const items = boot.library;
    const cats = [...new Set(items.map((i) => i.category))];
    const shown = computed(() => items.filter((i) => !cat.value || i.category === cat.value));
    const blocks = boot.blocks;
    // Dragging an item drops it where it is let go; loading starts at once.
    const down = (e, item) => {
      if (e.button !== 0) return;
      loadLibraryItem(item).catch(() => {});
      startDrag(e, { kind: "library", type: item.type || "section", label: item.title, load: () => loadLibraryItem(item) });
    };
    const insertItem = async (item) => {
      const nodes = await loadLibraryItem(item);
      let first = null;
      for (const fresh of nodes) {
        reindex();
        const sel = selected();
        let idx = state.tree.children.length;
        if (sel) {
          let top = sel;
          while (parentOf(top.id) && parentOf(top.id).type !== "root") top = parentOf(top.id);
          idx = state.tree.children.indexOf(top) + 1;
        }
        insert(fresh, null, idx, "Added");
        first = first || fresh;
        state.selectedId = fresh.id;
      }
      if (first) { state.panel = "props"; scrollIntoView(first.id); }
    };
    const insertBlock = (b, linked) => {
      if (linked) {
        const node = { id: newId(), type: "global_block", props: { block: b.id }, children: [] };
        const sel = selected();
        const p = sel ? parentOf(sel.id) : null;
        insert(node, p && p.type !== "root" ? p.id : null, p ? p.children.indexOf(sel) + 1 : state.tree.children.length);
        state.selectedId = node.id;
      } else {
        api("GET", `/api/v1/documents/${b.id}`).then((d) => {
          for (const n of d.document.tree.children) { const f = freshIds(n); reindex(); insert(f, null, state.tree.children.length, "Added"); }
        });
      }
    };
    return { cat, cats, shown, insertItem, down, blocks, insertBlock, libraryUrl: urls.library };
  },
  template: `<div class="hb-panel__body">
    <div class="hb-chips"><button type="button" class="hb-chip" :class="{ 'is-on': !cat }" @click="cat = ''">All</button>
      <button v-for="c in cats" :key="c" type="button" class="hb-chip" :class="{ 'is-on': cat === c }" @click="cat = c">{{ c }}</button>
      </div>
    <template v-if="cat === '__blocks'">
      <p class="hb-help">A global block placed here stays linked: change it once under Templates › Global blocks and it changes everywhere. A copy can be changed on this page alone.</p>
      <div v-for="b in blocks" :key="b.id" class="hb-libblock"><strong>{{ b.title }}</strong>
        <div class="hb-row"><button type="button" class="btn btn--xs" @click="insertBlock(b, true)">Place it</button><button type="button" class="btn btn--xs btn--quiet" @click="insertBlock(b, false)">Insert a copy</button></div></div>
      <p v-if="!blocks.length" class="hb-help">No global blocks yet. Right-click an element and choose Save as a global block.</p>
    </template>
    <div v-else class="hb-libgrid">
      <button v-for="it in shown" :key="it.id" type="button" class="hb-libitem" @pointerdown="down($event, it)" @click="insertItem(it)"
        :title="(it.description ? it.description + ' ' : '') + 'Click to add, or drag onto the page.'">
        <span class="hb-libitem__frame"><iframe :src="libraryUrl + it.id + '/preview'" loading="lazy" tabindex="-1" title=""></iframe></span>
        <span class="hb-libitem__name">{{ it.title }}</span></button>
    </div>
  </div>`,
});

// The Add panel's Library tab.
AddPanel.components.LibraryPanel = LibraryPanel;

/* ———— Pickers ———— */
export const MediaModal = defineComponent({
  setup() {
    const items = ref(null);
    const q = ref("");
    const busy = ref(false);
    const kind = computed(() => (state.modal && state.modal.kind) || "image");
    const load = async () => {
      const data = await api("GET", urls.media + "?kind=" + (["font", "video", "json"].includes(kind.value) ? kind.value : "image"));
      items.value = data.media;
    };
    onMounted(load);
    const shown = computed(() => (items.value || []).filter((m) => !q.value || (m.original_name || "").toLowerCase().includes(q.value.toLowerCase())));
    const choose = (m) => { const r = state.modal.resolve; state.modal = null; r(m); };
    const cancel = () => { const r = state.modal.resolve; state.modal = null; r(null); };
    const upload = async (e) => {
      const files = [...e.target.files];
      busy.value = true;
      try {
        for (const f of files) {
          const fd = new FormData();
          fd.append("file", f);
          const resp = await fetch(urls.media, { method: "POST", body: fd, headers: { "X-CSRFToken": document.querySelector('meta[name="csrf"]').content, Accept: "application/json" } });
          const data = await resp.json();
          if (!resp.ok) throw new Error(data.error || "The upload failed.");
          if (files.length === 1) return choose(data.media);
        }
        await load();
      } catch (err) { toast(err.message, true); } finally { busy.value = false; e.target.value = ""; }
    };
    return { items, q, shown, choose, cancel, upload, busy, kind };
  },
  template: `<div class="hb-modal" @click.self="cancel"><div class="hb-modal__box hb-modal__box--wide">
    <div class="hb-modal__head"><h3>{{ kind === 'font' ? 'Choose a font file' : kind === 'video' ? 'Choose a video' : 'Choose an image' }}</h3>
      <input class="hb-input" v-model="q" placeholder="Search">
      <label class="btn btn--primary btn--xs"><input type="file" hidden :accept="kind === 'font' ? '.woff2,.woff,.ttf,.otf' : kind === 'video' ? 'video/mp4,video/webm,video/quicktime,video/ogg' : 'image/*'" multiple @change="upload">{{ busy ? 'Uploading…' : 'Upload' }}</label>
      <button type="button" class="iconbtn" @click="cancel" aria-label="Close">✕</button></div>
    <div class="hb-media">
      <p v-if="items === null" class="hb-help">Loading…</p>
      <p v-else-if="!shown.length" class="hb-help">Nothing here yet. Upload something.</p>
      <button v-for="m in shown" :key="m.id" type="button" class="hb-media__item" @click="choose(m)">
        <img v-if="m.kind === 'image'" :src="m.url" :alt="m.alt" loading="lazy"><video v-else-if="m.kind === 'video'" :src="m.url" preload="metadata" muted></video><span v-else class="hb-media__font">Aa</span>
        <span class="hb-media__name">{{ m.original_name }}</span></button>
    </div>
  </div></div>`,
});

export const IconModal = defineComponent({
  setup() {
    const q = ref("");
    const set = ref("lucide");
    onMounted(loadIcons);
    const found = computed(() => {
      const src = set.value === "brands" ? icons.brands : icons.lucide;
      if (!src) return [];
      const s = q.value.trim().toLowerCase();
      const out = [];
      for (const [name, i] of Object.entries(src)) {
        if (!s || name.includes(s) || (i.t || "").includes(s)) out.push([name, i]);
        if (out.length > 240) break;
      }
      return out;
    });
    const svg = (i) => set.value === "brands"
      ? `<svg viewBox="0 0 24 24" fill="currentColor">${i.s}</svg>`
      : `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${i.s}</svg>`;
    const choose = ([name, i]) => {
      const r = state.modal.resolve;
      state.modal = null;
      r({ name: `${set.value}:${name}`, svg: i.s, kind: set.value === "brands" ? "fill" : "stroke" });
    };
    const upload = async () => {
      const m = await new Promise((resolve) => { const prev = state.modal.resolve; state.modal = { type: "media", kind: "image", resolve: (x) => { resolve(x); state.modal = null; prev(x ? { name: "upload", url: x.url } : null); } }; });
      return m;
    };
    const cancel = () => { const r = state.modal.resolve; state.modal = null; r(null); };
    return { q, set, found, svg, choose, cancel, upload };
  },
  template: `<div class="hb-modal" @click.self="cancel"><div class="hb-modal__box hb-modal__box--wide">
    <div class="hb-modal__head"><h3>Choose an icon</h3>
      <div class="hb-bar" v-seg><button type="button" class="hb-bar__btn" :class="{ 'is-on': set === 'lucide' }" @click="set = 'lucide'">Icons</button><button type="button" class="hb-bar__btn" :class="{ 'is-on': set === 'brands' }" @click="set = 'brands'">Brands</button></div>
      <input class="hb-input" v-model="q" placeholder="Search icons" autofocus>
      <button type="button" class="btn btn--xs" @click="upload">Use an image</button>
      <button type="button" class="iconbtn" @click="cancel" aria-label="Close">✕</button></div>
    <div class="hb-icons"><button v-for="it in found" :key="it[0]" type="button" class="hb-icons__item" :title="it[0]" @click="choose(it)"><span v-html="svg(it[1])"></span></button></div>
  </div></div>`,
});

export { DynamicModal } from "./dynui.js";

/* ———— The context menu ———— */
export const ContextMenu = defineComponent({
  components: { HbIcon },
  setup() {
    const m = computed(() => state.contextMenu);
    const node = computed(() => (m.value ? find(m.value.id) : null));
    const d = computed(() => (node.value ? def(node.value.type) : null));
    const parent = computed(() => (node.value ? parentOf(node.value.id) : null));
    const canWrap = computed(() => !!(parent.value && canContain(parent.value.type, "div") && canContain("div", node.value.type)));
    const hasParent = computed(() => !!(parent.value && parent.value.type !== "root"));
    // Kept inside the window.
    const pos = computed(() => ({
      left: Math.max(8, Math.min(m.value.x, window.innerWidth - 248)) + "px",
      top: Math.max(8, Math.min(m.value.y, window.innerHeight - 470)) + "px",
    }));
    const run = async (act) => {
      const id = m.value.id;
      state.contextMenu = null;
      if (act === "copy") copy(id);
      else if (act === "paste") paste(id, false);
      else if (act === "paste_inside") paste(id, true);
      else if (act === "copy_style") copyStyle(id);
      else if (act === "paste_style") pasteStyle(id);
      else if (act === "duplicate") duplicate(id);
      else if (act === "wrap") wrap(id, "div");
      else if (act === "delete") remove(id);
      else if (act === "rename") startRename(id);
      else if (act === "hide") toggleHidden(id);
      else if (act === "parent") { const p = parentOf(id); if (p && p.type !== "root") state.selectedId = p.id; }
      else if (act === "block") window.dispatchEvent(new CustomEvent("hb:action", { detail: { act: "save_block", id } }));
      else if (act === "json") {
        try { await navigator.clipboard.writeText(JSON.stringify(find(id), null, 2)); toast("Copied as JSON"); } catch (_) { toast("Couldn't copy", true); }
      }
    };
    return { m, node, d, run, pos, canWrap, hasParent, state, labelOf };
  },
  template: `<div v-if="m && node" class="hb-ctxmenu" :style="pos" @click.stop @contextmenu.prevent role="menu">
    <div class="menupop-head">{{ labelOf(node) }}</div>
    <button type="button" class="menuopt" role="menuitem" @click="run('rename')"><span>Rename</span><kbd>F2</kbd></button>
    <button type="button" class="menuopt" role="menuitem" @click="run('duplicate')"><span>Duplicate</span><kbd>Ctrl D</kbd></button>
    <div class="hb-dropdown__sep"></div>
    <button type="button" class="menuopt" role="menuitem" @click="run('copy')"><span>Copy</span><kbd>Ctrl C</kbd></button>
    <button type="button" class="menuopt" role="menuitem" @click="run('paste')"><span>Paste after</span><kbd>Ctrl V</kbd></button>
    <button v-if="d && d.container" type="button" class="menuopt" role="menuitem" @click="run('paste_inside')"><span>Paste inside</span></button>
    <button type="button" class="menuopt" role="menuitem" @click="run('copy_style')"><span>Copy style</span><kbd>Ctrl ⇧ C</kbd></button>
    <button type="button" class="menuopt" role="menuitem" @click="run('paste_style')"><span>Paste style</span><kbd>Ctrl ⇧ V</kbd></button>
    <div class="hb-dropdown__sep"></div>
    <button v-if="canWrap" type="button" class="menuopt" role="menuitem" @click="run('wrap')"><span>Wrap in a Div</span></button>
    <button v-if="hasParent" type="button" class="menuopt" role="menuitem" @click="run('parent')"><span>Select the parent</span><kbd>Esc</kbd></button>
    <button type="button" class="menuopt" role="menuitem" @click="run('hide')"><span>{{ state.hiddenInBuilder[node.id] ? 'Show in the builder' : 'Hide in the builder' }}</span><kbd>Ctrl ⇧ H</kbd></button>
    <button type="button" class="menuopt" role="menuitem" @click="run('json')"><span>Copy as JSON</span></button>
    <div class="hb-dropdown__sep"></div>
    <button type="button" class="menuopt menuopt--danger" role="menuitem" @click="run('delete')"><span>Delete</span><kbd>Del</kbd></button>
  </div>`,
});

export { INPUTS };
