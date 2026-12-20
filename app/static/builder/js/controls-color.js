/* Color: the color input (the global palette, a custom color and its
   opacity, gradients) and the gradient editor it opens. */
import { isPlainObject } from "./compiler.js";
import { boot, globalPalette } from "./store.js";
import { closeOnOutside, emit } from "./controls-base.js";
import { deriveDark } from "./controls-tspro.js";

const { defineComponent, computed, ref, watch } = window.Vue;

/* ———— Color ———— */
function hexToRgb(hex) {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex || "");
  if (!m) return null;
  const n = parseInt(m[1], 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

const isGradient = (v) => /^(repeating-)?(linear|radial|conic)-gradient\(/.test(String(v || "").trim());
/* A color value as text: gradients may come as {"value": "linear-gradient(...)"}. */
const colorText = (v) => (isPlainObject(v) ? String(v.value || "") : (v === null || v === undefined ? "" : String(v)));

/* TS Pro: the site's design colors (Frontend > Design), written as the
   variables its theme defines, var(--fe-<key>). */
const SITE_COLORS = ((boot.tspro || {}).color_tokens || []).filter((t) => t && t.id)
  .map((t) => ({ name: t.name, value: t.value, css: `var(--fe-${t.id.slice(6).replace(/_/g, "-")})` }));
const siteColor = (v) => SITE_COLORS.find((t) => t.css === v);
/* A color as a hex for the automatic dark twin: a site color's own. */
const plainHex = (v) => { const t = siteColor(v); return t ? t.value : v; };
const DARK_MODES = [["same", "Same"], ["auto", "Auto"], ["manual", "Custom"]];

/* The global palette (Global Settings > Colors), gradients only when the
   control takes them. */
function paletteColors(withGradients) {
  return globalPalette().filter((c) => c && c.id && (withGradients || !isGradient(c.value)));
}

/* Breakdance's color control: the global palette, a custom color with its
   opacity, and, when the control takes them (ctl.gradient), gradients
   with Breakdance's gradient editor. Writes a CSS color, a palette
   variable (var(--hw-color-<id>)) or a gradient, as text. */
export const ColorInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const root = ref(null);
    const open = ref(false);
    closeOnOutside(root, open);
    const canGradient = computed(() => !!(props.ctl && props.ctl.gradient));
    const value = computed(() => colorText(props.modelValue));
    /* TS Pro: a color's dark-mode twin, {"value", "dark", "dark_mode"}, which
       the page's dark mode shows (css.py splits it into its own rule). Only
       where a control is (a gradient's stops have none). */
    const canDark = computed(() => !!props.ctl && !(props.ctl.dark === false));
    const twin = computed(() => (isPlainObject(props.modelValue) && typeof props.modelValue.dark === "string" ? props.modelValue : null));
    const darkMode = computed(() => (twin.value ? (twin.value.dark_mode === "auto" ? "auto" : "manual") : "same"));
    const darkValue = computed(() => (twin.value ? twin.value.dark : ""));
    const autoDark = computed(() => deriveDark(plainHex(value.value)));
    const write = (light, dark = darkValue.value, m = darkMode.value) => {
      if (m === "same" || !dark) return emit(ctx, light);
      emit(ctx, m === "auto" ? { value: light, dark, dark_mode: "auto" } : { value: light, dark });
    };
    const setLight = (v) => write(v, darkMode.value === "auto" ? deriveDark(plainHex(v)) : darkValue.value);
    const setDarkMode = (m) => {
      if (m === "same") write(value.value, "", "same");
      else if (m === "auto") write(value.value, autoDark.value, "auto");
      else write(value.value, darkValue.value || autoDark.value || "#ffffff", "manual");
    };
    const setDark = (v) => write(value.value, (v || "").trim(), "manual");
    const mode = ref(isGradient(value.value) ? "gradient" : "solid");
    watch(value, (v) => { if (v) mode.value = isGradient(v) ? "gradient" : "solid"; });
    const palette = computed(() => paletteColors(canGradient.value));
    const resolve = (v) => {
      const site = siteColor(v);
      if (site) return site.value;
      const m = /^var\(--hw-color-([a-z0-9_-]+)\)$/.exec(v || "");
      if (!m) return v;
      const c = palette.value.find((x) => x.id === m[1]);
      return c ? c.value : "transparent";
    };
    const shown = computed(() => value.value || (typeof props.placeholder === "string" ? props.placeholder : colorText(props.placeholder)));
    const swatch = computed(() => resolve(shown.value) || "transparent");
    const darkSwatch = computed(() => (twin.value ? resolve(darkValue.value) || "transparent" : ""));
    const label = computed(() => {
      const site = siteColor(value.value);
      if (site) return site.name;
      const m = /^var\(--hw-color-([a-z0-9_-]+)\)$/.exec(value.value);
      if (!m) return "";
      const c = palette.value.find((x) => x.id === m[1]);
      return c ? c.name : m[1];
    });
    const alpha = computed(() => {
      const m = /rgba?\([^)]*,\s*([\d.]+)\)$/.exec(value.value);
      return m ? Number(m[1]) : 1;
    });
    const hex = computed(() => {
      const v = resolve(value.value);
      if (/^#[0-9a-f]{6}$/i.test(v)) return v;
      if (/^#[0-9a-f]{3}$/i.test(v)) return "#" + v.slice(1).split("").map((c) => c + c).join("");
      const m = /rgba?\((\d+),\s*(\d+),\s*(\d+)/.exec(v);
      if (m) return "#" + [m[1], m[2], m[3]].map((x) => Number(x).toString(16).padStart(2, "0")).join("");
      return "#000000";
    });
    const setHex = (hx) => {
      if (alpha.value < 1) {
        const rgb = hexToRgb(hx);
        setLight(`rgba(${rgb.join(", ")}, ${alpha.value})`);
      } else setLight(hx);
    };
    const setAlpha = (a) => {
      const rgb = hexToRgb(hex.value) || [0, 0, 0];
      setLight(Number(a) >= 1 ? hex.value : `rgba(${rgb.join(", ")}, ${a})`);
    };
    const pickVar = (c) => { setLight(`var(--hw-color-${c.id})`); open.value = false; };
    const pickSite = (t) => { setLight(t.css); open.value = false; };
    const darkHex = computed(() => {
      const v = resolve(darkValue.value);
      if (/^#[0-9a-f]{6}$/i.test(v)) return v;
      if (/^#[0-9a-f]{3}$/i.test(v)) return "#" + v.slice(1).split("").map((c) => c + c).join("");
      return "#000000";
    });
    const darkLabel = computed(() => (siteColor(darkValue.value) || {}).name || "");
    const clear = () => emit(ctx, "");
    const setMode = (m) => {
      mode.value = m;
      if (m === "gradient" && !isGradient(value.value)) {
        const from = value.value && !isGradient(value.value) ? value.value : "#000000";
        emit(ctx, `linear-gradient(180deg, ${from} 0%, rgba(255, 255, 255, 0) 100%)`);
      }
    };
    return { root, open, palette, swatch, label, alpha, hex, value, mode, canGradient, setHex, setAlpha, pickVar, setMode, isGradient,
      canDark, twin, darkMode, darkValue, darkSwatch, darkHex, darkLabel, autoDark, setLight, setDarkMode, setDark, pickSite, clear,
      SITE_COLORS, DARK_MODES };
  },
  template: `<div class="hb-color" ref="root">
    <button type="button" class="hb-color__swatch" :class="{ 'is-gradient': isGradient(swatch), 'is-twin': twin }" :style="{ '--sw': swatch, '--sw-dark': darkSwatch }" @click="open = !open" :aria-expanded="open"
      :aria-label="twin ? 'Choose a color (has a dark-mode color)' : 'Choose a color'" :title="twin ? 'Dark mode: ' + (darkLabel || darkValue) : null"></button>
    <input class="hb-input" type="text" :value="label ? '' : value" :placeholder="label || (typeof placeholder === 'string' ? placeholder : '')"
      spellcheck="false" @change="setLight($event.target.value.trim())">
    <button v-if="value || twin" type="button" class="hb-color__clear" title="Clear" @click="clear">×</button>
    <div v-if="open" class="hb-pop hb-color__pop" @keydown.esc="open = false">
      <div v-if="canGradient" class="hb-bar" v-seg role="tablist">
        <button type="button" class="hb-bar__btn" :class="{ 'is-on': mode === 'solid' }" @click="setMode('solid')">Solid</button>
        <button type="button" class="hb-bar__btn" :class="{ 'is-on': mode === 'gradient' }" @click="setMode('gradient')">Gradient</button>
      </div>
      <template v-if="mode === 'gradient' && canGradient">
        <GradientEditor :modelValue="isGradient(value) ? value : ''" @update:modelValue="$emit('update:modelValue', $event)"/>
      </template>
      <template v-else>
        <div class="hb-color__custom">
          <input type="color" :value="hex" @input="setHex($event.target.value)" aria-label="Color">
          <label class="hb-color__alpha">Opacity <input type="range" min="0" max="1" step="0.01" :value="alpha" @input="setAlpha($event.target.value)"></label>
          <span class="hb-sub">{{ Math.round(alpha * 100) }}%</span>
        </div>
        <div class="hb-swatches">
          <button v-for="c in ['transparent', '#ffffff', '#000000', 'currentColor']" :key="c" type="button" class="hb-swatch" :style="{ '--sw': c === 'currentColor' ? '#888' : c }" :title="c" @click="setLight(c); open = false"></button>
        </div>
      </template>
      <template v-if="SITE_COLORS.length && mode !== 'gradient'">
        <div class="hb-pop__label">Design colors</div>
        <div class="hb-swatches">
          <button v-for="t in SITE_COLORS" :key="t.css" type="button" class="hb-swatch" :class="{ 'is-on': value === t.css }"
            :style="{ '--sw': t.value }" :title="t.name" @click="pickSite(t)"></button>
        </div>
      </template>
      <template v-if="palette.length">
        <div class="hb-pop__label">Global colors</div>
        <div class="hb-swatches">
          <button v-for="c in palette" :key="c.id" type="button" class="hb-swatch" :class="{ 'is-on': value === 'var(--hw-color-' + c.id + ')', 'is-gradient': isGradient(c.value) }"
            :style="{ '--sw': c.value }" :title="c.name" @click="pickVar(c)"></button>
        </div>
      </template>
      <template v-if="canDark && mode !== 'gradient'">
        <div class="hb-pop__label">Dark mode</div>
        <div class="hb-bar" v-seg>
          <button v-for="m in DARK_MODES" :key="m[0]" type="button" class="hb-bar__btn" :class="{ 'is-on': darkMode === m[0] }" @click="setDarkMode(m[0])">{{ m[1] }}</button>
        </div>
        <div v-if="darkMode === 'auto'" class="hb-sub hb-color__dark"><i class="hb-swatch" :style="{ '--sw': darkSwatch }"></i>{{ darkValue || 'Choose a color first' }}</div>
        <div v-else-if="darkMode === 'manual'" class="hb-color__custom">
          <input type="color" :value="darkHex" @input="setDark($event.target.value)" aria-label="Dark-mode color">
          <input class="hb-input" type="text" :value="darkLabel ? '' : darkValue" :placeholder="darkLabel || 'Dark-mode color'" spellcheck="false" @change="setDark($event.target.value)">
        </div>
        <select v-if="darkMode === 'manual' && SITE_COLORS.length" class="hb-input hb-select" :value="darkLabel ? darkValue : ''"
          @change="$event.target.value && setDark($event.target.value)" aria-label="A design color for dark mode">
          <option value="">Design color…</option>
          <option v-for="t in SITE_COLORS" :key="t.css" :value="t.css">{{ t.name }}</option></select>
      </template>
    </div>
  </div>`,
});

/* A gradient as Breakdance's gradient editor shows it: linear (angle) or
   radial (shape, position), and its color stops on a bar: drag a stop to
   move it, press the bar to add one, choose one to change its color. */
const RADIAL_AT = [["center", "Center"], ["top", "Top"], ["bottom", "Bottom"], ["left", "Left"], ["right", "Right"],
  ["top left", "Top left"], ["top right", "Top right"], ["bottom left", "Bottom left"], ["bottom right", "Bottom right"]];

export function parseGradient(s) {
  const m = /^(linear|radial)-gradient\((.*)\)$/.exec(String(s || "").trim());
  if (!m) return { kind: "linear", angle: 180, shape: "circle", at: "center", stops: [{ c: "rgba(0, 0, 0, 0.6)", p: 0 }, { c: "rgba(0, 0, 0, 0)", p: 100 }] };
  const parts = m[2].split(/,(?![^(]*\))/).map((x) => x.trim());
  let angle = 180, shape = "circle", at = "center";
  if (m[1] === "linear" && /deg$/.test(parts[0])) angle = parseFloat(parts.shift());
  else if (m[1] === "linear" && /^to /.test(parts[0])) {
    const dir = parts.shift();
    angle = { "to top": 0, "to right": 90, "to bottom": 180, "to left": 270, "to top right": 45, "to bottom right": 135, "to bottom left": 225, "to top left": 315 }[dir] ?? 180;
  } else if (m[1] === "radial" && /^(circle|ellipse|at )/.test(parts[0])) {
    const head = parts.shift();
    const hm = /^(circle|ellipse)?\s*(?:at\s+(.+))?$/.exec(head) || [];
    shape = hm[1] || "ellipse";
    at = hm[2] || "center";
  }
  const stops = parts.map((p, i) => {
    const mm = /^(.*?)\s+(-?[\d.]+)%$/.exec(p);
    return mm ? { c: mm[1], p: Number(mm[2]) } : { c: p, p: parts.length > 1 ? Math.round((i / (parts.length - 1)) * 100) : 0 };
  });
  return { kind: m[1], angle, shape, at, stops };
}

export function buildGradient(x) {
  const stops = x.stops.slice().sort((a, b) => a.p - b.p).map((s) => `${s.c} ${s.p}%`).join(", ");
  return x.kind === "radial" ? `radial-gradient(${x.shape || "circle"} at ${x.at || "center"}, ${stops})` : `linear-gradient(${x.angle}deg, ${stops})`;
}

export const GradientInput = defineComponent({
  props: ["modelValue"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const g = computed(() => parseGradient(colorText(props.modelValue)));
    const current = ref(0);
    const bar = ref(null);
    const build = (x) => emit(ctx, buildGradient(x));
    const set = (k, v) => build(Object.assign({}, g.value, { [k]: v }));
    const setStop = (i, k, v) => { const stops = g.value.stops.map((s) => Object.assign({}, s)); stops[i][k] = v; build(Object.assign({}, g.value, { stops })); };
    const pctAt = (e) => {
      const r = bar.value.getBoundingClientRect();
      return Math.max(0, Math.min(100, Math.round(((e.clientX - r.left) / r.width) * 100)));
    };
    const addAt = (e) => {
      if (e.target !== bar.value) return;
      const p = pctAt(e);
      const near = g.value.stops.reduce((a, s) => (Math.abs(s.p - p) < Math.abs(a.p - p) ? s : a), g.value.stops[0]);
      const added = { c: near ? near.c : "#ffffff", p };
      const stops = [...g.value.stops.map((s) => Object.assign({}, s)), added].sort((a, b) => a.p - b.p);
      current.value = stops.indexOf(added);
      build(Object.assign({}, g.value, { stops }));
    };
    const drag = (i, e) => {
      current.value = i;
      // Stops stay in order: follow the dragged one as it passes others.
      const move = (ev) => {
        const stops = g.value.stops.map((s) => Object.assign({}, s));
        const moving = stops[current.value];
        moving.p = pctAt(ev);
        stops.sort((a, b) => a.p - b.p);
        current.value = stops.indexOf(moving);
        build(Object.assign({}, g.value, { stops }));
      };
      const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
      window.addEventListener("pointermove", move);
      window.addEventListener("pointerup", up);
      e.preventDefault();
    };
    const delStop = (i) => {
      if (g.value.stops.length < 3) return;
      const stops = g.value.stops.slice();
      stops.splice(i, 1);
      current.value = 0;
      build(Object.assign({}, g.value, { stops }));
    };
    const preview = computed(() => buildGradient(Object.assign({}, g.value, { kind: "linear", angle: 90 })));
    return { g, set, setStop, delStop, addAt, drag, bar, current, preview, RADIAL_AT };
  },
  template: `<div class="hb-gradient">
    <div class="hb-gradient__preview" :style="{ background: modelValue ? (modelValue.value || modelValue) : 'none' }"></div>
    <div class="hb-bar" v-seg>
      <button type="button" class="hb-bar__btn" :class="{ 'is-on': g.kind === 'linear' }" @click="set('kind', 'linear')">Linear</button>
      <button type="button" class="hb-bar__btn" :class="{ 'is-on': g.kind === 'radial' }" @click="set('kind', 'radial')">Radial</button>
    </div>
    <label v-if="g.kind === 'linear'" class="hb-slider"><span class="hb-sub">Angle</span>
      <input type="range" min="0" max="360" :value="g.angle" @input="set('angle', Number($event.target.value))">
      <input class="hb-input hb-input--tiny" type="number" :value="g.angle" @input="set('angle', Number($event.target.value) || 0)"><span class="hb-sub">°</span></label>
    <div v-else class="hb-grid2">
      <label class="hb-field"><span class="hb-sub">Shape</span><select class="hb-input" :value="g.shape" @change="set('shape', $event.target.value)">
        <option value="circle">Circle</option><option value="ellipse">Ellipse</option></select></label>
      <label class="hb-field"><span class="hb-sub">Position</span><select class="hb-input" :value="g.at" @change="set('at', $event.target.value)">
        <option v-for="a in RADIAL_AT" :key="a[0]" :value="a[0]">{{ a[1] }}</option><option v-if="!RADIAL_AT.some((a) => a[0] === g.at)" :value="g.at">{{ g.at }}</option></select></label>
    </div>
    <div class="hb-gradient__bar" ref="bar" :style="{ background: preview }" @pointerdown="addAt" title="Press to add a color stop">
      <button v-for="(s, i) in g.stops" :key="i" type="button" class="hb-gradient__stop" :class="{ 'is-on': current === i }"
        :style="{ left: s.p + '%', '--sw': s.c }" :aria-label="'Color stop at ' + s.p + '%'" @pointerdown.stop="drag(i, $event)"></button>
    </div>
    <div v-if="g.stops[current]" class="hb-row">
      <ColorInput :modelValue="g.stops[current].c" @update:modelValue="setStop(current, 'c', $event || 'transparent')"/>
      <input class="hb-input hb-input--tiny" type="number" min="0" max="100" :value="g.stops[current].p" @input="setStop(current, 'p', Number($event.target.value) || 0)"><span class="hb-sub">%</span>
      <button type="button" class="hb-mini" title="Remove this stop" :disabled="g.stops.length < 3" @click="delStop(current)">✕</button>
    </div>
  </div>`,
});
const GradientEditor = GradientInput;

ColorInput.components = { GradientEditor };
GradientInput.components = { ColorInput };
