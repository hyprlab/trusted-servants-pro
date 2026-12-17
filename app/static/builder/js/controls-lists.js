/* Inputs that edit a list: attributes, classes, breakpoints, and the
   repeater's items (each item's fields drawn by ControlRow, which
   controls.js registers on it). */
import { BREAKPOINTS, isPlainObject } from "./compiler.js";
import { condHolds, getPath, setPath, state } from "./store.js";
import { emit } from "./controls-base.js";

const { defineComponent, computed, ref, inject } = window.Vue;

/* ———— Lists ———— */

export const AttributesInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const list = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []));
    const upd = (i, k, x) => { const n = list.value.map((a) => Object.assign({}, a)); n[i][k] = x; emit(ctx, n); };
    const add = () => emit(ctx, [...list.value, { name: "", value: "" }]);
    const del = (i) => { const n = list.value.slice(); n.splice(i, 1); emit(ctx, n.length ? n : ""); };
    return { list, upd, add, del };
  },
  template: `<div class="hb-attrs">
    <div v-for="(a, i) in list" :key="i" class="hb-row">
      <input class="hb-input" :value="a.name" placeholder="data-name" @change="upd(i, 'name', $event.target.value.trim())">
      <input class="hb-input" :value="a.value" placeholder="value" @change="upd(i, 'value', $event.target.value)">
      <button type="button" class="hb-mini" @click="del(i)">✕</button>
    </div>
    <button type="button" class="btn btn--xs" @click="add">Add an attribute</button>
  </div>`,
});

export const ClassesInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const list = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []));
    const known = computed(() => (state.styles.classes || []).map((c) => c.name));
    const text = ref("");
    const add = () => {
      const names = text.value.split(/[\s,]+/).map((s) => s.replace(/^\./, "")).filter((s) => /^-?[_a-zA-Z][_a-zA-Z0-9-]*$/.test(s));
      const next = [...new Set([...list.value, ...names])];
      text.value = "";
      emit(ctx, next.length ? next : "");
    };
    const del = (c) => { const n = list.value.filter((x) => x !== c); emit(ctx, n.length ? n : ""); };
    return { list, known, text, add, del };
  },
  template: `<div class="hb-classes">
    <div class="hb-chips"><span v-for="c in list" :key="c" class="hb-chip" :class="{ 'is-global': known.includes(c) }">.{{ c }}<button type="button" @click="del(c)" aria-label="Remove">×</button></span></div>
    <div class="hb-row"><input class="hb-input" v-model="text" list="hb-class-list" placeholder="class-name" @keydown.enter.prevent="add">
      <button type="button" class="btn btn--xs" @click="add">Add</button></div>
    <datalist id="hb-class-list"><option v-for="k in known" :key="k" :value="k"></option></datalist>
  </div>`,
});

export const BreakpointsInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const list = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []));
    const toggle = (id, on) => {
      const n = on ? [...new Set([...list.value, id])] : list.value.filter((x) => x !== id);
      emit(ctx, n.length ? n : "");
    };
    return { list, toggle, BREAKPOINTS };
  },
  template: `<div class="hb-bps">
    <label v-for="b in BREAKPOINTS" :key="b.id" class="hb-check"><input type="checkbox" :checked="list.includes(b.id)" @change="toggle(b.id, $event.target.checked)"> {{ b.label }}</label>
  </div>`,
});

/* ———— Repeater ———— */
/* Breakdance's repeater: items titled from the control's title template
   (item_label, "{text}", "{preset?.label}"), or its default title and the
   item's number; drag an item's handle to reorder, duplicate or delete it;
   one open at a time; the add button is the control's button_name. An
   inline repeater (ctl.inline) shows each item's fields in a row. */
export function repeaterTitle(ctl, item, i) {
  const fallback = `${ctl.default_title || ctl.item_name || "Item"} ${i + 1}`;
  const tpl = ctl.item_label === undefined ? "{title}" : String(ctl.item_label);
  if (!tpl.trim()) return fallback;
  const out = tpl.replace(/\{\s*([\w.?]+)\s*\}/g, (_, path) => {
    let x = item;
    for (const k of path.replace(/\?/g, "").split(".")) x = isPlainObject(x) ? x[k] : undefined;
    if (isPlainObject(x)) return x["@base"] !== undefined ? String(x["@base"]) : (x.label || x.name || x.title || x.url || "");
    return x === undefined || x === null || typeof x === "boolean" ? "" : String(x).replace(/<[^>]+>/g, "");
  }).trim();
  return out || fallback;
}

