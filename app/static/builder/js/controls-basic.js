/* The plain inputs: text, textarea, code and rich text; number, unit
   and slider; select, checklist, buttonbar and toggle; date, time, URL and
   secret. */
import { boot } from "./store.js";
import { HbIcon, emit, unitParts } from "./controls-base.js";

const { defineComponent, computed, ref, watch, onMounted } = window.Vue;

const KEYWORDS = ["auto", "none", "inherit", "initial", "fit-content", "max-content", "min-content"];

/* ———— Simple inputs ———— */

export const TextInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder"], emits: ["update:modelValue"],
  template: `<input class="hb-input" type="text" :value="modelValue ?? ''" :placeholder="placeholderText"
    @input="$emit('update:modelValue', $event.target.value)" spellcheck="false">`,
  computed: { placeholderText() { return this.placeholder !== undefined && this.placeholder !== null && typeof this.placeholder !== "object" ? String(this.placeholder) : (this.ctl.placeholder || ""); } },
});

export const TextareaInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder"], emits: ["update:modelValue"],
  template: `<textarea class="hb-input hb-textarea" rows="4" :value="modelValue ?? ''" :placeholder="ctl.placeholder || ''"
    @input="$emit('update:modelValue', $event.target.value)"></textarea>`,
});

const CODE_LANGS = { css: "CSS", html: "HTML", javascript: "JavaScript", "x-php": "PHP" };

/* Breakdance's code control: a monospace editor for its language, tab
   indents, and its autofill (codeOptions.autofillOnEmpty) on an empty
   focus. */
export const CodeInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  template: `<div class="hb-codein" :data-lang="ctl.lang || ''">
    <span v-if="ctl.lang" class="hb-codein__lang">{{ langs[ctl.lang] || ctl.lang }}</span>
    <textarea class="hb-input hb-code" rows="8" spellcheck="false" :value="modelValue ?? ''"
    :placeholder="ctl.placeholder || (ctl.lang === 'css' ? '%%SELECTOR%% { }' : '')"
    @focus="autofill" @keydown.tab.prevent="tab" @input="$emit('update:modelValue', $event.target.value)"></textarea></div>`,
  data() { return { langs: CODE_LANGS }; },
  methods: {
    autofill(e) {
      if (!this.ctl.autofill || (this.modelValue ?? "") !== "") return;
      e.target.value = this.ctl.autofill;
      this.$emit("update:modelValue", this.ctl.autofill);
    },
    tab(e) {
      const t = e.target, s = t.selectionStart;
      t.value = t.value.slice(0, s) + "  " + t.value.slice(t.selectionEnd);
      t.selectionStart = t.selectionEnd = s + 2;
      this.$emit("update:modelValue", t.value);
    },
  },
});

const hasRange = (ctl) => !!ctl && ctl.min !== undefined && ctl.min !== null && ctl.max !== undefined && ctl.max !== null;

/* Breakdance's number control: a number, with a range slider before it
   when the control has a range (rangeOptions min, max, step). */
export const NumberInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder"], emits: ["update:modelValue"],
  computed: {
    ranged() { return hasRange(this.ctl); },
    suffix() { return Array.isArray(this.ctl.units) && this.ctl.units.length === 1 ? this.ctl.units[0] : ""; },
    rangeValue() {
      const n = Number(this.modelValue ?? (typeof this.placeholder === "object" ? undefined : this.placeholder));
      return Number.isFinite(n) ? n : this.ctl.min;
    },
  },
  template: `<div class="hb-number" :class="{ 'has-range': ranged }">
    <input v-if="ranged" class="hb-range" type="range" :min="ctl.min" :max="ctl.max"
      :step="ctl.step || 1" :value="rangeValue" @input="set($event.target.value)">
    <input class="hb-input" type="number" :value="modelValue ?? ''" :min="ctl.min" :max="ctl.max" :step="ctl.step || 'any'"
      :placeholder="placeholder ?? ctl.placeholder ?? ''" @input="set($event.target.value)">
    <span v-if="suffix" class="hb-number__unit">{{ suffix }}</span>
  </div>`,
  methods: { set(v) { this.$emit("update:modelValue", v === "" ? "" : Number(v)); } },
});

/* Breakdance's unit control: a number and its unit from the control's
   units (Breakdance's own list when it names none); "custom" (or "calc")
   takes any CSS value as text, "auto" and other keywords are values of
   their own; a range slider when the control has a range. Values are
   strings: "20px", "auto", "calc(100% - 2rem)". */
