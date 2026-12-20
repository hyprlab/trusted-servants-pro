/* The box's looks: spacing, border, radius, shadow, filter, transform
   and background. */
import { isEmpty, isPlainObject } from "./compiler.js";
import { HbIcon, emit, objOf, ph, subUpdate } from "./controls-base.js";
import { ButtonbarInput, UnitInput } from "./controls-basic.js";
import { ColorInput, GradientInput } from "./controls-color.js";
import { ImageInput } from "./controls-media.js";

const { defineComponent, computed, ref, watch } = window.Vue;

const SIDES = [["top", "Top"], ["right", "Right"], ["bottom", "Bottom"], ["left", "Left"]];

/* Breakdance's spacing control (spacing_complex): top, right, bottom and
   left, each a unit value; linked, a change sets every side. Value:
   {top, right, bottom, left}. */
export const SpacingInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder"], emits: ["update:modelValue"],
  components: { UnitInput, HbIcon },
  setup(props, ctx) {
    const val = computed(() => objOf(props.modelValue));
    const sameAll = () => { const xs = SIDES.map(([s]) => val.value[s]); return !isEmpty(xs[0]) && xs.every((x) => x === xs[0]); };
    const linked = ref(sameAll());
    const v = (k) => val.value[k];
    const set = (k, x) => {
      if (linked.value) {
        const next = {};
        for (const [s] of SIDES) if (!isEmpty(x)) next[s] = x;
        return emit(ctx, Object.keys(next).length ? next : "");
      }
      subUpdate(props, ctx, k, x);
    };
    const units = (props.ctl && props.ctl.units) || ["px", "%", "em", "rem", "vw", "vh", "auto", "custom"];
    const u = computed(() => ({ units: props.ctl && props.ctl.units ? props.ctl.units : units }));
    // Each side's own unit list: the unit picker sits under the number.
    return { linked, v, set, SIDES, ph: (k) => ph(props, k), u };
  },
  template: `<div class="hb-box4">
    <div class="hb-box4__grid">
      <div v-for="s in SIDES" :key="s[0]" class="hb-box4__cell" :class="'is-' + s[0]">
        <UnitInput :ctl="u" compact :modelValue="v(s[0])" :placeholder="ph(s[0])" @update:modelValue="set(s[0], $event)"/>
        <span class="hb-sub">{{ s[1] }}</span>
      </div>
      <button type="button" class="hb-link-btn" :class="{ 'is-on': linked }" :aria-pressed="linked" @click="linked = !linked" :title="linked ? 'Sides change together' : 'Change all sides together'"><HbIcon :name="linked ? 'link' : 'unlink'" :size="14"/></button>
    </div>
  </div>`,
});

/* Breakdance's border control (border_complex): All Borders or one side
   (top, right, bottom, left), each with its width, color and style; clear
   empties every side. Value: {all: {width, style, color}, top: {...},
   right: {...}, bottom: {...}, left: {...}}, a side's own setting over
   all's. A version 1 element's border (one with css mappings) keeps its
   older {top, right, bottom, left (widths), style, color}. */
const BORDER_STYLES = ["solid", "dashed", "dotted", "double", "none"];
const BORDER_SIDES = ["all", "top", "right", "bottom", "left"];

function borderNew(v) {
  // Either shape to the new one, for showing.
  const o = objOf(v);
  if (BORDER_SIDES.some((s) => isPlainObject(o[s]))) return o;
  const out = {};
  const sides = SIDES.map(([s]) => s).filter((s) => !isEmpty(o[s]));
  for (const s of sides) out[s] = Object.assign({ width: o[s] }, isEmpty(o.style) ? {} : { style: o.style }, isEmpty(o.color) ? {} : { color: o.color });
  if (!sides.length && (!isEmpty(o.style) || !isEmpty(o.color))) out.all = Object.assign({}, isEmpty(o.style) ? {} : { style: o.style }, isEmpty(o.color) ? {} : { color: o.color });
  return out;
}

