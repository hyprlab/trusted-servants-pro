/* Type: the font picker (Google Fonts, the global fonts, uploaded fonts)
   and the typography input around it. */
import { isEmpty, isPlainObject } from "./compiler.js";
import { state, typographyPresets as storePresets } from "./store.js";
import { HbIcon, closeOnOutside, emit, objOf, ph, subUpdate } from "./controls-base.js";
import { ButtonbarInput, UnitInput } from "./controls-basic.js";
import { ColorInput } from "./controls-color.js";

const { defineComponent, computed, ref, onMounted } = window.Vue;

/* ———— Fonts ———— */
let fontList = null;
export async function loadFonts() {
  if (fontList) return fontList;
  fontList = await fetch("/static/builder/data/google-fonts.json").then((r) => r.json());
  window.HB_FONTS = Object.fromEntries(fontList.map((f) => [f.f, f]));
  return fontList;
}

export const FontInput = defineComponent({
  props: ["modelValue", "placeholder"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const open = ref(false);
    const root = ref(null);
    closeOnOutside(root, open);
    const q = ref("");
    const list = ref([]);
    onMounted(async () => { list.value = await loadFonts(); });
    const builtin = computed(() => {
      const custom = ((state.styles.typography || {}).custom_fonts || state.styles.custom_fonts || []).map((f) => ({ v: f.family, l: f.family + " (uploaded)" }));
      return [{ v: "var(--hw-font-body)", l: "Body font" }, { v: "var(--hw-font-heading)", l: "Headings font" },
        { v: "system-ui, -apple-system, sans-serif", l: "System sans-serif" },
        { v: "Georgia, 'Times New Roman', serif", l: "System serif" },
        { v: "ui-monospace, Menlo, monospace", l: "System monospace" }, ...custom];
    });
    const found = computed(() => {
      const s = q.value.trim().toLowerCase();
      const all = list.value;
      return (s ? all.filter((f) => f.f.toLowerCase().includes(s)) : all).slice(0, 80);
    });
    const label = computed(() => {
      const b = builtin.value.find((x) => x.v === props.modelValue);
      return b ? b.l : props.modelValue || "";
    });
    const pick = (v) => { emit(ctx, v); open.value = false; q.value = ""; };
    return { root, open, q, found, builtin, label, pick };
  },
  template: `<div class="hb-font" ref="root" @keydown.esc="open = false">
    <button type="button" class="hb-input hb-font__btn" @click="open = !open" :style="{ fontFamily: modelValue && !modelValue.startsWith('var') ? modelValue : '' }">
      {{ label || (placeholder ? 'Default (' + placeholder + ')' : 'Default') }}</button>
    <div v-if="open" class="hb-pop hb-font__pop">
      <input class="hb-input" v-model="q" placeholder="Search Google Fonts" autofocus>
      <div class="hb-font__list">
        <button type="button" class="hb-font__opt" @click="pick('')">Default</button>
        <template v-if="!q"><button v-for="b in builtin" :key="b.v" type="button" class="hb-font__opt" @click="pick(b.v)">{{ b.l }}</button></template>
        <button v-for="f in found" :key="f.f" type="button" class="hb-font__opt" @click="pick(f.f)">{{ f.f }} <small>{{ f.c }}</small></button>
      </div>
    </div>
  </div>`,
});

/* The global typography presets (Global Settings > Typography): {id, name}. */
function typographyPresets() {
  return storePresets().filter((p) => p && p.id);
}

const TYPO_UNITS = {
  size: { units: ["px", "em", "rem", "%", "vw", "custom"], min: 10, max: 128, step: 1 },
  line_height: { units: ["custom", "px", "em", "rem"], default_unit: "custom", min: 1, max: 3, step: 0.1 },
  spacing: { units: ["px", "em", "rem", "custom"], min: 0.1, max: 3, step: 0.1, default_unit: "px" },
  offset: { units: ["px", "em", "rem", "%", "custom"] },
  thickness: { units: ["px", "%", "em", "custom"], default_unit: "px" },
};
const TYPO_BARS = {
  style: [{ value: "normal", label: "Normal", icon: "type" }, { value: "italic", label: "Italic", icon: "italic" }],
  line: [{ value: "underline", label: "Underline", icon: "underline" }, { value: "overline", label: "Overline", icon: "minus" },
    { value: "line-through", label: "Line-through", icon: "strikethrough" }, { value: "none", label: "None", icon: "ban" }],
  transform: [{ value: "uppercase", label: "AA" }, { value: "lowercase", label: "aa" }, { value: "capitalize", label: "Aa" }, { value: "none", label: "None" }],
  direction: [{ value: "ltr", label: "ltr" }, { value: "rtl", label: "rtl" }],
  wrap: [{ value: "wrap", label: "Wrap" }, { value: "nowrap", label: "Nowrap" }, { value: "balance", label: "Balance" }, { value: "pretty", label: "Pretty" }],
};
const DECO_STYLES = ["solid", "double", "dotted", "dashed", "wavy"];