const DEFAULT_UNITS = ["px", "%", "em", "rem", "vw", "vh", "svw", "svh", "auto", "custom"];
const FREE_UNITS = ["custom", "calc"];

export const UnitInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder", "compact"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const units = computed(() => {
      const u = props.ctl && props.ctl.units;
      return Array.isArray(u) && u.length ? u : DEFAULT_UNITS;
    });
    const ratio = computed(() => units.value.includes("ratio"));
    const lengths = computed(() => units.value.filter((u) => !FREE_UNITS.includes(u) && !KEYWORDS.includes(u) && u !== "ratio"));
    const fallbackUnit = () => {
      const d = props.ctl && props.ctl.default_unit;
      if (d && units.value.includes(d)) return d;
      return lengths.value[0] || (ratio.value ? "ratio" : units.value[0]) || "";
    };
    // The unit a value shows: its own, a keyword, or "custom" for free text.
    const modeOf = (v) => {
      const p = unitParts(v);
      if (p.num === "") return null;
      if (p.raw) return KEYWORDS.includes(p.num) ? p.num : (units.value.includes("calc") && !units.value.includes("custom") ? "calc" : "custom");
      if (p.unit) return p.unit;
      return ratio.value ? "ratio" : (units.value.includes("custom") ? "custom" : "");
    };
    const parts = computed(() => unitParts(props.modelValue));
    const unit = ref(modeOf(props.modelValue) ?? fallbackUnit());
    watch(() => props.modelValue, (v) => { const m = modeOf(v); if (m !== null) unit.value = m; });
    const free = computed(() => FREE_UNITS.includes(unit.value));
    const keyword = computed(() => KEYWORDS.includes(unit.value));
    const numUnit = () => {
      const u = free.value || keyword.value ? fallbackUnit() : unit.value;
      return u === "ratio" || FREE_UNITS.includes(u) || KEYWORDS.includes(u) ? "" : u;
    };
    const ph = computed(() => {
      const p = props.placeholder;
      if (p === undefined || p === null || typeof p === "object") return (props.ctl && props.ctl.placeholder) || "";
      return String(p);
    });
    const shown = computed(() => {
      if (keyword.value) return unit.value;
      if (free.value || parts.value.raw) return props.modelValue ?? "";
      return parts.value.num;
    });
    const onNum = (raw) => {
      const v = String(raw).trim();
      if (v === "") return emit(ctx, "");
      if (/^-?\d*\.?\d+$/.test(v)) return emit(ctx, free.value ? v : v + numUnit());
      const m = v.match(/^(-?\d*\.?\d+)\s*([a-z%]+)$/i);
      if (m) { unit.value = m[2]; return emit(ctx, m[1] + m[2]); }
      if (!free.value && units.value.some((u) => FREE_UNITS.includes(u))) unit.value = units.value.includes("custom") ? "custom" : "calc";
      emit(ctx, v);
    };
    const onUnit = (u) => {
      const prev = unit.value;
      unit.value = u;
      if (KEYWORDS.includes(u)) return emit(ctx, u);
      if (FREE_UNITS.includes(u)) {
        if (u === "calc" && (props.modelValue ?? "") === "") emit(ctx, "calc()");
        return;
      }
      if (KEYWORDS.includes(prev)) return emit(ctx, "");
      if (parts.value.num !== "" && !parts.value.raw) emit(ctx, parts.value.num + (u === "ratio" ? "" : u));
    };
    const step = (e, dir) => {
      const p = unitParts(props.modelValue || (typeof props.placeholder === "object" ? "" : props.placeholder) || "0");
      if (p.raw) return;
      const by = (e.shiftKey ? 10 : e.altKey ? 0.1 : 1) * dir;
      const n = Math.round((parseFloat(p.num || "0") + by) * 100) / 100;
      emit(ctx, n + (p.unit || numUnit()));
    };
    const ranged = computed(() => hasRange(props.ctl) && !keyword.value && !(free.value && parts.value.raw));
    const rangeValue = computed(() => {
      const p = parts.value.num !== "" && !parts.value.raw ? parts.value : unitParts(typeof props.placeholder === "object" ? "" : props.placeholder);
      const n = parseFloat(p.num);
      return Number.isFinite(n) ? n : props.ctl.min;
    });
    const onRange = (v) => emit(ctx, String(v) + (free.value ? "" : numUnit()));
    const options = computed(() => (units.value.includes(unit.value) || unit.value === "" ? units.value : [...units.value, unit.value]));
    return { units, options, parts, unit, shown, free, keyword, onNum, onUnit, step, ph, ranged, rangeValue, onRange, ratio };
  },
  template: `<div class="hb-unitwrap" :class="{ 'has-range': ranged }">
    <input v-if="ranged" class="hb-range" type="range" :min="ctl.min" :max="ctl.max" :step="ctl.step || 1" :value="rangeValue"
      @input="onRange($event.target.value)" tabindex="-1">
    <div class="hb-unit" :class="{ 'is-compact': compact, 'is-free': free }">
      <input class="hb-input" type="text" :value="shown" :disabled="keyword"
        :placeholder="ph" spellcheck="false" @change="onNum($event.target.value)"
        @keydown.up.prevent="step($event, 1)" @keydown.down.prevent="step($event, -1)">
      <select v-if="options.length > 1" class="hb-unit__sel" :value="unit" @change="onUnit($event.target.value)" tabindex="-1" aria-label="Unit">
        <option v-if="unit === ''" value="">–</option>
        <option v-for="u in options" :key="u" :value="u">{{ u }}</option>
      </select>
      <span v-else-if="!ratio && options[0]" class="hb-unit__sel hb-unit__one">{{ options[0] }}</span>
    </div>
  </div>`,
});

