/* TS Pro's own controls, for its blocks (app/builder/ts_schema.py): what
   the old page builder's settings forms offered, in the builder's look.

   ts_color    a hex or a design color (token:<key>), and with ctl.dark its
               dark-mode twin and how that is chosen (same, auto, custom)
   ts_media    an image, video or file's address, from the Media library
   ts_icon     a TS Pro icon (Lucide name or custom:<id>), from the admin's
               own icon picker
   ts_lines    a list of short texts, one per line
   ts_colors   a short list of colors (a hero's sine waves)
   ts_dynbg    an animated background, from the admin's own picker
   ts_library_items  the items a Library block shows
   ts_hidden   a field another control edits

   A control that writes more than one field gets the element's binding
   (ControlRow passes it to ts_ inputs) and writes the others beside its
   own, at the same breakpoint. */
import { boot, getPath, state, toast } from "./store.js";
import { emit, pickMedia } from "./controls-base.js";
import { urls } from "./host.js";

const { defineComponent, computed, ref, reactive, onMounted } = window.Vue;

const TS = boot.tspro || {};
const TOKENS = TS.color_tokens || [];
const HEX_RE = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i;

function hostApi() {
  try { return window.parent !== window ? window.parent.tspBuilderHost || null : null; } catch (_) { return null; }
}

const sibling = (ctl, key) => {
  const p = String(ctl.path || ctl.key);
  const i = p.lastIndexOf(".");
  return (i === -1 ? "" : p.slice(0, i + 1)) + key;
};

/* A stored color as a swatch: a token's current color, else the hex. */
function swatchOf(v) {
  if (typeof v !== "string" || !v) return "";
  if (v.startsWith("token:")) {
    const t = TOKENS.find((x) => x.id === v);
    return t && t.value ? t.value : "";
  }
  return v;
}

/* The old builder's automatic dark-mode color: the light color with its
   lightness turned over (static/js/block_editor/controls.js, deriveDarkMode). */
export function deriveDark(hex) {
  if (!hex || !HEX_RE.test(hex)) return "";
  let h = hex.slice(1);
  if (h.length === 3) h = h.split("").map((c) => c + c).join("");
  let r = parseInt(h.substr(0, 2), 16) / 255;
  let g = parseInt(h.substr(2, 2), 16) / 255;
  let b = parseInt(h.substr(4, 2), 16) / 255;
  const max = Math.max(r, g, b), min = Math.min(r, g, b);
  let hue, sat, lt = (max + min) / 2;
  if (max === min) { hue = 0; sat = 0; } else {
    const d = max - min;
    sat = lt > 0.5 ? d / (2 - max - min) : d / (max + min);
    if (max === r) hue = (g - b) / d + (g < b ? 6 : 0);
    else if (max === g) hue = (b - r) / d + 2;
    else hue = (r - g) / d + 4;
    hue /= 6;
  }
  lt = 1 - lt;
  const h2r = (p, q, t) => {
    if (t < 0) t += 1;
    if (t > 1) t -= 1;
    if (t < 1 / 6) return p + (q - p) * 6 * t;
    if (t < 1 / 2) return q;
    if (t < 2 / 3) return p + (q - p) * (2 / 3 - t) * 6;
    return p;
  };
  const q = lt < 0.5 ? lt * (1 + sat) : lt + sat - lt * sat;
  const p = 2 * lt - q;
  r = Math.round(h2r(p, q, hue + 1 / 3) * 255);
  g = Math.round(h2r(p, q, hue) * 255);
  b = Math.round(h2r(p, q, hue - 1 / 3) * 255);
  return "#" + [r, g, b].map((n) => n.toString(16).padStart(2, "0")).join("");
}

