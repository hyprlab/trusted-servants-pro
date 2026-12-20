/* The selected element's properties, laid out as Breakdance lays them out:
   Content, Design and Settings; each tab's sections as collapsible rows
   (a tab with one section shows its controls straight away); sections
   inside them as rows that open in the section popover beside the panel,
   or open in place when they are accordions; each control inline (label beside it) or stacked
   (label above). Controls and sections show only while their conditions
   ("if", builder/tree.py) hold. */
import { IDS, isEmpty, isPlainObject } from "./compiler.js";
import { ControlRow, HbCollapse, HbIcon, RepeaterInput } from "./controls.js";
import { labelOf } from "./canvas.js";
import { DesignPresetPicker } from "./chrome.js";
import { ancestors, condHolds, def, getPath, propInherited, selected, setPath, state, writeProp, duplicate, remove } from "./store.js";

const { defineComponent, computed, ref, reactive, h, nextTick, onBeforeUnmount, onMounted, provide, watch, markRaw } = window.Vue;

const isResp = (v) => isPlainObject(v) && Object.keys(v).some((k) => k.startsWith("@"));

/* ———— Bindings ———— */

export function elementBinding(node) {
  const d = def(node.type) || {};
  const v1 = (d.v || 1) < 2;
  return {
    node,
    raw: (path) => {
      const own = getPath(node.props, path);
      if (own !== undefined || !v1) return own;
      return getPath(d.defaults || {}, path);
    },
    get: (path, o = {}) => {
      const raw = getPath(node.props, o.hover ? (o.hoverPath || path + ":hover") : path);
      if (!o.responsive) return raw;
      if (isResp(raw)) return raw["@" + state.breakpoint];
      return state.breakpoint === "base" ? raw : undefined;
    },
    set: (path, value, o = {}) => writeProp(node, path, value, { responsive: !!o.responsive, hover: !!o.hover, hoverPath: o.hoverPath }),
    inherited: (path, o = {}) => {
      const own = getPath(node.props, o.hover ? (o.hoverPath || path + ":hover") : path);
      if (o.responsive) return propInherited(node, path, { hover: !!o.hover, hoverPath: o.hoverPath });
      if (!isEmpty(own) || !v1 || o.hover) return undefined;
      return getPath(d.defaults || {}, path);
    },
  };
}

/* An object edited by path, for the global styles and document settings. */
export function objectBinding(getObj, onChange, { responsiveKeys = true } = {}) {
  return {
    raw: (path) => getPath(getObj(), path),
    get: (path, o = {}) => {
      const raw = getPath(getObj(), o.hover ? (o.hoverPath || path + "_hover") : path);
      if (!o.responsive || !responsiveKeys) return raw;
      if (isResp(raw)) return raw["@" + state.breakpoint];
      return state.breakpoint === "base" ? raw : undefined;
    },
    set: (path, value, o = {}) => {
      const obj = getObj();
      const k = o.hover ? (o.hoverPath || path + "_hover") : path;
      const cur = getPath(obj, k);
      if (o.responsive && responsiveKeys && (state.breakpoint !== "base" || isResp(cur))) {
        const r = isResp(cur) ? Object.assign({}, cur) : (isEmpty(cur) ? {} : { "@base": cur });
        if (isEmpty(value)) delete r["@" + state.breakpoint];
        else r["@" + state.breakpoint] = value;
        const keys = Object.keys(r);
        value = !keys.length ? "" : keys.length === 1 && keys[0] === "@base" ? r["@base"] : r;
      }
      setPath(obj, k, value);
      onChange(k);
    },
    inherited: (path, o = {}) => {
      if (!o.responsive) return undefined;
      const raw = getPath(getObj(), o.hover ? (o.hoverPath || path + "_hover") : path);
      if (!isResp(raw)) return state.breakpoint === "base" ? undefined : raw;
      const ids = IDS;
      for (let i = ids.indexOf(state.breakpoint) - 1; i >= 0; i--) if (!isEmpty(raw["@" + ids[i]])) return raw["@" + ids[i]];
      return undefined;
    },
  };
}

/* Whether a node's condition holds. Inside a repeater item, paths starting
   %%CURRENTPATH%% read the item. */