/* Options a select can take from the site itself (options_from). */
export function optionsFrom(source) {
  // TS Pro's own lists (fonts, officers, libraries, blog categories and
  // tags, forms) come with the builder (builder_routes._pick_lists).
  const ts = boot.tspro || {};
  const list = { tags: boot.tags, authors: boot.authors, collections: boot.collections, pages: boot.pages,
    blocks: boot.blocks, popups: boot.popups, headers: boot.headers, footers: boot.footers,
    fonts: ts.fonts, officers: ts.officers, libraries: ts.libraries, blog_categories: ts.blog_categories,
    blog_tags: ts.blog_tags, forms: ts.forms }[source] || [];
  return list.map((x) => ({ value: x.id, label: x.title || x.name }));
}

function optionsOf(ctl) {
  return ctl.options_from ? optionsFrom(ctl.options_from) : (ctl.options || []);
}

export const SelectInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder"], emits: ["update:modelValue"],
  template: `<select class="hb-input hb-select" :value="modelValue ?? (placeholder ?? '')" @change="pick($event.target.value)">
    <option v-if="!hasEmpty" value="">{{ placeholder !== undefined && placeholder !== null && placeholder !== '' ? 'Default (' + labelOf(placeholder) + ')' : 'Default' }}</option>
    <option v-for="o in options" :key="o.value" :value="o.value">{{ o.label }}</option>
  </select>`,
  computed: {
    options() { return optionsOf(this.ctl); },
    hasEmpty() { return this.options.some((o) => o.value === ""); },
  },
  methods: {
    labelOf(v) { const o = this.options.find((x) => String(x.value) === String(v)); return o ? o.label : v; },
    pick(v) {
      const o = this.options.find((x) => String(x.value) === v);
      this.$emit("update:modelValue", o && typeof o.value === "number" ? o.value : v);
    },
  },
});

/* Several choices from a list: a list of values. */
export const ChecklistInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const options = computed(() => optionsOf(props.ctl));
    const list = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []));
    const toggle = (v, on) => {
      const n = on ? [...list.value.filter((x) => x !== v), v] : list.value.filter((x) => x !== v);
      emit(ctx, n.length ? n : "");
    };
    return { options, list, toggle };
  },
  template: `<div class="hb-picklist">
    <p v-if="!options.length" class="hb-help">Nothing to choose from yet.</p>
    <label v-for="o in options" :key="o.value" class="hb-check"><input type="checkbox" :checked="list.includes(o.value)" @change="toggle(o.value, $event.target.checked)"> {{ o.label }}</label>
  </div>`,
});

export const ButtonbarInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder"], emits: ["update:modelValue"],
  components: { HbIcon },
  template: `<div class="hb-bar" v-seg role="radiogroup">
    <button v-for="o in ctl.options" :key="o.value" type="button" class="hb-bar__btn"
      :class="{ 'is-on': current === o.value, 'is-inherited': modelValue === undefined && placeholder === o.value }"
      :title="o.label" :aria-pressed="current === o.value" @click="pick(o.value)">
      <HbIcon v-if="o.icon" :name="o.icon" :size="16"/><span v-else>{{ o.label }}</span>
    </button>
  </div>`,
  computed: { current() { return this.modelValue; } },
  methods: { pick(v) { this.$emit("update:modelValue", this.modelValue === v ? "" : v); } },
});

