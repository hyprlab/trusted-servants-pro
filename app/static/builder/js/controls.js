/* The builder's controls: one Vue component per control type, and the row
   around each (its label, the breakpoint it edits, its hover state, dynamic
   data, reset). Controls edit through a "binding", so the same components
   edit an element's props and the global styles. The inputs live in
   controls-<kind>.js by what they edit; this module maps each control type
   to its input, holds the row, and is what the rest of the builder imports. */
import { BREAKPOINTS, isEmpty, isPlainObject } from "./compiler.js";
import { find as findNode, getPath, state } from "./store.js";
import { ConditionsInput, InteractionsInput } from "./conditions.js";
import { QueryInput } from "./query-input.js";
import { DynValue, DynamicModal, newDyn } from "./dynui.js";
import { HbCollapse, HbIcon, emit, pickDynamic } from "./controls-base.js";
import { RichInput } from "./controls-rich.js";
import { ButtonbarInput, ChecklistInput, CodeInput, DateInput, MultiselectInput, NumberInput, SecretInput,
  SelectInput, SliderInput, TextInput, TextareaInput, TimeInput, ToggleInput, UnitInput, UrlInput } from "./controls-basic.js";
import { ColorInput, GradientInput } from "./controls-color.js";
import { FontInput, TypographyInput } from "./controls-typography.js";
import { BackgroundInput, BorderInput, FilterInput, RadiusInput, ShadowInput, SpacingInput, TransformInput } from "./controls-box.js";
import { FocusPointInput, GalleryInput, IconInput, ImageInput, MediaInput, MediaSizeInput, VideoInput } from "./controls-media.js";
import { BlockInput, DocumentInput, LinkInput, PostInput } from "./controls-link.js";
import { AttributesInput, BreakpointInput, BreakpointsInput, ClassesInput, RepeaterInput } from "./controls-lists.js";
import { TS_INPUTS } from "./controls-tspro.js";

export { HbCollapse, HbIcon, icons, loadIcons, pickDynamic, pickIcon, pickMedia, segDirective, unitParts } from "./controls-base.js";
export { UnitInput, optionsFrom } from "./controls-basic.js";
export { ColorInput, buildGradient, parseGradient } from "./controls-color.js";
export { FontInput, loadFonts } from "./controls-typography.js";
export { cleanSvg, parseVideo } from "./controls-media.js";
export { RepeaterInput, repeaterTitle } from "./controls-lists.js";

const { defineComponent, computed, ref } = window.Vue;

/* ———— Inputs that work on the selected element ———— */

/* Adds the children an element is made of (a slider's slides, a menu's
   links): the element's own action, through the canvas. */
const AddChildrenInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  setup(props) {
    const add = (type) => window.dispatchEvent(new CustomEvent("hb:add-child", { detail: { type } }));
    const types = computed(() => (props.ctl.children_types && props.ctl.children_types.length ? props.ctl.children_types : []));
    return { add, types };
  },
  template: `<div class="hb-row"><button v-for="t in types" :key="t" type="button" class="btn btn--xs" @click="add(t)">Add {{ t.replace(/_/g, ' ') }}</button>
    <span v-if="!types.length" class="hb-help">Add items from the Add panel, inside this element.</span></div>`,
});

const ActionButtonInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  template: `<button type="button" class="btn btn--xs" @click="$emit('update:modelValue', Date.now())">{{ ctl.button_text || ctl.label }}</button>`,
});

/* A form field's condition (Form Builder > field > Advanced > Conditional):
   {field: another field's id, operand, value}. The fields come from the
   selected element (ctl.populate, "content.form.fields"). */
const FORM_OPERANDS = [["equals", "Equals"], ["not equals", "Not Equals"], ["is set", "Is Set"], ["is not set", "Is Not Set"],
  ["is one of", "Is One Of"], ["is none of", "Is None Of"], ["contains", "Contains"], ["does not contain", "Does Not Contain"],
  ["is greater than", "Is Greater Than"], ["is less than", "Is Less Than"], ["is before date", "Is Before Date"],
  ["is after date", "Is After Date"], ["is before time", "Is Before Time"], ["is after time", "Is After Time"]];
const FormConditionsInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const v = computed(() => (isPlainObject(props.modelValue) ? props.modelValue : {}));
    const fields = computed(() => {
      void state.version;
      const node = state.selectedId ? findNode(state.selectedId) : null;
      const list = node ? getPath(node.props, props.ctl.populate || "content.form.fields") : null;
      return (Array.isArray(list) ? list : []).map((f, i) => {
        const id = getPath(f || {}, "advanced.id") || "";
        return { id: String(id), label: (f && f.label) || id || `Field ${i + 1}` };
      }).filter((f) => f.id);
    });
    const set = (k, x) => {
      const next = Object.assign({}, v.value, { [k]: x });
      if (isEmpty(x)) delete next[k];
      emit(ctx, Object.keys(next).length ? next : "");
    };
    const needsValue = computed(() => !["is set", "is not set"].includes(v.value.operand || "equals"));
    return { v, fields, set, needsValue, FORM_OPERANDS };
  },
  template: `<div class="hb-formcond">
    <select class="hb-input hb-select" :value="v.field || ''" @change="set('field', $event.target.value)">
      <option value="">Choose a field…</option><option v-for="f in fields" :key="f.id" :value="f.id">{{ f.label }} ({{ f.id }})</option></select>
    <select class="hb-input hb-select" :value="v.operand || 'equals'" @change="set('operand', $event.target.value)">
      <option v-for="o in FORM_OPERANDS" :key="o[0]" :value="o[0]">{{ o[1] }}</option></select>
    <input v-if="needsValue" class="hb-input" :value="v.value ?? ''" :placeholder="(v.operand || '').includes('one of') || (v.operand || '').includes('none of') ? 'a, b, c' : 'Value'"
      @change="set('value', $event.target.value)">
    <p v-if="!fields.length" class="hb-help">Give the other fields an ID (Advanced) to choose them here.</p>
  </div>`,
});

/* ———— The row around every control ———— */

export const INPUTS = {
  text: TextInput, textarea: TextareaInput, code: CodeInput, number: NumberInput, unit: UnitInput,
  select: SelectInput, buttonbar: ButtonbarInput, toggle: ToggleInput, color: ColorInput, date: DateInput,
  typography: TypographyInput, spacing: SpacingInput, border: BorderInput, radius: RadiusInput, shadow: ShadowInput,
  filter: FilterInput, transform: TransformInput, background: BackgroundInput, image: ImageInput, icon: IconInput,
  link: LinkInput, document: DocumentInput, richtext: RichInput, attributes: AttributesInput, classes: ClassesInput,
  breakpoints: BreakpointsInput, conditions: ConditionsInput, interactions: InteractionsInput, repeater: RepeaterInput,
  font: FontInput, gradient: GradientInput, checklist: ChecklistInput,
  breakpoint: BreakpointInput, media: MediaInput, media_size: MediaSizeInput, focus_point: FocusPointInput, slider: SliderInput,
  url: UrlInput, secret: SecretInput, time: TimeInput, multiselect: MultiselectInput, block: BlockInput, post: PostInput,
  add_children: AddChildrenInput, action_button: ActionButtonInput, query: QueryInput, video: VideoInput, gallery: GalleryInput,
  custom_typography: TypographyInput, form_conditions: FormConditionsInput,
  ...TS_INPUTS,
};

const WIDE = new Set(["ts_color", "ts_media", "ts_lines", "ts_colors", "ts_library_items", "ts_icon", "checklist", "typography", "spacing", "border", "radius", "shadow", "filter", "transform", "background", "image",
  "link", "richtext", "repeater", "code", "textarea", "attributes", "classes", "conditions", "interactions", "breakpoints", "gradient",
  "media", "focus_point", "multiselect", "add_children", "video", "query", "form_conditions", "custom_typography", "gallery"]);

/* Stacked (label above) unless a control says "inline" or is of a type
   Breakdance sets beside its label. */
const INLINE_TYPES = new Set(["unit", "number", "color", "select", "toggle", "breakpoint", "buttonbar", "media_size",
  "font", "date", "time", "secret", "block", "post"]);