const hex6 = (v) => {
  const s = swatchOf(v);
  if (/^#[0-9a-f]{6}$/i.test(s)) return s;
  if (/^#[0-9a-f]{3}$/i.test(s)) return "#" + s.slice(1).split("").map((c) => c + c).join("");
  return "#000000";
};

/* One color: swatch, text and the design's colors. */
const TsSwatch = defineComponent({
  props: ["value", "placeholder"], emits: ["set"],
  setup(props, ctx) {
    const sw = computed(() => swatchOf(props.value) || swatchOf(props.placeholder) || "transparent");
    const tokenName = computed(() => {
      const t = typeof props.value === "string" && props.value.startsWith("token:") ? TOKENS.find((x) => x.id === props.value) : null;
      return t ? t.name : "";
    });
    const set = (v) => ctx.emit("set", (v || "").trim());
    return { sw, tokenName, set, TOKENS, hex6 };
  },
  template: `<div class="hb-tscolor__row">
    <label class="hb-tscolor__swatch" :style="{ background: sw }" title="Pick a color">
      <input type="color" :value="hex6(value || placeholder)" @input="set($event.target.value)"></label>
    <input class="hb-input" :value="tokenName ? '' : (value || '')" :placeholder="tokenName || placeholder || 'Default'" @change="set($event.target.value)">
    <select v-if="TOKENS.length" class="hb-input hb-select hb-tscolor__tokens" :value="tokenName ? value : ''" @change="set($event.target.value)" title="A color from Design">
      <option value="">Design…</option>
      <option v-for="t in TOKENS" :key="t.id" :value="t.id">{{ t.name }}</option></select>
    <button v-if="value" type="button" class="hb-mini" @click="set('')" title="Clear">✕</button>
  </div>`,
});

export const TsColorInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder", "binding", "opts"], emits: ["update:modelValue"],
  components: { TsSwatch },
  setup(props, ctx) {
    const o = () => ({ responsive: !!props.ctl.responsive });
    const darkPath = computed(() => (props.ctl.dark ? sibling(props.ctl, props.ctl.dark) : ""));
    const modePath = computed(() => (props.ctl.mode ? sibling(props.ctl, props.ctl.mode) : ""));
    const dark = computed(() => { void state.version; return darkPath.value && props.binding ? props.binding.get(darkPath.value, o()) || "" : ""; });
    const mode = computed(() => {
      void state.version;
      return (modePath.value && props.binding ? props.binding.get(modePath.value, o()) : "") || "same";
    });
    const auto = computed(() => deriveDark(swatchOf(props.modelValue)));
    const writeDark = (v) => { if (darkPath.value && props.binding) props.binding.set(darkPath.value, v, o()); };
    const setLight = (v) => {
      emit(ctx, v);
      if (mode.value === "auto") writeDark(deriveDark(swatchOf(v)));
    };
    const setMode = (m) => {
      if (!props.binding || !modePath.value) return;
      props.binding.set(modePath.value, m, o());
      if (m === "same") writeDark("");
      else if (m === "auto") writeDark(auto.value);
    };
    return { dark, mode, auto, setLight, setMode, writeDark };
  },
  template: `<div class="hb-tscolor">
    <TsSwatch :value="modelValue" :placeholder="placeholder" @set="setLight"/>
    <div v-if="ctl.dark" class="hb-tscolor__dark">
      <span class="hb-tscolor__dm">Dark mode</span>
      <div class="hb-bar" v-seg>
        <button v-for="m in [['same', 'Same'], ['auto', 'Auto'], ['manual', 'Custom']]" :key="m[0]" type="button" class="hb-bar__btn"
          :class="{ 'is-on': mode === m[0] }" @click="setMode(m[0])">{{ m[1] }}</button></div>
      <span v-if="mode === 'auto'" class="hb-tscolor__auto"><i :style="{ background: auto || 'transparent' }"></i>{{ auto || 'Set a color first' }}</span>
    </div>
    <TsSwatch v-if="ctl.dark && mode === 'manual'" :value="dark" placeholder="Dark-mode color" @set="writeDark"/>
  </div>`,
});