function borderOld(n) {
  // The new shape back to version 1's, for elements whose css.py reads it.
  const all = objOf(n.all);
  const out = {};
  let style = all.style, color = all.color;
  for (const [s] of SIDES) {
    const side = objOf(n[s]);
    const w = !isEmpty(side.width) ? side.width : all.width;
    if (!isEmpty(w)) out[s] = w;
    if (isEmpty(style) && !isEmpty(side.style)) style = side.style;
    if (isEmpty(color) && !isEmpty(side.color)) color = side.color;
  }
  if (!isEmpty(style)) out.style = style;
  if (!isEmpty(color)) out.color = color;
  return out;
}

export const BorderInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder"], emits: ["update:modelValue"],
  components: { UnitInput, ColorInput, HbIcon },
  setup(props, ctx) {
    const side = ref("all");
    const legacy = computed(() => !!(props.ctl && Array.isArray(props.ctl.css) && props.ctl.css.length));
    const val = computed(() => borderNew(props.modelValue));
    const phVal = computed(() => borderNew(props.placeholder));
    const get = (k) => objOf(val.value[side.value])[k];
    const phOf = (k) => {
      const own = objOf(phVal.value[side.value])[k];
      if (!isEmpty(own)) return own;
      return side.value === "all" ? undefined : (objOf(val.value.all)[k] ?? objOf(phVal.value.all)[k]);
    };
    const put = (next) => {
      for (const s of BORDER_SIDES) if (isPlainObject(next[s]) && !Object.keys(next[s]).length) delete next[s];
      const out = legacy.value ? borderOld(next) : next;
      emit(ctx, Object.keys(out).length ? out : "");
    };
    const set = (k, x) => {
      const next = {};
      for (const s of BORDER_SIDES) if (isPlainObject(val.value[s])) next[s] = Object.assign({}, val.value[s]);
      const target = next[side.value] || (next[side.value] = {});
      if (isEmpty(x)) delete target[k];
      else target[k] = x;
      // All Borders sets every side, as Breakdance does.
      if (side.value === "all") for (const [s] of SIDES) if (next[s]) delete next[s][k];
      put(next);
    };
    const sideSet = (s) => Object.keys(objOf(val.value[s])).some((k) => !isEmpty(val.value[s][k]));
    const clear = () => emit(ctx, "");
    const wctl = { units: ["px", "em", "rem"] };
    return { side, get, set, phOf, sideSet, clear, wctl, BORDER_STYLES };
  },
  template: `<div class="hb-border">
    <div class="hb-border__pick" role="radiogroup" aria-label="Side">
      <button v-for="s in ['top', 'left', 'all', 'right', 'bottom']" :key="s" type="button" class="hb-border__side" :class="['is-' + s, { 'is-on': side === s, 'is-set': sideSet(s) }]"
        :title="s === 'all' ? 'All Borders' : 'Border ' + s[0].toUpperCase() + s.slice(1)" :aria-pressed="side === s" @click="side = s"><span></span></button>
      <button type="button" class="hb-border__clear" @click="clear">clear</button>
    </div>
    <div class="hb-border__fields">
      <div class="hb-typo__row"><span class="hb-sub">Width</span><UnitInput :ctl="wctl" :modelValue="get('width')" :placeholder="phOf('width')" @update:modelValue="set('width', $event)"/></div>
      <div class="hb-typo__row"><span class="hb-sub">Color</span><ColorInput :ctl="{}" :modelValue="get('color')" :placeholder="phOf('color')" @update:modelValue="set('color', $event)"/></div>
      <div class="hb-typo__row"><span class="hb-sub">Style</span><select class="hb-input" :value="get('style') ?? ''" @change="set('style', $event.target.value)">
        <option value="">{{ phOf('style') ? 'Default (' + phOf('style') + ')' : 'Default' }}</option><option v-for="s in BORDER_STYLES" :key="s" :value="s">{{ s }}</option></select></div>
    </div>
  </div>`,
});