export const RepeaterInput = defineComponent({
  name: "RepeaterInput",
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const list = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []));
    const open = ref(-1);
    const label = (item, i) => repeaterTitle(props.ctl, isPlainObject(item) ? item : {}, i);
    // A field's path can go through sections inside the item ("advanced.id").
    const update = (i, k, x) => {
      const next = list.value.map((it) => JSON.parse(JSON.stringify(it || {})));
      setPath(next[i], k, x);
      emit(ctx, next);
    };
    const add = () => {
      const item = {};
      for (const f of props.ctl.fields || []) if (f.default !== undefined) item[f.key] = JSON.parse(JSON.stringify(f.default));
      emit(ctx, [...list.value, item]);
      open.value = list.value.length;
    };
    const del = (i) => { const n = list.value.slice(); n.splice(i, 1); emit(ctx, n.length ? n : ""); if (open.value === i) open.value = -1; };
    const dup = (i) => { const n = list.value.slice(); n.splice(i + 1, 0, JSON.parse(JSON.stringify(n[i]))); emit(ctx, n); open.value = i + 1; };
    const mv = (i, j) => {
      if (j < 0 || j >= list.value.length || i === j) return;
      const n = list.value.slice();
      const [x] = n.splice(i, 1);
      n.splice(j, 0, x);
      emit(ctx, n);
      if (open.value === i) open.value = j;
    };
    const dragging = ref(-1);
    const over = ref(-1);
    const drop = (i) => { const from = dragging.value; dragging.value = -1; over.value = -1; if (from >= 0) mv(from, i); };
    // Conditions inside an item read the item (%%CURRENTPATH%% is the item).
    const itemPath = (path) => String(path).replace(/^%%CURRENTPATH%%\.?/, "");
    const binding = (i) => ({
      raw: (key) => getPath(list.value[i] || {}, itemPath(key)),
      get: (key, o = {}) => getPath(list.value[i] || {}, o.hover ? (o.hoverPath || key + "_hover") : key),
      set: (key, x, o = {}) => update(i, o.hover ? (o.hoverPath || key + "_hover") : key, x),
      inherited: () => undefined,
      node: null,
    });
    const visible = (f, i) => {
      if (!f.if) return true;
      const item = list.value[i] || {};
      return condHolds(f.if, (path) => getPath(item, itemPath(path)));
    };
    const hasSections = computed(() => (props.ctl.fields || []).some((f) => f.type === "section"));
    const popLevel = inject("hbPopLevel", 0);
    const addLabel = computed(() => props.ctl.button_name || props.ctl.add_label || ("Add " + (props.ctl.item_name ? props.ctl.item_name : "Item")));
    return { list, open, label, add, del, dup, mv, binding, visible, dragging, over, drop, addLabel, hasSections, popLevel };
  },
  template: `<div class="hb-repeater" :class="{ 'is-inline': ctl.inline }">
    <div v-for="(item, i) in list" :key="i" class="hb-rep" :class="{ 'is-open': open === i || ctl.inline, 'is-dragging': dragging === i, 'is-over': over === i && dragging !== i }"
      @dragover.prevent="over = i" @dragleave="over = over === i ? -1 : over" @drop.prevent="drop(i)">
      <template v-if="ctl.inline">
        <div class="hb-rep__inline">
          <span class="hb-rep__grip" draggable="true" title="Drag to reorder" @dragstart="dragging = i" @dragend="dragging = -1; over = -1"><HbIcon name="grip-vertical" :size="14"/></span>
          <div class="hb-rep__fields"><template v-for="f in ctl.fields" :key="f.key"><ControlRow v-if="visible(f, i)" :ctl="f" :binding="binding(i)"/></template></div>
          <button type="button" class="hb-mini" @click="del(i)" title="Delete"><HbIcon name="trash-2" :size="13"/></button>
        </div>
      </template>
      <template v-else>
        <div class="hb-rep__head" @click="open = open === i ? -1 : i" @keydown.alt.up.prevent="mv(i, i - 1)" @keydown.alt.down.prevent="mv(i, i + 1)">
          <span class="hb-rep__grip" draggable="true" title="Drag to reorder (Alt and an arrow key)" @click.stop @dragstart="dragging = i" @dragend="dragging = -1; over = -1"><HbIcon name="grip-vertical" :size="14"/></span>
          <button type="button" class="hb-rep__title" :aria-expanded="open === i">{{ label(item, i) }}</button>
          <button type="button" class="hb-mini" @click.stop="dup(i)" title="Duplicate"><HbIcon name="copy" :size="13"/></button>
          <button type="button" class="hb-mini" @click.stop="del(i)" title="Delete"><HbIcon name="trash-2" :size="13"/></button>
        </div>
        <HbCollapse><div v-if="open === i" class="hb-rep__body">
          <HbNodes v-if="hasSections" :nodes="ctl.fields" :binding="binding(i)" :level="1" :popLevel="popLevel" :tabKey="'rep:' + (ctl.path || ctl.key) + ':' + i"/>
          <template v-else v-for="f in ctl.fields" :key="f.key"><ControlRow v-if="visible(f, i)" :ctl="f" :binding="binding(i)"/></template>
        </div></HbCollapse>
      </template>
    </div>
    <button type="button" class="btn btn--xs hb-rep__add" @click="add"><HbIcon name="plus" :size="13"/> {{ addLabel }}</button>
  </div>`,
});

/* One breakpoint (or, with "multiple", several): "Full Width At",
   "Vertical At", "Disable At", "Hide". */
export const BreakpointInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const list = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : (props.modelValue ? [props.modelValue] : [])));
    const toggle = (id, on) => {
      const n = on ? [...new Set([...list.value, id])] : list.value.filter((x) => x !== id);
      emit(ctx, n.length ? n : "");
    };
    return { list, toggle, BREAKPOINTS };
  },
  template: `<div v-if="ctl.multiple" class="hb-bps hb-bpchecks">
    <label v-for="b in BREAKPOINTS" :key="b.id" class="hb-check"><input type="checkbox" :checked="list.includes(b.id)" @change="toggle(b.id, $event.target.checked)"> {{ b.label }}</label>
  </div>
  <select v-else class="hb-input hb-select" :value="modelValue || ''" @change="$emit('update:modelValue', $event.target.value)">
    <option value="">Never</option>
    <option v-for="b in BREAKPOINTS" :key="b.id" :value="b.id">{{ b.label }}</option>
  </select>`,
});