export const TsMediaInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const kind = computed(() => props.ctl.accept || "image");
    const choose = async () => {
      const m = await pickMedia(kind.value);
      if (m && m.url) emit(ctx, m.url);
    };
    const isImage = computed(() => kind.value === "image" && typeof props.modelValue === "string" && props.modelValue);
    return { choose, isImage, set: (v) => emit(ctx, (v || "").trim()) };
  },
  template: `<div class="hb-tsmedia">
    <button v-if="isImage" type="button" class="hb-tsmedia__thumb" @click="choose" title="Choose another"><img :src="modelValue" alt=""></button>
    <div class="hb-row">
      <input class="hb-input" :value="modelValue || ''" placeholder="/pub/file.png or https://…" @change="set($event.target.value)">
      <button type="button" class="btn btn--xs" @click="choose">Choose…</button>
    </div>
  </div>`,
});

/* TS Pro's icons: its Lucide set and the custom icons uploaded in the
   admin, drawn as its pages draw them. */
const iconData = reactive({ paths: null, custom: null });
let iconLoad = null;
function loadTsIcons() {
  if (iconLoad) return iconLoad;
  iconLoad = Promise.all([
    fetch(urls.icons, { credentials: "same-origin" }).then((r) => r.json()).catch(() => null),
    fetch(urls.customIcons, { credentials: "same-origin" }).then((r) => r.json()).catch(() => null),
  ]).then(([cat, custom]) => {
    const paths = {};
    for (const c of (cat && cat.categories) || []) for (const i of c.icons || []) paths[i.name] = i.paths;
    iconData.paths = paths;
    iconData.custom = (custom && custom.icons) || [];
  });
  return iconLoad;
}
function iconHtml(name) {
  if (!name) return "";
  if (name.startsWith("custom:")) {
    const c = (iconData.custom || []).find((x) => x.ref === name);
    return c ? `<img src="${c.url}" alt="">` : "";
  }
  const p = iconData.paths && iconData.paths[name];
  return p ? `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${p}</svg>` : "";
}

export const TsIconInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder", "binding", "opts"], emits: ["update:modelValue"],
  setup(props, ctx) {
    onMounted(loadTsIcons);
    const html = computed(() => { void iconData.paths; void iconData.custom; return iconHtml(props.modelValue || ""); });
    const choose = async () => {
      const api = hostApi();
      if (!api || !api.pickIcon) { toast("Open the builder from the edit screen to choose icons.", true); return; }
      const r = await api.pickIcon(props.modelValue || "", "");
      if (r && r.name !== undefined) emit(ctx, r.name);
    };
    return { html, choose, clear: () => emit(ctx, "") };
  },
  template: `<div class="hb-tsicon">
    <button type="button" class="hb-tsicon__btn" @click="choose" :title="modelValue || 'Choose an icon'">
      <span class="hb-tsicon__glyph" v-html="html"></span>
      <span class="hb-tsicon__name">{{ modelValue || 'Choose an icon…' }}</span></button>
    <button v-if="modelValue" type="button" class="hb-mini" @click="clear" title="Remove the icon">✕</button>
  </div>`,
});

export const TsLinesInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const text = computed(() => (Array.isArray(props.modelValue) ? props.modelValue.join("\n") : ""));
    const set = (v) => emit(ctx, String(v).split("\n"));
    return { text, set };
  },
  template: `<textarea class="hb-input hb-textarea" rows="6" :value="text" @change="set($event.target.value)"></textarea>`,
});

export const TsColorsInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder"], emits: ["update:modelValue"],
  components: { TsSwatch },
  setup(props, ctx) {
    const list = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []));
    const max = computed(() => props.ctl.max_items || 8);
    const setAt = (i, v) => { const next = list.value.slice(); next[i] = v; emit(ctx, next.filter((x) => x)); };
    const add = () => emit(ctx, list.value.concat(["#888888"]));
    return { list, max, setAt, add };
  },
  template: `<div class="hb-tscolors">
    <TsSwatch v-for="(c, i) in list" :key="i" :value="c" @set="setAt(i, $event)"/>
    <button v-if="list.length < max" type="button" class="btn btn--xs" @click="add">Add a color</button>
  </div>`,
});