/* Breakdance's border radius control: one radius for every corner, or
   each corner its own. Value: "8px" for all, {tl, tr, br, bl} for each
   ({all} is read too). */
const CORNERS = [["tl", "Top left"], ["tr", "Top right"], ["bl", "Bottom left"], ["br", "Bottom right"]];

export const RadiusInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder"], emits: ["update:modelValue"],
  components: { UnitInput, HbIcon },
  setup(props, ctx) {
    const isCorners = (x) => isPlainObject(x) && CORNERS.some(([c]) => !isEmpty(x[c]));
    const mode = ref(isCorners(props.modelValue) ? "custom" : "all");
    watch(() => props.modelValue, (x) => { if (isCorners(x)) mode.value = "custom"; });
    const allOf = (x) => (isPlainObject(x) ? (isEmpty(x.all) ? (CORNERS.every(([c]) => x[c] === x.tl) ? x.tl : undefined) : x.all) : x);
    const all = computed(() => allOf(props.modelValue));
    const corner = (c) => (isPlainObject(props.modelValue) ? props.modelValue[c] : (isEmpty(props.modelValue) ? undefined : props.modelValue));
    const phCorner = (c) => (isPlainObject(props.placeholder) ? (props.placeholder[c] ?? props.placeholder.all) : props.placeholder);
    const setAll = (x) => emit(ctx, isEmpty(x) ? "" : x);
    const setCorner = (c, x) => {
      const base = isPlainObject(props.modelValue) ? Object.assign({}, props.modelValue) : {};
      if (!isPlainObject(props.modelValue) && !isEmpty(props.modelValue)) for (const [k] of CORNERS) base[k] = props.modelValue;
      delete base.all;
      if (isEmpty(x)) delete base[c];
      else base[c] = x;
      emit(ctx, Object.keys(base).length ? base : "");
    };
    const setMode = (m) => {
      mode.value = m;
      if (m === "all" && isPlainObject(props.modelValue)) setAll(props.modelValue.tl ?? props.modelValue.all ?? "");
      if (m === "custom" && !isEmpty(props.modelValue) && !isPlainObject(props.modelValue)) {
        const v = props.modelValue;
        emit(ctx, { tl: v, tr: v, br: v, bl: v });
      }
    };
    return { mode, all, corner, phCorner, setAll, setCorner, setMode, CORNERS, u: { units: ["px", "%", "em", "rem", "custom"] },
      phAll: computed(() => allOf(props.placeholder)) };
  },
  template: `<div class="hb-radius">
    <div class="hb-row">
      <div class="hb-bar hb-radius__mode" v-seg role="radiogroup">
        <button type="button" class="hb-bar__btn" :class="{ 'is-on': mode === 'all' }" title="All corners" @click="setMode('all')"><HbIcon name="square" :size="14"/></button>
        <button type="button" class="hb-bar__btn" :class="{ 'is-on': mode === 'custom' }" title="Each corner" @click="setMode('custom')"><HbIcon name="scan" :size="14"/></button>
      </div>
      <UnitInput :ctl="u" :modelValue="mode === 'all' ? all : ''" :placeholder="phAll" @update:modelValue="setAll"
        :class="{ 'is-off': mode === 'custom' }"/>
    </div>
    <div v-if="mode === 'custom'" class="hb-grid2 hb-radius__corners">
      <label v-for="c in CORNERS" :key="c[0]" class="hb-radius__corner" :class="'is-' + c[0]" :title="c[1]"><span class="hb-radius__ico"></span>
        <UnitInput :ctl="u" compact :modelValue="corner(c[0])" :placeholder="phCorner(c[0])" @update:modelValue="setCorner(c[0], $event)"/></label>
    </div>
  </div>`,
});

/* Breakdance's shadow control: any number of shadows, each with its color,
   X, Y, blur and spread and inset or outset; text shadows (ctl.text_shadow,
   or a version 1 text-shadow) have no spread or inset. Value: [{x, y,
   blur, spread, color, inset}]. */