/* Breakdance's typography control: a global typography preset, or custom
   type: Font Family, Font Size, Weight, Line Height, and in Advanced:
   Letter Spacing, Word Spacing, Style, Decoration (line, underline offset,
   color, style, thickness), Transform, Direction and Text Wrap. The row
   around it sets it per breakpoint and, where Breakdance has it, for hover.
   Value: {family, size, weight, line_height, letter_spacing, word_spacing,
   style, decoration, decoration_color, decoration_style,
   decoration_thickness, underline_offset, transform, direction, wrap} or
   {preset, previous: {...the custom value}} (csstpl.py TYPO). */
export const TypographyInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder"], emits: ["update:modelValue"],
  components: { FontInput, UnitInput, ColorInput, ButtonbarInput, HbIcon },
  setup(props, ctx) {
    const val = computed(() => objOf(props.modelValue));
    const v = (k) => val.value[k];
    const set = (k, x) => subUpdate(props, ctx, k, x);
    const presets = computed(typographyPresets);
    const preset = computed(() => (typeof val.value.preset === "string" ? val.value.preset : ""));
    const presetName = computed(() => { const p = presets.value.find((x) => x.id === preset.value); return p ? p.name || p.id : preset.value; });
    const choosePreset = (id) => {
      if (!id) {
        const prev = objOf(val.value.previous);
        return emit(ctx, Object.keys(prev).length ? Object.assign({}, prev) : "");
      }
      const custom = Object.assign({}, val.value);
      delete custom.preset;
      delete custom.previous;
      const out = { preset: id };
      if (Object.keys(custom).length) out.previous = custom;
      else if (isPlainObject(val.value.previous)) out.previous = val.value.previous;
      emit(ctx, out);
    };
    const advanced = ref(false);
    const deco = ref(false);
    const advancedSet = computed(() => ["letter_spacing", "word_spacing", "style", "decoration", "decoration_color", "decoration_style",
      "decoration_thickness", "underline_offset", "transform", "direction", "wrap"].some((k) => !isEmpty(val.value[k])));
    const decoSet = computed(() => ["decoration", "decoration_color", "decoration_style", "decoration_thickness", "underline_offset"].some((k) => !isEmpty(val.value[k])));
    const legacy = computed(() => !!(props.ctl && Array.isArray(props.ctl.css) && props.ctl.css.length));
    const lines = computed(() => String(val.value.decoration || "").split(/\s+/).filter(Boolean));
    const toggleLine = (x) => {
      let next;
      if (x === "none") next = lines.value.includes("none") ? [] : ["none"];
      else {
        const cur = lines.value.filter((l) => l !== "none");
        next = cur.includes(x) ? cur.filter((l) => l !== x) : [...cur, x];
      }
      set("decoration", next.join(" "));
    };
    const weights = ["100", "200", "300", "400", "500", "600", "700", "800", "900"];
    const noPreset = computed(() => !!props.ctl && props.ctl.type === "custom_typography");
    return { v, set, ph: (k) => ph(props, k), presets, preset, noPreset, presetName, choosePreset, advanced, deco, advancedSet, decoSet,
      legacy, lines, toggleLine, weights, U: TYPO_UNITS, B: TYPO_BARS, DECO_STYLES, state };
  },
  template: `<div class="hb-typo">
    <div v-if="!noPreset" class="hb-typo__row"><span class="hb-sub">Preset</span>
      <select class="hb-input" :value="preset" @change="choosePreset($event.target.value)">
        <option value="">Custom</option><option v-for="p in presets" :key="p.id" :value="p.id">{{ p.name || p.id }}</option>
        <option v-if="preset && !presets.some((p) => p.id === preset)" :value="preset">{{ preset }}</option></select></div>
    <p v-if="preset" class="hb-help">Uses the global preset {{ presetName }}. Choose Custom to set the type here.</p>
    <template v-else>
      <div class="hb-typo__row"><span class="hb-sub">Font Family</span><FontInput :modelValue="v('family')" :placeholder="ph('family')" @update:modelValue="set('family', $event)"/></div>
      <div class="hb-typo__row"><span class="hb-sub">Font Size</span><UnitInput :ctl="U.size" :modelValue="v('size')" :placeholder="ph('size')" @update:modelValue="set('size', $event)"/></div>
      <div class="hb-typo__row"><span class="hb-sub">Weight</span><select class="hb-input" :value="v('weight') ?? ''" @change="set('weight', $event.target.value)">
        <option value="">{{ ph('weight') ? 'Default (' + ph('weight') + ')' : 'Default' }}</option><option v-for="w in weights" :key="w" :value="w">{{ w }}</option></select></div>
      <div class="hb-typo__row"><span class="hb-sub">Line Height</span><UnitInput :ctl="U.line_height" :modelValue="v('line_height')" :placeholder="ph('line_height')" @update:modelValue="set('line_height', $event)"/></div>
      <div v-if="legacy || v('color')" class="hb-typo__row"><span class="hb-sub">Color</span><ColorInput :ctl="{}" :modelValue="v('color')" :placeholder="ph('color')" @update:modelValue="set('color', $event)"/></div>
      <div class="hb-subacc" :class="{ 'is-open': advanced }">
        <button type="button" class="hb-subacc__head" @click="advanced = !advanced" :aria-expanded="advanced"><span :class="{ 'is-set': advancedSet }">Advanced</span><HbIcon name="chevron-down" :size="13" class="hb-sec__caret"/></button>
        <div v-if="advanced" class="hb-subacc__body">
          <div class="hb-typo__row"><span class="hb-sub">Letter Spacing</span><UnitInput :ctl="U.spacing" :modelValue="v('letter_spacing')" :placeholder="ph('letter_spacing')" @update:modelValue="set('letter_spacing', $event)"/></div>
          <div class="hb-typo__row"><span class="hb-sub">Word Spacing</span><UnitInput :ctl="U.spacing" :modelValue="v('word_spacing')" :placeholder="ph('word_spacing')" @update:modelValue="set('word_spacing', $event)"/></div>
          <div class="hb-typo__row"><span class="hb-sub">Style</span><ButtonbarInput :ctl="{ options: B.style }" :modelValue="v('style')" :placeholder="ph('style')" @update:modelValue="set('style', $event)"/></div>
          <div class="hb-subacc" :class="{ 'is-open': deco }">
            <button type="button" class="hb-subacc__head" @click="deco = !deco" :aria-expanded="deco"><span :class="{ 'is-set': decoSet }">Decoration</span><HbIcon name="chevron-down" :size="13" class="hb-sec__caret"/></button>
            <div v-if="deco" class="hb-subacc__body">
              <div class="hb-field"><span class="hb-sub">Line</span>
                <div class="hb-bar" role="group">
                  <button v-for="o in B.line" :key="o.value" type="button" class="hb-bar__btn" :class="{ 'is-on': lines.includes(o.value) }" :title="o.label" :aria-pressed="lines.includes(o.value)" @click="toggleLine(o.value)"><HbIcon :name="o.icon" :size="15"/></button>
                </div></div>
              <div class="hb-typo__row"><span class="hb-sub">Underline Offset</span><UnitInput :ctl="U.offset" :modelValue="v('underline_offset')" :placeholder="ph('underline_offset')" @update:modelValue="set('underline_offset', $event)"/></div>
              <div class="hb-typo__row"><span class="hb-sub">Color</span><ColorInput :modelValue="v('decoration_color')" :placeholder="ph('decoration_color')" @update:modelValue="set('decoration_color', $event)"/></div>
              <div class="hb-typo__row"><span class="hb-sub">Style</span><select class="hb-input" :value="v('decoration_style') ?? ''" @change="set('decoration_style', $event.target.value)">
                <option value="">Default</option><option v-for="s in DECO_STYLES" :key="s" :value="s">{{ s }}</option></select></div>
              <div class="hb-typo__row"><span class="hb-sub">Thickness</span><UnitInput :ctl="U.thickness" :modelValue="v('decoration_thickness')" :placeholder="ph('decoration_thickness')" @update:modelValue="set('decoration_thickness', $event)"/></div>
            </div>
          </div>
          <div class="hb-typo__row"><span class="hb-sub">Transform</span><ButtonbarInput :ctl="{ options: B.transform }" :modelValue="v('transform')" :placeholder="ph('transform')" @update:modelValue="set('transform', $event)"/></div>
          <div class="hb-typo__row"><span class="hb-sub">Direction</span><ButtonbarInput :ctl="{ options: B.direction }" :modelValue="v('direction')" :placeholder="ph('direction')" @update:modelValue="set('direction', $event)"/></div>
          <div class="hb-field"><span class="hb-sub">Text Wrap</span><ButtonbarInput :ctl="{ options: B.wrap }" :modelValue="v('wrap')" :placeholder="ph('wrap')" @update:modelValue="set('wrap', $event)"/></div>
        </div>
      </div>
    </template>
  </div>`,
});
