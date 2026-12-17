/* Dynamic data in the builder's panel, as Breakdance's: the picker (fields
   by category, only those the setting can take, with their values for what
   the builder previews) and the chip a setting shows in place of its input,
   which opens the field's options and its Advanced options (Prepend, Append,
   Limit Characters, Fallback). The fields come from dynamic.catalog() (the
   boot data); their values from dyndata.js. controls.js registers the
   shared components (HbIcon, HbCollapse) on these. */
import { isPlainObject } from "./compiler.js";
import { boot, state } from "./store.js";
import { LEGACY_OPTIONS, fits, resolveDyn } from "./dyndata.js";

const { defineComponent, computed, ref } = window.Vue;

const esc = (v) => String(v === null || v === undefined ? "" : v)
  .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");

/* A value as one line of text, for previews. */
function previewText(dyn) {
  const v = resolveDyn(dyn, state.dynamic || {}, "text", { esc, safe: (s) => s });
  const text = isPlainObject(v) ? (v.url || "") : String(v || "");
  return text.replace(/<[^>]+>/g, "").replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">")
    .replace(/&quot;/g, "\"").replace(/&#39;/g, "'").slice(0, 60);
}

/* The field a path names, and its group. */
export function fieldOf(path) {
  for (const g of boot.dynamic || []) for (const f of g.fields) if (f.path === path) return { field: f, group: g.label };
  if (String(path).startsWith("url.param.")) {
    for (const g of boot.dynamic || []) for (const f of g.fields) {
      if (f.path === "url.param") return { field: f, group: g.label, param: path.slice(10) };
    }
  }
  return null;
}

/* A new dynamic value for a chosen field: its options start at the
   field's defaults, as Breakdance's do. */
export function newDyn(choice, keep = {}) {
  const f = choice.field || (fieldOf(choice.path) || {}).field || {};
  const out = { $dyn: choice.path, options: Object.assign({}, f.defaults || {}) };
  for (const k of ["before", "after", "truncate", "fallback", "fallback_image", "fallback_video"]) {
    if (keep[k] !== undefined && keep[k] !== "") out[k] = keep[k];
  }
  return out;
}

function pickDynamic(kind) {
  return new Promise((resolve) => { state.modal = { type: "dynamic", kind, resolve }; });
}

function pickImage() {
  return new Promise((resolve) => { state.modal = { type: "media", kind: "image", resolve }; });
}

const IMAGE_TYPES = new Set(["image", "media", "background"]);

/* ———— The picker ———— */
export const DynamicModal = defineComponent({
  name: "DynamicModal",
  setup() {
    const kind = state.modal.kind;
    const q = ref("");
    const cat = ref("");
    const groups = (boot.dynamic || []).map((g) => ({ label: g.label, fields: g.fields.filter((f) => fits(f, kind)) }))
      .filter((g) => g.fields.length);
    const shown = computed(() => {
      const s = q.value.trim().toLowerCase();
      return groups.filter((g) => !cat.value || s || g.label === cat.value).map((g) => ({
        label: g.label,
        fields: s ? g.fields.filter((f) => f.label.toLowerCase().includes(s) || g.label.toLowerCase().includes(s)) : g.fields,
      })).filter((g) => g.fields.length);
    });
    const preview = (f) => previewText({ $dyn: f.path, options: Object.assign({}, f.defaults || {}) });
    const choose = (f) => { const r = state.modal.resolve; state.modal = null; r({ path: f.path, field: f }); };
    const cancel = () => { const r = state.modal.resolve; state.modal = null; r(null); };
    return { q, cat, groups, shown, preview, choose, cancel };
  },
  template: `<div class="hb-modal" @click.self="cancel"><div class="hb-modal__box hb-modal__box--wide hb-dynpick">
    <div class="hb-modal__head"><h3>Dynamic Data</h3>
      <input class="hb-input" v-model="q" placeholder="Search fields" autofocus>
      <button type="button" class="iconbtn" @click="cancel" aria-label="Close">✕</button></div>
    <div class="hb-dynpick__body">
      <nav class="hb-dynpick__cats">
        <button type="button" class="hb-dynpick__cat" :class="{ 'is-on': !cat }" @click="cat = ''">All</button>
        <button v-for="g in groups" :key="g.label" type="button" class="hb-dynpick__cat" :class="{ 'is-on': cat === g.label }" @click="cat = g.label">
          <span>{{ g.label }}</span><small>{{ g.fields.length }}</small></button>
      </nav>
      <div class="hb-dynpick__list hb-dyn">
        <p v-if="!groups.length" class="hb-help">No dynamic field fits this setting.</p>
        <p v-else-if="!shown.length" class="hb-help">No field matches the search.</p>
        <section v-for="g in shown" :key="g.label"><h4 class="hb-label">{{ g.label }}</h4>
          <button v-for="f in g.fields" :key="f.path" type="button" class="hb-dyn__item" @click="choose(f)">
            <span>{{ f.label }}</span><small class="hb-sub">{{ preview(f) }}</small></button>
        </section>
      </div>
    </div>
  </div></div>`,
});