const SHADOW_PRESETS = {
  soft: [{ x: 0, y: 2, blur: 8, spread: 0, color: "rgba(16, 24, 40, 0.08)" }],
  medium: [{ x: 0, y: 8, blur: 24, spread: -4, color: "rgba(16, 24, 40, 0.14)" }],
  large: [{ x: 0, y: 24, blur: 48, spread: -12, color: "rgba(16, 24, 40, 0.22)" }],
};

export const ShadowInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  components: { ColorInput, HbIcon },
  setup(props, ctx) {
    const list = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []));
    const text = computed(() => !!(props.ctl && (props.ctl.text_shadow ||
      (Array.isArray(props.ctl.css) && props.ctl.css[0] && props.ctl.css[0].property === "text-shadow"))));
    const open = ref(list.value.length === 1 ? 0 : -1);
    const update = (i, k, x) => {
      const next = list.value.map((s) => Object.assign({}, s));
      if (k === "inset") next[i].inset = !!x;
      else if (k === "color") next[i].color = x;
      else next[i][k] = x === "" ? 0 : Number(x);
      emit(ctx, next);
    };
    const add = () => {
      emit(ctx, [...list.value, text.value ? { x: 0, y: 2, blur: 4, color: "rgba(0, 0, 0, 0.25)" } : { x: 0, y: 4, blur: 12, spread: 0, color: "rgba(0, 0, 0, 0.15)" }]);
      open.value = list.value.length;
    };
    const del = (i) => { const n = list.value.slice(); n.splice(i, 1); emit(ctx, n.length ? n : ""); open.value = -1; };
    const preset = (name) => emit(ctx, name ? JSON.parse(JSON.stringify(SHADOW_PRESETS[name])) : "");
    const css = (s) => `${s.inset && !text.value ? "inset " : ""}${s.x || 0}px ${s.y || 0}px ${s.blur || 0}px${text.value ? "" : " " + (s.spread || 0) + "px"} ${s.color || "transparent"}`;
    return { list, text, open, update, add, del, preset, css };
  },
  template: `<div class="hb-shadow">
    <div v-for="(s, i) in list" :key="i" class="hb-shadow__row" :class="{ 'is-open': open === i }">
      <div class="hb-shadow__head" @click="open = open === i ? -1 : i">
        <span class="hb-shadow__preview" :style="text ? { textShadow: css(s) } : { boxShadow: css(s) }">{{ text ? 'Aa' : '' }}</span>
        <span class="hb-rep__title">{{ text ? 'Text shadow' : (s.inset ? 'Inset' : 'Outset') }} {{ list.length > 1 ? i + 1 : '' }}</span>
        <button type="button" class="hb-mini" @click.stop="del(i)" title="Delete"><HbIcon name="trash-2" :size="13"/></button>
      </div>
      <div v-if="open === i" class="hb-shadow__body">
        <div class="hb-typo__row"><span class="hb-sub">Color</span><ColorInput :ctl="{}" :modelValue="s.color" @update:modelValue="update(i, 'color', $event)"/></div>
        <label class="hb-slider"><span class="hb-sub">X</span><input type="range" min="-50" max="50" :value="s.x || 0" @input="update(i, 'x', $event.target.value)"><input class="hb-input hb-input--tiny" type="number" :value="s.x" @input="update(i, 'x', $event.target.value)"></label>
        <label class="hb-slider"><span class="hb-sub">Y</span><input type="range" min="-50" max="50" :value="s.y || 0" @input="update(i, 'y', $event.target.value)"><input class="hb-input hb-input--tiny" type="number" :value="s.y" @input="update(i, 'y', $event.target.value)"></label>
        <label class="hb-slider"><span class="hb-sub">Blur</span><input type="range" min="0" max="100" :value="s.blur || 0" @input="update(i, 'blur', $event.target.value)"><input class="hb-input hb-input--tiny" type="number" min="0" :value="s.blur" @input="update(i, 'blur', $event.target.value)"></label>
        <label v-if="!text" class="hb-slider"><span class="hb-sub">Spread</span><input type="range" min="-50" max="50" :value="s.spread || 0" @input="update(i, 'spread', $event.target.value)"><input class="hb-input hb-input--tiny" type="number" :value="s.spread" @input="update(i, 'spread', $event.target.value)"></label>
        <div v-if="!text" class="hb-typo__row"><span class="hb-sub">Position</span>
          <div class="hb-bar" v-seg><button type="button" class="hb-bar__btn" :class="{ 'is-on': !s.inset }" @click="update(i, 'inset', false)">Outset</button>
            <button type="button" class="hb-bar__btn" :class="{ 'is-on': !!s.inset }" @click="update(i, 'inset', true)">Inset</button></div></div>
      </div>
    </div>
    <div class="hb-row">
      <button type="button" class="btn btn--xs" @click="add">{{ text ? 'Add text shadow' : 'Add shadow' }}</button>
      <select v-if="!text" class="hb-input" value="" aria-label="Presets" @change="preset($event.target.value); $event.target.value = ''">
        <option value="">Presets…</option><option value="soft">Soft</option><option value="medium">Medium</option><option value="large">Large</option></select>
    </div>
  </div>`,
});