export function layoutOf(ctl) {
  if (ctl.layout === "inline" || ctl.layout === "vertical") return ctl.layout;
  if (ctl.layout === "vertical50") return "vertical";
  return INLINE_TYPES.has(ctl.type) && !WIDE.has(ctl.type) ? "inline" : "vertical";
}

export const ControlRow = defineComponent({
  name: "ControlRow",
  props: ["ctl", "binding", "bare"],
  components: { HbIcon },
  setup(props) {
    const hover = ref(false);
    const path = computed(() => props.ctl.path || props.ctl.key);
    const canHover = computed(() => !!props.ctl.hover || !!(props.ctl.states && props.ctl.states.includes("hover")));
    const opts = computed(() => ({ responsive: !!props.ctl.responsive, hover: hover.value, hoverPath: props.ctl.hover_path }));
    const value = computed(() => { void state.version; return props.binding.get(path.value, opts.value); });
    const placeholder = computed(() => { void state.version; return props.binding.inherited(path.value, opts.value); });
    const isDyn = computed(() => isPlainObject(value.value) && "$dyn" in value.value);
    const set = (v) => props.binding.set(path.value, v, opts.value);
    const bpLabel = computed(() => (BREAKPOINTS.find((b) => b.id === state.breakpoint) || {}).label);
    const hasOwn = computed(() => !isEmpty(value.value));
    const hoverSet = computed(() => { void state.version; return canHover.value && !isEmpty(props.binding.get(path.value, Object.assign({}, opts.value, { hover: true }))); });
    const chooseDyn = async () => {
      const kind = props.ctl.dynamic;
      const f = await pickDynamic(kind);
      if (f) set(newDyn(f));
    };
    const input = computed(() => INPUTS[props.ctl.type] || TextInput);
    const layout = computed(() => layoutOf(props.ctl));
    const wide = computed(() => layout.value === "vertical");
    return { hover, value, placeholder, set, bpLabel, hasOwn, hoverSet, isDyn, chooseDyn, input, wide,
      layout, canHover, state, opts };
  },
  template: `<template v-if="ctl.type === 'ts_hidden'"></template>
  <div v-else-if="ctl.type === 'alert'" class="hb-alert" :class="'hb-alert--' + (ctl.style || 'info')" v-html="ctl.text || ctl.label"></div>
  <div v-else class="hb-ctl" :class="['hb-ctl--' + ctl.type, 'hb-ctl--' + layout, { 'is-wide': wide, 'is-set': hasOwn || hoverSet, 'is-bare': bare }]">
    <div class="hb-ctl__head">
      <span class="hb-ctl__label" :title="ctl.help || ''">{{ bare ? '' : ctl.label }}</span>
      <span v-if="ctl.responsive && state.breakpoint !== 'base'" class="hb-ctl__bp" :title="'Set for ' + bpLabel + ' and smaller'"><HbIcon name="monitor-smartphone" :size="13"/></span>
      <button v-if="canHover" type="button" class="hb-ctl__state" :class="{ 'is-on': hover }" @click="hover = !hover" :title="hover ? 'Editing the hover state' : 'Edit the hover state'"><HbIcon name="mouse-pointer-2" :size="12"/></button>
      <button v-if="ctl.dynamic && !isDyn" type="button" class="hb-ctl__dyn" title="Dynamic data" @click="chooseDyn"><HbIcon name="database" :size="14"/></button>
      <button v-if="hasOwn" type="button" class="hb-ctl__reset" title="Reset" @click="set('')">↺</button>
    </div>
    <DynValue v-if="isDyn" :ctl="ctl" :value="value" @set="set"/>
    <component v-else :is="input" :ctl="ctl" :modelValue="value" :placeholder="placeholder" @update:modelValue="set"
      v-bind="String(ctl.type).startsWith('ts_') ? { binding, opts } : {}"/>
    <p v-if="ctl.help && wide" class="hb-help">{{ ctl.help }}</p>
  </div>`,
});

RepeaterInput.components = { ControlRow, HbCollapse, HbIcon };
ControlRow.components = Object.assign({}, ControlRow.components, { DynValue });
DynValue.components = { HbIcon, HbCollapse };
DynamicModal.components = { HbIcon };