export function shown(n, binding, item = null) {
  if (!n || !n.if) return true;
  return condHolds(n.if, (path) => {
    if (path.startsWith("%%CURRENTPATH%%") && !item && binding.raw) return binding.raw(path);
    if (path.startsWith("%%CURRENTPATH%%")) {
      const rest = path.slice("%%CURRENTPATH%%".length).replace(/^\./, "");
      return item ? getPath(item, rest) : undefined;
    }
    return binding.raw ? binding.raw(path) : binding.get(path, {});
  });
}

/* Whether anything inside a section is set, for the dot beside its name. */
function anySet(n, binding) {
  for (const c of n.children || []) {
    if (c.type === "section") { if (anySet(c, binding)) return true; continue; }
    if (!c.path) continue;
    if (!isEmpty(binding.get(c.path, {})) || (c.hover_path && !isEmpty(binding.get(c.hover_path, {})))) return true;
  }
  return false;
}

/* ———— The section popover ————
   A section row's edit button opens that section in one popover beside the
   panel, its arrow on the row. A section inside it slides in as the next
   page and Back slides out again, as GNOME's sub-menus do. The popover grows
   to the editor's full height before it scrolls. popouts.stack holds the
   pages, the first one opened from the panel. */

export const popouts = reactive({ stack: [], dir: "forward", anchor: null });
let pageSeq = 0;

export function openPopout(section, binding, anchor, level) {
  if (level === 0) popouts.anchor = markRaw(anchor);
  popouts.dir = level === 0 ? "swap" : "forward";
  popouts.stack.splice(level);
  popouts.stack.push({ id: "p" + ++pageSeq, section, binding });
}

export function closePopouts(from = 0) {
  if (from > 0) popouts.dir = "back";
  popouts.stack.splice(from);
}

/* Escape: back a page, or shut the popover on its first. */
export function popoutBack() {
  closePopouts(Math.max(0, popouts.stack.length - 1));
}

const POP_WIDTH = 320;
const POP_HEAD = 44;

/* Beside the panel, as near the row as the editor's height allows, the
   arrow on the row's middle; the body as tall as its page, up to the
   editor's height. */
function placePopover(geo, page) {
  const a = popouts.anchor;
  if (!a || !a.isConnected) return;
  const r = a.getBoundingClientRect();
  const panel = a.closest(".hb-panel");
  const main = document.querySelector(".hb-main");
  const m = main ? main.getBoundingClientRect() : { top: 0, bottom: window.innerHeight };
  const lo = m.top + 8;
  const hi = m.bottom - 8;
  geo.left = Math.max(8, Math.min((panel ? panel.getBoundingClientRect().right : r.right) + 12, window.innerWidth - POP_WIDTH - 8));
  geo.body = Math.min(page ? page.offsetHeight : 0, hi - lo - POP_HEAD - 2);
  const mid = Math.min(Math.max(r.top + r.height / 2, lo + 22), hi - 22);
  geo.top = Math.max(lo, Math.min(mid - POP_HEAD / 2, hi - POP_HEAD - 2 - geo.body));
  geo.arrow = mid - geo.top;
}

/* ———— The tree of sections and controls ———— */