/* An animated background (app/dynbg.py), from the admin's own picker. A
   container keeps it in bg_dynbg_* fields beside its key; a hero keeps
   it as JSON in one field (ctl.config). Written as the old builder wrote
   them (static/js/block_editor/). */
const CONTAINER_FLAT = ["bg_dynbg_colors", "bg_dynbg_overlay_scope", "bg_dynbg_overlay_size", "bg_dynbg_overlay_intensity",
  "bg_dynbg_randomize_colors", "bg_dynbg_tone", "bg_dynbg_randomize", "bg_dynbg_randomize_positions"];
export const TsDynbgInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder", "binding", "opts"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const node = () => (props.binding && props.binding.node) || null;
    const legacy = (k) => { const n = node(); return n ? getPath(n.props, "legacy." + k) : undefined; };
    const setLegacy = (k, v) => { if (props.binding) props.binding.set("legacy." + k, v === undefined ? "" : v); };
    const config = () => {
      if (!props.ctl.config || !props.binding) return {};
      try { return JSON.parse(props.binding.get(sibling(props.ctl, props.ctl.config)) || "{}") || {}; } catch (_) { return {}; }
    };
    const current = () => {
      if (props.ctl.config) {
        const c = config();
        return { key: props.modelValue || "", config: c };
      }
      const fields = {};
      for (const k of ["bg_dynbg_overlay", "bg_dynbg_modes", "bg_dynbg_knobs", "bg_dynbg_animate", "bg_dynbg_v", ...CONTAINER_FLAT]) fields[k] = legacy(k);
      return { key: props.modelValue || "", fields };
    };
    const label = computed(() => { void state.version; return props.modelValue ? props.modelValue.replace(/[-_]/g, " ") : "None"; });
    const choose = async () => {
      const api = hostApi();
      if (!api || !api.pickDynbg) { toast("Open the builder from the edit screen to choose a background.", true); return; }
      const cur = current();
      let modes = null, knobs = {}, animateOff = false;
      if (props.ctl.config) {
        modes = api.modesFromConfig ? api.modesFromConfig(cur.config) : (cur.config.modes || null);
        knobs = cur.config.knobs || {};
        animateOff = cur.config.animate === false;
      } else {
        const f = cur.fields;
        modes = api.modesFromConfig ? api.modesFromConfig({ modes: f.bg_dynbg_modes, overlay: f.bg_dynbg_overlay,
          colors: f.bg_dynbg_colors, overlay_scope: f.bg_dynbg_overlay_scope, overlay_size: f.bg_dynbg_overlay_size,
          overlay_intensity: f.bg_dynbg_overlay_intensity, randomize_colors: f.bg_dynbg_randomize_colors || f.bg_dynbg_randomize,
          randomize_positions: f.bg_dynbg_randomize_positions || f.bg_dynbg_randomize, tone: f.bg_dynbg_tone }) : (f.bg_dynbg_modes || null);
        knobs = f.bg_dynbg_knobs || {};
        animateOff = f.bg_dynbg_animate === false;
      }
      const r = await api.pickDynbg({ key: cur.key, modes, animateOff, knobs });
      if (!r) return;
      const hasModes = r.modes && typeof r.modes === "object" && Object.keys(r.modes).length;
      const hasKnobs = r.knobs && typeof r.knobs === "object" && Object.keys(r.knobs).length;
      if (props.ctl.config) {
        const cfg = {};
        if (hasModes) cfg.modes = r.modes;
        if (r.animateOff) cfg.animate = false;
        if (hasKnobs) cfg.knobs = r.knobs;
        props.binding.set(sibling(props.ctl, props.ctl.config), Object.keys(cfg).length ? JSON.stringify(cfg) : "");
        emit(ctx, r.key || "");
        return;
      }
      emit(ctx, r.key || "");
      setLegacy("bg_dynbg_v", r.key ? (r.version || 2) : "");
      for (const k of CONTAINER_FLAT) setLegacy(k, "");
      if (hasModes) {
        setLegacy("bg_dynbg_modes", r.modes);
        const ov = ["light", "dark"].map((m) => (r.modes[m] || {}).overlay).find(Boolean);
        setLegacy("bg_dynbg_overlay", ov || "");
      } else {
        setLegacy("bg_dynbg_modes", "");
        setLegacy("bg_dynbg_overlay", "");
      }
      setLegacy("bg_dynbg_animate", r.animateOff ? false : "");
      setLegacy("bg_dynbg_knobs", hasKnobs ? r.knobs : "");
    };
    return { label, choose, clear: () => emit(ctx, "") };
  },
  template: `<div class="hb-row hb-tsdynbg">
    <button type="button" class="btn btn--xs" @click="choose">{{ modelValue ? 'Change…' : 'Choose…' }}</button>
    <span class="hb-sub">{{ label }}</span>
  </div>`,
});