export const ToggleInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder"], emits: ["update:modelValue"],
  // TS Pro: a block field that is on unless turned off (ctl.on_when_unset).
  template: `<input class="switch" type="checkbox" :checked="modelValue === undefined || modelValue === null ? (ctl.on_when_unset || !!placeholder) : !!modelValue"
    @change="$emit('update:modelValue', $event.target.checked)">`,
});

export const DateInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  template: `<input class="hb-input" type="datetime-local" :value="modelValue ?? ''" @input="$emit('update:modelValue', $event.target.value)">`,
});

/* ———— Rich text ———— */
export const RichInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const el = ref(null);
    const source = ref(false);
    const sync = () => { if (el.value && el.value.innerHTML !== (props.modelValue || "")) el.value.innerHTML = props.modelValue || ""; };
    onMounted(sync);
    watch(() => props.modelValue, () => { if (document.activeElement !== el.value) sync(); });
    const input = () => emit(ctx, el.value.innerHTML);
    const cmd = (c, v) => {
      el.value.focus();
      if (c === "createLink") {
        v = prompt("Link address", "https://");
        if (!v) return;
      }
      document.execCommand(c, false, v || null);
      input();
    };
    return { el, source, input, cmd, sync };
  },
  template: `<div class="hb-rich">
    <div class="hb-rich__bar">
      <select class="hb-rich__block" @change="cmd('formatBlock', $event.target.value); $event.target.value = ''">
        <option value="">Style</option><option value="p">Paragraph</option><option value="h2">Heading 2</option><option value="h3">Heading 3</option><option value="h4">Heading 4</option><option value="blockquote">Quote</option><option value="pre">Code</option></select>
      <button type="button" @mousedown.prevent="cmd('bold')" title="Bold"><b>B</b></button>
      <button type="button" @mousedown.prevent="cmd('italic')" title="Italic"><i>I</i></button>
      <button type="button" @mousedown.prevent="cmd('underline')" title="Underline"><u>U</u></button>
      <button type="button" @mousedown.prevent="cmd('createLink')" title="Link">🔗</button>
      <button type="button" @mousedown.prevent="cmd('insertUnorderedList')" title="Bulleted list">•</button>
      <button type="button" @mousedown.prevent="cmd('insertOrderedList')" title="Numbered list">1.</button>
      <button type="button" @mousedown.prevent="cmd('removeFormat')" title="Clear formatting">⌫</button>
      <button type="button" :class="{ 'is-on': source }" @click="source = !source; $nextTick(sync)" title="HTML">&lt;/&gt;</button>
    </div>
    <textarea v-if="source" class="hb-input hb-code" rows="8" :value="modelValue || ''" @input="$emit('update:modelValue', $event.target.value)"></textarea>
    <div v-else ref="el" class="hb-rich__area" contenteditable="true" @input="input"></div>
  </div>`,
});

export const SliderInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder"], emits: ["update:modelValue"],
  template: `<div class="hb-slider"><input class="hb-range" type="range" :min="ctl.min ?? 0" :max="ctl.max ?? 100" :step="ctl.step || 1"
    :value="modelValue ?? placeholder ?? ctl.min ?? 0" @input="$emit('update:modelValue', Number($event.target.value))">
    <span class="hb-slider__val">{{ modelValue ?? '' }}</span></div>`,
});

export const UrlInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  template: `<input class="hb-input" type="url" :value="modelValue ?? ''" :placeholder="ctl.placeholder || 'https://'" spellcheck="false"
    @change="$emit('update:modelValue', $event.target.value.trim())">`,
});

export const SecretInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  template: `<input class="hb-input" type="password" autocomplete="off" :value="modelValue ?? ''" :placeholder="ctl.placeholder || ''"
    @change="$emit('update:modelValue', $event.target.value.trim())">`,
});

export const TimeInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  template: `<input class="hb-input" type="time" :value="modelValue ?? ''" @input="$emit('update:modelValue', $event.target.value)">`,
});

export const MultiselectInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  components: { ChecklistInput },
  template: `<ChecklistInput :ctl="ctl" :modelValue="modelValue" @update:modelValue="$emit('update:modelValue', $event)"/>`,
});