export const HbNodes = defineComponent({
  name: "HbNodes",
  props: ["nodes", "binding", "level", "popLevel", "tabKey"],
  components: { ControlRow, HbCollapse, HbIcon },
  setup(props) {
    // Repeaters inside these nodes open their sections' popouts above this level.
    provide("hbPopLevel", props.popLevel || 0);
    const openKey = (n) => `${props.tabKey}:${n.path}`;
    const isOpen = (n, i) => {
      const k = openKey(n);
      if (state.openSections[k] !== undefined) return state.openSections[k];
      return props.level === 0 && i === 0 && String(props.tabKey).endsWith(":content");
    };
    const toggle = (n, i) => { state.openSections[openKey(n)] = !isOpen(n, i); };
    const visible = (n) => { void state.version; return shown(n, props.binding); };
    const dot = (n) => { void state.version; return anySet(n, props.binding); };
    const pop = (n, e) => {
      const lvl = props.popLevel || 0;
      const top = popouts.stack[lvl];
      if (top && top.section.path === n.path) { closePopouts(lvl); return; }
      openPopout(n, props.binding, e.currentTarget, lvl);
    };
    const isPopped = (n) => popouts.stack.some((p) => p.section.path === n.path);
    return { isOpen, toggle, visible, dot, pop, isPopped };
  },
  template: `<template v-for="(n, i) in nodes" :key="n.path || n.key">
    <template v-if="visible(n)">
      <section v-if="n.type === 'section' && level === 0" class="hb-sec" :class="{ 'is-open': isOpen(n, i) }">
        <button type="button" class="hb-sec__head" @click="toggle(n, i)"><span class="hb-sec__name" :class="{ 'is-set': dot(n) }">{{ n.label }}</span><HbIcon name="chevron-down" :size="14" class="hb-sec__caret"/></button>
        <HbCollapse><div v-if="isOpen(n, i)" class="hb-sec__body">
          <HbNodes :nodes="n.children" :binding="binding" :level="1" :popLevel="popLevel" :tabKey="tabKey"/>
        </div></HbCollapse>
      </section>
      <div v-else-if="n.type === 'section' && n.ui === 'accordion'" class="hb-subacc" :class="{ 'is-open': isOpen(n, i) }">
        <button type="button" class="hb-subacc__head" @click="toggle(n, i)"><span :class="{ 'is-set': dot(n) }">{{ n.label }}</span><HbIcon name="chevron-down" :size="13" class="hb-sec__caret"/></button>
        <HbCollapse><div v-if="isOpen(n, i)" class="hb-subacc__body">
          <HbNodes :nodes="n.children" :binding="binding" :level="level + 1" :popLevel="popLevel" :tabKey="tabKey"/>
        </div></HbCollapse>
      </div>
      <div v-else-if="n.type === 'section'" class="hb-poprow" :class="{ 'is-popped': isPopped(n) }">
        <span class="hb-poprow__label" :class="{ 'is-set': dot(n) }">{{ n.label }}</span>
        <button type="button" class="hb-poprow__btn" :title="'Edit ' + n.label" @click="pop(n, $event)"><HbIcon name="square-pen" :size="16"/></button>
      </div>
      <ControlRow v-else :ctl="n" :binding="binding" :bare="!!n.no_label"/>
    </template>
  </template>`,
});

export const PopoutLayer = defineComponent({
  components: { HbNodes, HbIcon },
  setup() {
    const box = ref(null);
    const geo = reactive({ left: 0, top: 0, arrow: 0, body: 0 });
    const ready = ref(false);
    const top = computed(() => popouts.stack[popouts.stack.length - 1]);
    const prev = computed(() => popouts.stack[popouts.stack.length - 2]);
    const pageEl = () => top.value && box.value && box.value.querySelector(`[data-page="${top.value.id}"] > .hb-secpop__inner`);
    const place = () => placePopover(geo, pageEl());
    const sizes = new ResizeObserver(place);
    // Measured once the page is in place; height and position animate after that.
    watch(top, (now, before) => nextTick(() => {
      sizes.disconnect();
      const el = pageEl();
      if (el) sizes.observe(el);
      place();
      if (!before) { ready.value = false; requestAnimationFrame(() => { ready.value = true; }); }
    }));
    onMounted(() => { window.addEventListener("resize", place); document.addEventListener("scroll", place, true); });
    onBeforeUnmount(() => { sizes.disconnect(); window.removeEventListener("resize", place); document.removeEventListener("scroll", place, true); });
    const back = () => closePopouts(popouts.stack.length - 1);
    const tabKey = computed(() => { const n = selected(); return n ? `${n.type}:pop` : "pop"; });
    return { popouts, box, geo, ready, top, prev, back, popoutBack, closePopouts, tabKey, POP_WIDTH };
  },
  template: `<div v-if="top" ref="box" class="hb-secpop" :class="{ 'is-ready': ready }" role="dialog" :aria-label="top.section.label"
    :style="{ left: geo.left + 'px', top: geo.top + 'px', width: POP_WIDTH + 'px', '--arrow': geo.arrow + 'px' }" @keydown.esc.stop="popoutBack">
    <div class="hb-secpop__head">
      <Transition name="hb-secpop-fade"><button v-if="prev" type="button" class="hb-secpop__back" :title="'Back to ' + prev.section.label" :aria-label="'Back to ' + prev.section.label" @click="back"><HbIcon name="chevron-left" :size="17"/></button></Transition>
      <strong>{{ top.section.label }}</strong>
      <button type="button" class="hb-mini" title="Close" aria-label="Close" @click="closePopouts()"><HbIcon name="x" :size="15"/></button>
    </div>
    <div class="hb-secpop__body" :style="{ height: geo.body + 'px' }">
      <Transition :name="'hb-secpop-' + popouts.dir">
        <div :key="top.id" class="hb-secpop__page" :data-page="top.id">
          <div class="hb-secpop__inner">
            <HbNodes :nodes="top.section.children" :binding="top.binding" :level="1" :popLevel="popouts.stack.length" :tabKey="tabKey"/>
          </div>
        </div>
      </Transition>
    </div>
  </div>`,
});