const FILTER_FIELDS = [["blur", "Blur", 0, 20, "px"], ["brightness", "Brightness", 0, 200, "%"], ["contrast", "Contrast", 0, 200, "%"],
  ["grayscale", "Grayscale", 0, 100, "%"], ["hue", "Hue", 0, 360, "°"], ["invert", "Invert", 0, 100, "%"],
  ["saturate", "Saturation", 0, 200, "%"], ["sepia", "Sepia", 0, 100, "%"]];

export const FilterInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  setup(props, ctx) {
    return { F: FILTER_FIELDS, v: (k) => (isPlainObject(props.modelValue) ? props.modelValue[k] : undefined),
      set: (k, x) => subUpdate(props, ctx, k, x === "" ? "" : Number(x)) };
  },
  template: `<div class="hb-filters">
    <label v-for="f in F" :key="f[0]" class="hb-slider"><span class="hb-sub">{{ f[1] }}</span>
      <input type="range" :min="f[2]" :max="f[3]" :value="v(f[0]) ?? (f[0] === 'brightness' || f[0] === 'contrast' || f[0] === 'saturate' ? 100 : 0)" @input="set(f[0], $event.target.value)">
      <input class="hb-input hb-input--tiny" type="number" :value="v(f[0]) ?? ''" @input="set(f[0], $event.target.value)"><span class="hb-sub">{{ f[4] }}</span>
    </label>
  </div>`,
});

export const TransformInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  setup(props, ctx) {
    return { v: (k) => (isPlainObject(props.modelValue) ? props.modelValue[k] : undefined),
      set: (k, x) => subUpdate(props, ctx, k, x) };
  },
  template: `<div class="hb-grid3">
    <label class="hb-field"><span class="hb-sub">Move X</span><input class="hb-input" :value="v('x') ?? ''" placeholder="0px" @change="set('x', $event.target.value)"></label>
    <label class="hb-field"><span class="hb-sub">Move Y</span><input class="hb-input" :value="v('y') ?? ''" placeholder="0px" @change="set('y', $event.target.value)"></label>
    <label class="hb-field"><span class="hb-sub">Rotate °</span><input class="hb-input" type="number" :value="v('rotate') ?? ''" @input="set('rotate', $event.target.value === '' ? '' : Number($event.target.value))"></label>
    <label class="hb-field"><span class="hb-sub">Scale</span><input class="hb-input" type="number" step="0.05" :value="v('scale') ?? ''" placeholder="1" @input="set('scale', $event.target.value === '' ? '' : Number($event.target.value))"></label>
    <label class="hb-field"><span class="hb-sub">Skew X °</span><input class="hb-input" type="number" :value="v('skew_x') ?? ''" @input="set('skew_x', $event.target.value === '' ? '' : Number($event.target.value))"></label>
    <label class="hb-field"><span class="hb-sub">Skew Y °</span><input class="hb-input" type="number" :value="v('skew_y') ?? ''" @input="set('skew_y', $event.target.value === '' ? '' : Number($event.target.value))"></label>
  </div>`,
});