export const TsLibraryItemsInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder", "binding"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const libId = computed(() => { void state.version; return props.binding ? Number(props.binding.get(sibling(props.ctl, "library_id")) || 0) : 0; });
    const lib = computed(() => (TS.libraries || []).find((l) => l.id === libId.value));
    const chosen = computed(() => new Set((Array.isArray(props.modelValue) ? props.modelValue : []).map(Number)));
    const toggle = (id, on) => {
      const next = (lib.value ? lib.value.items : []).map((i) => i.id).filter((x) => (x === id ? on : chosen.value.has(x)));
      emit(ctx, next);
    };
    return { lib, chosen, toggle };
  },
  template: `<div class="hb-tschecks">
    <p v-if="!lib" class="hb-help">Choose a library first.</p>
    <label v-for="it in (lib ? lib.items : [])" :key="it.id" class="hb-check"><input type="checkbox" :checked="chosen.has(it.id)"
      @change="toggle(it.id, $event.target.checked)"> <span>{{ it.title || ('Item ' + it.id) }}</span></label>
  </div>`,
});

export const TsHiddenInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder"],
  template: `<span hidden></span>`,
});

/* The site's mega menus (the header's Site menu): each opens in the builder
   in place of the header, and Exit comes back (page_builder_host.js
   openDocument). */
export const TsMegamenusInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder"],
  setup() {
    const list = TS.megamenus || [];
    const edit = (m) => {
      const api = hostApi();
      if (!api || !api.openDocument) { toast("Open the builder from the Header screen to edit a mega menu.", true); return; }
      api.openDocument({ builder: m.builder, save: m.save, preview: m.preview, kind: "megamenu" });
    };
    return { list, edit };
  },
  template: `<div class="hb-tsmm">
    <p v-if="!list.length" class="hb-help">No menu item has a mega menu. Switch one on in the item's settings on the Header screen's Menu tab.</p>
    <button v-for="m in list" :key="m.id" type="button" class="hb-tsicon__btn" @click="edit(m)" :title="'Edit the ' + m.label + ' mega menu'">
      <span class="hb-tsicon__name">{{ m.label }}</span><span class="hb-tsmm__edit">Edit</span></button>
  </div>`,
});

export const TS_INPUTS = {
  ts_color: TsColorInput, ts_media: TsMediaInput, ts_icon: TsIconInput, ts_lines: TsLinesInput, ts_colors: TsColorsInput,
  ts_dynbg: TsDynbgInput, ts_library_items: TsLibraryItemsInput, ts_hidden: TsHiddenInput,
  ts_megamenus: TsMegamenusInput,
};