/* ———— The panel ———— */

const TABS = [["content", "Content", "pencil"], ["design", "Design", "palette"], ["settings", "Settings", "settings"]];

export const PropsPanel = defineComponent({
  components: { HbNodes, HbIcon, DesignPresetPicker },
  setup() {
    const node = computed(() => { void state.version; return selected(); });
    const d = computed(() => (node.value ? def(node.value.type) : null));
    const binding = computed(() => (node.value ? elementBinding(node.value) : null));
    const trail = computed(() => (node.value ? ancestors(node.value.id) : []));
    const nodes = computed(() => {
      if (!d.value) return [];
      const list = d.value.tabs[state.tab] || [];
      // A tab with a single section shows its controls straight away.
      if (list.length === 1 && list[0].type === "section" && !list[0].if) return list[0].children || [];
      return list;
    });
    const flat = computed(() => d.value && (d.value.tabs[state.tab] || []).length === 1);
    const tabKey = computed(() => (d.value ? `${d.value.type}:${state.tab}` : ""));
    const pick = (id) => { state.selectedId = id; };
    const dup = () => duplicate(node.value.id);
    const del = () => remove(node.value.id);
    onBeforeUnmount(() => closePopouts());
    return { state, node, d, binding, trail, nodes, flat, tabKey, pick, labelOf, TABS, dup, del };
  },
  template: `<div class="hb-props" v-if="node && d">
    <div class="hb-props__head">
      <div class="hb-crumbs"><button v-for="a in trail" :key="a.id" type="button" @click="pick(a.id)">{{ labelOf(a) }}</button></div>
      <div class="hb-props__title"><HbIcon :name="d.icon" :size="18"/><strong>{{ labelOf(node) }}</strong><span class="hb-sub">{{ d.label !== labelOf(node) ? d.label : '' }}</span>
        <button type="button" class="hb-mini" title="Duplicate (Ctrl D)" @click="dup"><HbIcon name="copy" :size="14"/></button>
        <button type="button" class="hb-mini" title="Delete" @click="del"><HbIcon name="trash-2" :size="14"/></button></div>
      <div class="hb-tabs hb-bar" v-seg role="tablist">
        <button v-for="t in TABS" :key="t[0]" type="button" role="tab" :aria-selected="state.tab === t[0]"
          class="hb-bar__btn" :class="{ 'is-on': state.tab === t[0] }" @click="state.tab = t[0]">{{ t[1] }}</button>
      </div>
    </div>
    <div class="hb-panel__body hb-props__body" :class="{ 'is-flat': flat }" :key="state.tab + ':' + node.id">
      <DesignPresetPicker v-if="state.tab === 'design' && nodes.length && !d.tspro" :node="node"/>
      <p v-if="!nodes.length" class="hb-help">This element has nothing to set here.</p>
      <HbNodes :nodes="nodes" :binding="binding" :level="flat ? 1 : 0" :popLevel="0" :tabKey="tabKey"/>
    </div>
  </div>
  <div v-else class="hb-panel__body"><p class="hb-help">Select an element on the page or in Structure to change it.</p></div>`,
});

// Repeater items whose fields hold sections lay them out with HbNodes.
RepeaterInput.components = Object.assign({}, RepeaterInput.components, { HbNodes });