export const BackgroundInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  components: { ColorInput, ImageInput, GradientInput, ButtonbarInput },
  setup(props, ctx) {
    const v = (k) => (isPlainObject(props.modelValue) ? props.modelValue[k] : undefined);
    const set = (k, x) => subUpdate(props, ctx, k, x);
    const types = { options: [{ value: "color", label: "Color" }, { value: "gradient", label: "Gradient" }, { value: "image", label: "Image" }] };
    return { v, set, types };
  },
  template: `<div class="hb-bg">
    <div class="hb-bar hb-bar--wide" v-seg>
      <button v-for="t in types.options" :key="t.value" type="button" class="hb-bar__btn" :class="{ 'is-on': (v('type') || 'color') === t.value }" @click="set('type', t.value)">{{ t.label }}</button>
    </div>
    <div class="hb-field"><span class="hb-sub">Color</span><ColorInput :ctl="{}" :modelValue="v('color')" @update:modelValue="set('color', $event)"/></div>
    <div v-if="v('type') === 'gradient' || v('type') === 'image'" class="hb-field"><span class="hb-sub">{{ v('type') === 'image' ? 'Gradient over the image' : 'Gradient' }}</span>
      <GradientInput v-if="v('type') === 'gradient' || v('gradient')" :modelValue="v('gradient')" @update:modelValue="set('gradient', $event)"/>
      <button v-else type="button" class="btn btn--xs" @click="set('gradient', 'linear-gradient(180deg, rgba(0, 0, 0, 0.5) 0%, rgba(0, 0, 0, 0) 100%)')">Add a gradient</button>
      <button v-if="v('type') === 'image' && v('gradient')" type="button" class="btn btn--xs btn--quiet" @click="set('gradient', '')">Remove the gradient</button>
    </div>
    <template v-if="v('type') === 'image'">
      <div class="hb-field"><span class="hb-sub">Image</span><ImageInput :modelValue="v('image')" @update:modelValue="set('image', $event)"/></div>
      <div class="hb-grid2">
        <label class="hb-field"><span class="hb-sub">Position</span><select class="hb-input" :value="v('position') || ''" @change="set('position', $event.target.value)">
          <option value="">Default</option><option value="center center">Center</option><option value="center top">Top</option><option value="center bottom">Bottom</option><option value="left center">Left</option><option value="right center">Right</option><option value="left top">Top left</option><option value="right top">Top right</option></select></label>
        <label class="hb-field"><span class="hb-sub">Size</span><select class="hb-input" :value="v('size') || ''" @change="set('size', $event.target.value)">
          <option value="">Default</option><option value="cover">Cover</option><option value="contain">Contain</option><option value="auto">Original</option><option value="100% auto">Full width</option></select></label>
        <label class="hb-field"><span class="hb-sub">Repeat</span><select class="hb-input" :value="v('repeat') || ''" @change="set('repeat', $event.target.value)">
          <option value="">Default</option><option value="no-repeat">Don't repeat</option><option value="repeat">Repeat</option><option value="repeat-x">Across</option><option value="repeat-y">Down</option></select></label>
        <label class="hb-field"><span class="hb-sub">Scrolling</span><select class="hb-input" :value="v('attachment') || ''" @change="set('attachment', $event.target.value)">
          <option value="">With the page</option><option value="fixed">Fixed (parallax)</option></select></label>
      </div>
    </template>
    <div class="hb-field"><span class="hb-sub">Overlay</span><ColorInput :modelValue="v('overlay')" @update:modelValue="set('overlay', $event)"/></div>
    <label v-if="v('overlay')" class="hb-slider"><span class="hb-sub">Overlay opacity</span><input type="range" min="0" max="1" step="0.05" :value="v('overlay_opacity') ?? 1" @input="set('overlay_opacity', Number($event.target.value))"></label>
  </div>`,
});