/* ———— The chip and the field's options ———— */
export const DynValue = defineComponent({
  name: "DynValue",
  props: ["ctl", "value"], emits: ["set"],
  setup(props, { emit }) {
    const open = ref(false);
    const adv = ref(false);
    const path = computed(() => String(props.value.$dyn || ""));
    const found = computed(() => fieldOf(path.value));
    const label = computed(() => {
      const f = found.value;
      if (!f) return path.value;
      return f.param ? `${f.field.label}: ${f.param}` : f.field.label;
    });
    const group = computed(() => (found.value ? found.value.group : ""));
    const preview = computed(() => { void state.dynamic; return previewText(props.value); });
    const opts = computed(() => (isPlainObject(props.value.options) ? props.value.options : (LEGACY_OPTIONS[path.value] || {})));
    const controls = computed(() => {
      const f = found.value;
      if (!f || f.param) return [];
      return (f.field.controls || []).filter((c) => !c.if || opts.value[c.if.key] === c.if.value);
    });
    const advKind = computed(() => {
      if (IMAGE_TYPES.has(props.ctl.type)) return "image";
      if (props.ctl.type === "video") return "video";
      if (props.ctl.type === "repeater" || props.ctl.type === "gallery") return "";
      return "text";
    });
    const advSet = computed(() => ["before", "after", "truncate", "fallback", "fallback_image", "fallback_video"]
      .some((k) => props.value[k] !== undefined && props.value[k] !== "" && props.value[k] !== null));
    const put = (next) => emit("set", next);
    const setOpt = (k, x) => {
      const base = isPlainObject(props.value.options) ? props.value.options : Object.assign({}, LEGACY_OPTIONS[path.value] || {});
      put(Object.assign({}, props.value, { options: Object.assign({}, base, { [k]: x }) }));
    };
    const setAdv = (k, x) => {
      const next = Object.assign({}, props.value);
      if (x === "" || x === null || x === undefined) delete next[k]; else next[k] = x;
      put(next);
    };
    const change = async () => {
      const f = await pickDynamic(props.ctl.dynamic);
      if (f) put(newDyn(f, props.value));
    };
    const chooseFallback = async () => {
      const m = await pickImage();
      if (m) setAdv("fallback_image", { url: m.url, alt: m.alt || "", id: m.id, width: m.width || undefined, height: m.height || undefined });
    };
    const clearFallbackImage = () => {
      const next = Object.assign({}, props.value);
      delete next.fallback_image;
      if (isPlainObject(next.fallback)) delete next.fallback;
      put(next);
    };
    const fallbackImage = computed(() => {
      const v = props.value.fallback_image || props.value.fallback;
      return isPlainObject(v) ? v.url || "" : "";
    });
    const fallbackVideo = computed(() => {
      const v = props.value.fallback_video;
      return isPlainObject(v) ? v.url || "" : (v || "");
    });
    const before = computed(() => ("before" in props.value ? props.value.before : props.value.beforeContent) || "");
    const after = computed(() => ("after" in props.value ? props.value.after : props.value.afterContent) || "");
    const hasOptions = computed(() => controls.value.length > 0 || advKind.value !== "");
    const listId = (c) => `hb-dynopt-${path.value.replace(/[^a-z0-9]/gi, "-")}-${c.key}`;
    return { open, adv, label, group, preview, opts, controls, advKind, advSet, setOpt, setAdv, change, chooseFallback, clearFallbackImage,
      fallbackImage, fallbackVideo, before, after, hasOptions, listId };
  },
  template: `<div class="hb-dynval" :class="{ 'is-open': open }">
    <div class="hb-dynval__chip">
      <HbIcon name="database" :size="14"/>
      <button type="button" class="hb-dynval__name" :title="group ? group + ': ' + label : label" @click="open = !open">
        <span>{{ label }}</span><small v-if="preview" class="hb-sub">{{ preview }}</small></button>
      <button v-if="hasOptions" type="button" class="hb-dynval__btn" :class="{ 'is-on': open }" title="Field settings" @click="open = !open"><HbIcon name="settings-2" :size="13"/></button>
      <button type="button" class="hb-dynval__btn" title="Choose another field" @click="change"><HbIcon name="replace" :size="13"/></button>
      <button type="button" class="hb-dynval__btn" title="Remove the dynamic data" aria-label="Remove" @click="$emit('set', '')"><HbIcon name="x" :size="13"/></button>
    </div>
    <HbCollapse><div v-if="open && hasOptions" class="hb-dynval__opts">
      <template v-for="c in controls" :key="c.key">
        <label v-if="c.type === 'toggle'" class="hb-dynopt hb-dynopt--inline"><span class="hb-sub">{{ c.label }}</span>
          <input class="switch" type="checkbox" :checked="!!opts[c.key]" @change="setOpt(c.key, $event.target.checked)"></label>
        <label v-else class="hb-dynopt"><span class="hb-sub" :title="c.help || ''">{{ c.label }}</span>
          <select v-if="c.type === 'select'" class="hb-input" :value="opts[c.key] ?? ''" @change="setOpt(c.key, $event.target.value)">
            <option v-if="!c.options.some((o) => o.value === '') && (opts[c.key] === undefined || opts[c.key] === null)" value="" disabled>Choose…</option>
            <option v-for="o in c.options" :key="o.value" :value="o.value">{{ o.label }}</option></select>
          <input v-else-if="c.type === 'number'" class="hb-input" type="number" :min="c.min" :value="opts[c.key] ?? ''"
            @change="setOpt(c.key, $event.target.value === '' ? '' : Number($event.target.value))">
          <template v-else>
            <input class="hb-input" :value="opts[c.key] ?? ''" :placeholder="c.placeholder || ''" :list="c.suggest && c.suggest.length ? listId(c) : null"
              @change="setOpt(c.key, $event.target.value)">
            <datalist v-if="c.suggest && c.suggest.length" :id="listId(c)"><option v-for="s in c.suggest" :key="s" :value="s"></option></datalist>
          </template>
          <span v-if="c.help" class="hb-help">{{ c.help }}</span>
        </label>
      </template>
      <div v-if="advKind" class="hb-subacc" :class="{ 'is-open': adv }">
        <button type="button" class="hb-subacc__head" @click="adv = !adv"><span :class="{ 'is-set': advSet }">Advanced</span><HbIcon name="chevron-down" :size="13" class="hb-sec__caret"/></button>
        <HbCollapse><div v-if="adv" class="hb-subacc__body">
          <template v-if="advKind === 'text'">
            <label class="hb-dynopt"><span class="hb-sub">Prepend</span><input class="hb-input" :value="before" @change="setAdv('before', $event.target.value)"></label>
            <label class="hb-dynopt"><span class="hb-sub">Append</span><input class="hb-input" :value="after" @change="setAdv('after', $event.target.value)"></label>
            <label class="hb-dynopt"><span class="hb-sub">Limit Characters</span><input class="hb-input" type="number" min="0" :value="value.truncate ?? ''"
              @change="setAdv('truncate', $event.target.value === '' ? '' : Number($event.target.value))"></label>
            <label class="hb-dynopt"><span class="hb-sub">Fallback</span><input class="hb-input" :value="typeof value.fallback === 'string' || typeof value.fallback === 'number' ? value.fallback : ''"
              @change="setAdv('fallback', $event.target.value)"></label>
          </template>
          <div v-else-if="advKind === 'image'" class="hb-dynopt"><span class="hb-sub">Fallback Image</span>
            <div class="hb-image">
              <button type="button" class="hb-image__thumb" @click="chooseFallback" :aria-label="fallbackImage ? 'Change the image' : 'Choose an image'">
                <img v-if="fallbackImage" :src="fallbackImage" alt=""><span v-else>Choose</span></button>
              <div class="hb-image__side"><div class="hb-row">
                <button type="button" class="btn btn--xs" @click="chooseFallback">Media library</button>
                <button v-if="fallbackImage" type="button" class="btn btn--xs btn--quiet" @click="clearFallbackImage">Remove</button></div></div>
            </div></div>
          <label v-else-if="advKind === 'video'" class="hb-dynopt"><span class="hb-sub">Fallback/Default Video</span>
            <input class="hb-input" :value="fallbackVideo" placeholder="https://www.youtube.com/watch?v=…" @change="setAdv('fallback_video', $event.target.value.trim())"></label>
        </div></HbCollapse>
      </div>
    </div></HbCollapse>
  </div>`,
});
