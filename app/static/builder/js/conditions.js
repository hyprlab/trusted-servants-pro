/* Breakdance's conditions and interactions in the builder.

   ConditionsInput: Settings > Conditions > Only Show Element If, a list of
   rule groups (any group whose rules all hold), each rule a condition, an
   operand and a value (builder/element_conditions.py checks them).
   LocationInput: where a header, footer, template or popup applies (its
   template type, rule groups and priority). PopupTriggersInput: when a popup
   opens and how often. InteractionsInput: Settings > Interactions, a
   trigger and the actions it runs (static/site/hw.js runs them). */
import { BREAKPOINTS, isPlainObject } from "./compiler.js";
import { boot } from "./store.js";
import { pickDynamic } from "./controls.js";

const { defineComponent, computed, ref } = window.Vue;

const emit = (ctx, v) => ctx.emit("update:modelValue", v);
const clone = (v) => JSON.parse(JSON.stringify(v === undefined ? null : v));
const EMPTY_OPS = ["is empty", "is not empty"];
const MULTI_OPS = ["is one of", "is none of", "is all of"];

function catalog() { return boot.conditionTypes || []; }
function conditionOf(slug) { return catalog().find((c) => c.slug === slug) || null; }
function itemsOf(c) { return c && Array.isArray(c.values) ? c.values.flatMap((g) => g.items || []) : []; }

/* How a rule's value is chosen: "select" (one of the values), "multi"
   (several), "dates", "daterange", "date", "time", "number" or "text". */
function inputKind(c, operand) {
  if (!c) return "text";
  if (EMPTY_OPS.includes(operand)) return "none";
  if (itemsOf(c).length || (c.values && c.values.length)) return c.valueInputType === "dropdown" ? "select" : "multi";
  if (c.valueInputType === "datepicker") {
    if (c.slug === "current-date" && ["is", "is not"].includes(operand)) return "daterange";
    if (c.slug === "current-date" && MULTI_OPS.includes(operand)) return "dates";
    return c.slug === "current-date" ? "datetime" : "date";
  }
  if (c.valueInputType === "timepicker") return "time";
  if (c.valueInputType === "number") return "number";
  return "text";
}

/* Element conditions saved before Hyprweb took Breakdance's, as rules. */
const DAYS = { mon: "Monday", tue: "Tuesday", wed: "Wednesday", thu: "Thursday", fri: "Friday", sat: "Saturday", sun: "Sunday" };
function legacyRule(r) {
  const v = r.value;
  switch (r.type) {
    case "logged_in": return [{ ruleSlug: "user-logged-in-status", operand: "is", value: r.op === "is_not" ? "logged out" : "logged in" }];
    case "date": return [{ ruleSlug: "current-date", operand: r.op === "before" ? "is before" : "is after", value: String(v || "") }];
    case "weekday": return [{ ruleSlug: "day-of-week", operand: r.op === "not_in" ? "is none of" : "is one of",
      value: (Array.isArray(v) ? v : []).map((d) => DAYS[d]).filter(Boolean) }];
    case "time": {
      const [a, b] = String(v || "").split("-").map((x) => x.trim());
      if (!a || !b || a > b) return null;
      return [{ ruleSlug: "current-time", operand: "is after", value: a }, { ruleSlug: "current-time", operand: "is before", value: b }];
    }
    case "url_param": case "cookie": {
      const slug = r.type === "cookie" ? "cookie" : "url-parameter";
      const op = { exists: "is not empty", not_exists: "is empty", equals: "is", not_equals: "is not" }[r.op];
      return op ? [{ ruleSlug: slug, operand: op, name: r.name || "", value: EMPTY_OPS.includes(op) ? "" : String(v || "") }] : null;
    }
    case "referrer": return [{ ruleSlug: "referer_url", operand: r.op === "not_contains" ? "does not contain" : "contains", value: String(v || "") }];
    case "page_kind": {
      const t = { page: "page", post: "post" }[v];
      return t ? [{ ruleSlug: "post-type", operand: r.op === "is_not" ? "is none of" : "is one of", value: [t] }] : null;
    }
    case "dynamic": {
      const op = { empty: "is empty", not_empty: "is not empty", equals: "is", not_equals: "is not", contains: "contains" }[r.op];
      return op && r.field ? [{ ruleSlug: "dynamic-data", operand: op, ruleDynamic: { $dyn: r.field }, value: String(v || "") }] : null;
    }
    default: return null;
  }
}
/* Groups from a stored value: Breakdance's [[rule]], or the old
   {match, rules} (null when that can't be said the new way). */
export function toGroups(v) {
  if (Array.isArray(v)) return v.filter(Array.isArray);
  if (!isPlainObject(v) || !Array.isArray(v.rules)) return [];
  const rules = v.rules.filter((r) => isPlainObject(r) && r.type).map(legacyRule);
  if (rules.some((r) => r === null)) return null;
  if (!rules.length) return [];
  return v.match === "any" ? rules : [rules.flat()];
}

/* One rule: condition, operand, value. */
const RuleRow = defineComponent({
  props: ["rule", "available"], emits: ["change", "remove"],
  setup(props, ctx) {
    const cond = computed(() => conditionOf(props.rule.ruleSlug));
    const categories = computed(() => {
      const out = [];
      for (const c of props.available) {
        let g = out.find((x) => x.label === c.category);
        if (!g) out.push(g = { label: c.category, items: [] });
        g.items.push(c);
      }
      return out;
    });
    const kind = computed(() => inputKind(cond.value, props.rule.operand));
    const items = computed(() => itemsOf(cond.value));
    const list = computed(() => (Array.isArray(props.rule.value) ? props.rule.value.map((x) => (isPlainObject(x) ? String(x.value) : String(x))) : []));
    const filter = ref("");
    const shown = computed(() => {
      const q = filter.value.trim().toLowerCase();
      return q ? items.value.filter((i) => String(i.text).toLowerCase().includes(q)) : items.value;
    });
    const put = (patch) => ctx.emit("change", Object.assign({}, props.rule, patch));
    const setSlug = (slug) => {
      const c = conditionOf(slug);
      ctx.emit("change", { ruleSlug: slug, operand: c ? c.operands[0] : "", value: "" });
    };
    const setOperand = (op) => {
      const before = kind.value;
      const after = inputKind(cond.value, op);
      put(before === after ? { operand: op } : { operand: op, value: "" });
    };
    const toggle = (v, on) => {
      const next = on ? [...list.value.filter((x) => x !== v), v] : list.value.filter((x) => x !== v);
      put({ value: next });
    };
    const textOf = (v) => (items.value.find((i) => String(i.value) === v) || { text: v }).text;
    const range = computed(() => (Array.isArray(props.rule.value) ? props.rule.value : props.rule.value ? [props.rule.value] : []));
    const setRange = (i, v) => { const r = [range.value[0] || "", range.value[1] || ""]; r[i] = v; put({ value: r.filter((x, k) => x || k === 0) }); };
    const newDate = ref("");
    const addDate = () => { if (newDate.value) { put({ value: [...list.value.filter((x) => x !== newDate.value), newDate.value] }); newDate.value = ""; } };
    const chooseDyn = async () => {
      const f = await pickDynamic("text");
      if (!f) return;
      const d = Object.assign({}, f, { $dyn: f.path });
      delete d.path;
      put({ ruleDynamic: d });
    };
    const dynLabel = computed(() => {
      const d = props.rule.ruleDynamic;
      const path = isPlainObject(d) ? d.$dyn : d;
      if (!path) return "";
      for (const g of boot.dynamic || []) {
        const f = (g.fields || []).find((x) => x.path === path || (x.param && path.startsWith(x.path)));
        if (f) return `${g.label}: ${f.label}${f.param ? " " + path.slice(f.path.length) : ""}`;
      }
      return path;
    });
    return { cond, categories, kind, items, list, filter, shown, put, setSlug, setOperand, toggle, textOf, range, setRange,
      newDate, addDate, chooseDyn, dynLabel };
  },
  template: `<div class="hb-cond hb-rule">
    <div class="hb-row">
      <select class="hb-input" :value="rule.ruleSlug || ''" @change="setSlug($event.target.value)" aria-label="Condition">
        <option value="" disabled>Choose a condition…</option>
        <optgroup v-for="g in categories" :key="g.label" :label="g.label">
          <option v-for="c in g.items" :key="c.slug" :value="c.slug">{{ c.label }}</option></optgroup>
      </select>
      <button type="button" class="hb-mini" @click="$emit('remove')" aria-label="Remove the condition">✕</button>
    </div>
    <template v-if="cond">
      <div v-if="cond.dynamic" class="hb-row">
        <button type="button" class="btn btn--xs" @click="chooseDyn">{{ dynLabel || 'Choose dynamic data…' }}</button>
      </div>
      <input v-if="cond.named" class="hb-input" :value="rule.name || ''" :placeholder="cond.named" @change="put({ name: $event.target.value.trim() })">
      <select class="hb-input" :value="rule.operand" @change="setOperand($event.target.value)" aria-label="Operand">
        <option v-for="o in cond.operands" :key="o" :value="o">{{ o }}</option></select>
      <select v-if="kind === 'select'" class="hb-input" :value="rule.value || ''" @change="put({ value: $event.target.value })">
        <option value="" disabled>Choose…</option><option v-for="i in items" :key="i.value" :value="i.value">{{ i.text }}</option></select>
      <div v-else-if="kind === 'multi'" class="hb-multi">
        <div v-if="list.length" class="hb-chips"><span v-for="v in list" :key="v" class="hb-chip">{{ textOf(v) }}<button type="button" @click="toggle(v, false)" aria-label="Remove">×</button></span></div>
        <input v-if="items.length > 8" class="hb-input" v-model="filter" placeholder="Search">
        <div class="hb-picklist">
          <p v-if="!items.length" class="hb-help">Nothing to choose from yet.</p>
          <label v-for="i in shown" :key="i.value" class="hb-check"><input type="checkbox" :checked="list.includes(String(i.value))" @change="toggle(String(i.value), $event.target.checked)"> {{ i.text }}</label>
        </div>
      </div>
      <div v-else-if="kind === 'daterange'" class="hb-row">
        <input class="hb-input" type="date" :value="range[0] || ''" @change="setRange(0, $event.target.value)" aria-label="From">
        <input class="hb-input" type="date" :value="range[1] || ''" @change="setRange(1, $event.target.value)" aria-label="To (optional)">
      </div>
      <div v-else-if="kind === 'dates'">
        <div v-if="list.length" class="hb-chips"><span v-for="v in list" :key="v" class="hb-chip">{{ v }}<button type="button" @click="toggle(v, false)" aria-label="Remove">×</button></span></div>
        <div class="hb-row"><input class="hb-input" type="date" v-model="newDate"><button type="button" class="btn btn--xs" @click="addDate">Add</button></div>
      </div>
      <input v-else-if="kind === 'datetime'" class="hb-input" type="datetime-local" :value="typeof rule.value === 'string' ? rule.value : ''" @change="put({ value: $event.target.value })">
      <input v-else-if="kind === 'date'" class="hb-input" type="date" :value="rule.value || ''" @change="put({ value: $event.target.value })">
      <input v-else-if="kind === 'time'" class="hb-input" type="time" :value="rule.value || ''" @change="put({ value: $event.target.value })">
      <input v-else-if="kind === 'number'" class="hb-input" type="number" :value="rule.value ?? ''" @change="put({ value: $event.target.value })">
      <input v-else-if="kind === 'text'" class="hb-input" :value="isPlainObject(rule.value) ? '' : (rule.value || '')" placeholder="Value" @change="put({ value: $event.target.value })">
    </template>
  </div>`,
  methods: { isPlainObject },
});

/* Rule groups: rules in a group are joined by AND, groups by OR. */
export const RuleGroups = defineComponent({
  props: ["groups", "available"], emits: ["change"],
  components: { RuleRow },
  setup(props, ctx) {
    const change = (g) => ctx.emit("change", g.filter((x) => x.length));
    const blank = () => ({ ruleSlug: "", operand: "", value: "" });
    const setRule = (gi, ri, r) => { const g = clone(props.groups); g[gi][ri] = r; change(g); };
    const removeRule = (gi, ri) => { const g = clone(props.groups); g[gi].splice(ri, 1); change(g); };
    const addAnd = (gi) => { const g = clone(props.groups); g[gi].push(blank()); ctx.emit("change", g); };
    const addOr = () => ctx.emit("change", [...clone(props.groups), [blank()]]);
    return { setRule, removeRule, addAnd, addOr };
  },
  template: `<div class="hb-conds">
    <template v-for="(g, gi) in groups" :key="gi">
      <div v-if="gi" class="hb-conds__or">or</div>
      <div class="hb-conds__group">
        <template v-for="(r, ri) in g" :key="ri">
          <div v-if="ri" class="hb-conds__and">and</div>
          <RuleRow :rule="r" :available="available" @change="setRule(gi, ri, $event)" @remove="removeRule(gi, ri)"/>
        </template>
        <button type="button" class="btn btn--xs" @click="addAnd(gi)">+ And</button>
      </div>
    </template>
    <button type="button" class="btn btn--xs" @click="addOr">{{ groups.length ? '+ Or' : 'Add a condition' }}</button>
  </div>`,
});

export const ConditionsInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  components: { RuleGroups },
  setup(props, ctx) {
    const groups = computed(() => toGroups(props.modelValue));
    const available = computed(() => catalog());
    const set = (g) => emit(ctx, g.length ? g : "");
    const clearOld = () => emit(ctx, "");
    return { groups, available, set, clearOld };
  },
  template: `<div>
    <div v-if="groups === null" class="hb-cond"><p class="hb-help">This element has conditions from an older version of Hyprweb that still apply. Replace them to edit them here.</p>
      <button type="button" class="btn btn--xs" @click="clearOld">Replace them</button></div>
    <RuleGroups v-else :groups="groups" :available="available" @change="set"/>
  </div>`,
});

/* ———— Where a header, footer, template or popup applies ———— */

export function defaultPriority(type) {
  for (const cat of boot.templateTypes || []) {
    const t = cat.types.find((x) => x.slug === type);
    if (t) return t.priority;
  }
  return 1;
}

export const LocationInput = defineComponent({
  props: ["settings", "kind"], emits: ["change"],
  components: { RuleGroups },
  setup(props, ctx) {
    const loc = computed(() => (isPlainObject(props.settings.location) ? props.settings.location : {}));
    const legacy = computed(() => !("type" in loc.value) && (Array.isArray(loc.value.include) || Array.isArray(loc.value.exclude)));
    const type = computed(() => loc.value.type || "");
    const groups = computed(() => (Array.isArray(loc.value.ruleGroups) ? loc.value.ruleGroups : []));
    const available = computed(() => catalog().filter((c) => {
      const f = c.availableForType || ["ALL"];
      return f.includes("ALL") || f.includes(type.value) || type.value === "everywhere";
    }));
    const put = (patch) => ctx.emit("change", patch);
    const setType = (t) => {
      const prio = props.settings.priority;
      const keep = prio !== undefined && prio !== null && prio !== "" && Number(prio) !== defaultPriority(type.value);
      put({ location: { type: t, ruleGroups: groups.value }, priority: keep ? prio : defaultPriority(t) });
    };
    const setGroups = (g) => put({ location: { type: type.value, ruleGroups: g } });
    const setPriority = (v) => put({ priority: v === "" ? null : Number(v) });
    return { types: boot.templateTypes || [], legacy, type, groups, available, setType, setGroups, setPriority, defaultPriority };
  },
  template: `<div class="hb-location">
    <p v-if="legacy" class="hb-help">This uses location rules from an older version of Hyprweb, which still apply. Choosing a location replaces them.</p>
    <label class="hb-ctl is-wide"><span class="hb-ctl__label">Location</span>
      <select class="hb-input" :value="type" @change="setType($event.target.value)">
        <option value="" disabled>Choose where it applies…</option>
        <optgroup v-for="cat in types" :key="cat.label" :label="cat.label">
          <option v-for="t in cat.types" :key="t.slug" :value="t.slug">{{ t.label }}</option></optgroup>
      </select></label>
    <template v-if="type">
      <span class="hb-ctl__label">Conditions</span>
      <RuleGroups :groups="groups" :available="available" @change="setGroups"/>
    </template>
    <label class="hb-ctl"><span class="hb-ctl__label">Priority</span>
      <input class="hb-input hb-input--tiny" type="number" :value="settings.priority ?? ''" :placeholder="type ? defaultPriority(type) : ''" @change="setPriority($event.target.value)"></label>
    <p class="hb-help">Where several apply, the highest priority wins.</p>
  </div>`,
});

/* ———— When a popup opens ———— */

const POPUP_TRIGGERS = [
  { value: "click", text: "Click" }, { value: "load", text: "Page Load" }, { value: "scroll", text: "Page Scroll" },
  { value: "scroll_up", text: "Page Scroll Up" }, { value: "inactivity", text: "User Inactivity" },
  { value: "exit_intent", text: "Mouse Moves to Exit" },
];
const TRIGGER_DEFAULTS = {
  click: { clickType: "selector", selector: "" }, load: { delay: 0 }, scroll: { scrollType: "percent", percent: 50 },
  scroll_up: {}, inactivity: { delay: 30 }, exit_intent: {},
};

export const PopupTriggersInput = defineComponent({
  props: ["settings"], emits: ["change"],
  setup(props, ctx) {
    const list = computed(() => (Array.isArray(props.settings.triggers) ? props.settings.triggers.filter((t) => isPlainObject(t) && t.slug) : []));
    const put = (l) => ctx.emit("change", { triggers: l });
    const add = () => put([...clone(list.value), { slug: "load", options: { delay: 0 } }]);
    const del = (i) => { const l = clone(list.value); l.splice(i, 1); put(l); };
    const setSlug = (i, slug) => { const l = clone(list.value); l[i] = { slug, options: clone(TRIGGER_DEFAULTS[slug] || {}) }; put(l); };
    const setOpt = (i, k, v) => { const l = clone(list.value); l[i].options = Object.assign({}, l[i].options, { [k]: v }); put(l); };
    const limit = (k, v) => ctx.emit("change", { [k]: v === "" || v === null ? null : Number(v) });
    return { list, add, del, setSlug, setOpt, limit, POPUP_TRIGGERS };
  },
  template: `<div class="hb-popup-triggers">
    <span class="hb-ctl__label">Triggers</span>
    <div v-for="(t, i) in list" :key="i" class="hb-cond">
      <div class="hb-row"><select class="hb-input" :value="t.slug" @change="setSlug(i, $event.target.value)">
        <option v-for="o in POPUP_TRIGGERS" :key="o.value" :value="o.value">{{ o.text }}</option></select>
        <button type="button" class="hb-mini" @click="del(i)" aria-label="Remove the trigger">✕</button></div>
      <template v-if="t.slug === 'click'">
        <label class="hb-row"><span class="hb-sub">Click Type</span><select class="hb-input" :value="t.options.clickType || 'selector'" @change="setOpt(i, 'clickType', $event.target.value)">
          <option value="anywhere">Anywhere</option><option value="selector">Selector</option></select></label>
        <input v-if="(t.options.clickType || 'selector') === 'selector'" class="hb-input" :value="t.options.selector || ''" placeholder=".open-popup" @change="setOpt(i, 'selector', $event.target.value)">
      </template>
      <label v-if="t.slug === 'load' || t.slug === 'inactivity'" class="hb-row"><span class="hb-sub">Delay (seconds)</span>
        <input class="hb-input hb-input--tiny" type="number" min="0" :value="t.options.delay ?? 0" @change="setOpt(i, 'delay', Number($event.target.value))"></label>
      <template v-if="t.slug === 'scroll'">
        <label class="hb-row"><span class="hb-sub">Scroll Type</span><select class="hb-input" :value="t.options.scrollType || 'percent'" @change="setOpt(i, 'scrollType', $event.target.value)">
          <option value="percent">Percent</option><option value="selector">Selector</option></select></label>
        <label v-if="(t.options.scrollType || 'percent') === 'percent'" class="hb-row"><span class="hb-sub">Percent</span>
          <input class="hb-input hb-input--tiny" type="number" min="0" max="100" :value="t.options.percent ?? 50" @change="setOpt(i, 'percent', Number($event.target.value))"></label>
        <input v-else class="hb-input" :value="t.options.selector || ''" placeholder="#signup" @change="setOpt(i, 'selector', $event.target.value)">
      </template>
    </div>
    <button type="button" class="btn btn--xs" @click="add">Add a trigger</button>
    <span class="hb-ctl__label">Limits</span>
    <label class="hb-ctl"><span class="hb-ctl__label">Avoid Multiple Popups</span><input class="switch" type="checkbox" :checked="!!settings.avoid_multiple" @change="$emit('change', { avoid_multiple: $event.target.checked || null })"></label>
    <label class="hb-ctl"><span class="hb-ctl__label">Limit Per Page Load</span><input class="hb-input hb-input--tiny" type="number" min="0" :value="settings.limit_page_load ?? ''" @change="limit('limit_page_load', $event.target.value)"></label>
    <label class="hb-ctl"><span class="hb-ctl__label">Limit Per Session</span><input class="hb-input hb-input--tiny" type="number" min="0" :value="settings.limit_session ?? ''" @change="limit('limit_session', $event.target.value)"></label>
    <label class="hb-ctl"><span class="hb-ctl__label">Limit Forever</span><input class="hb-input hb-input--tiny" type="number" min="0" :value="settings.limit_forever ?? ''" @change="limit('limit_forever', $event.target.value)"></label>
    <label v-if="settings.limit_days" class="hb-ctl"><span class="hb-ctl__label">Once Every (days)</span><input class="hb-input hb-input--tiny" type="number" min="0" :value="settings.limit_days" @change="limit('limit_days', $event.target.value)"></label>
    <p class="hb-help">Buttons and links open it too: Link › Action › Popup. Show it only at some breakpoints with the Breakpoint condition under Location.</p>
  </div>`,
});

/* ———— Interactions ———— */

const IX_TRIGGERS = [
  ["click", "Click"], ["mouse_enter", "Mouse Enter"], ["mouse_leave", "Mouse Leave"], ["scroll_into_view", "Scroll Into View"],
  ["scroll_out_of_view", "Scroll Out Of View"], ["key_up", "Key Up"], ["key_down", "Key Down"], ["page_loaded", "Page Loaded"],
  ["page_scrolled", "Page Scrolled"],
];
const IX_ACTIONS = [
  ["show_element", "Show Element"], ["hide_element", "Hide Element"], ["toggle_element", "Toggle Element"], ["add_class", "Add Class"],
  ["remove_class", "Remove Class"], ["toggle_class", "Toggle Class"], ["set_variable", "Set Variable"],
  ["set_attribute", "Set Attribute"], ["remove_attribute", "Remove Attribute"], ["toggle_attribute", "Toggle Attribute"],
  ["scroll_to", "Scroll To"], ["focus", "Focus"], ["blur", "Blur"], ["control_popup", "Control Popup"],
  ["javascript_function", "JavaScript Function"],
];
// Each action's own controls (Breakdance's): [key, label, type, placeholder].
const IX_FIELDS = {
  add_class: [["css_class", "CSS Class", "text"]], remove_class: [["css_class", "CSS Class", "text"]],
  toggle_class: [["css_class", "CSS Class", "text"]],
  set_variable: [["variable_name", "Variable Name", "text"], ["variable_value", "Variable Value", "text"]],
  set_attribute: [["attribute_name", "Attribute Name", "text"], ["attribute_value", "Attribute Value", "text"]],
  remove_attribute: [["attribute_name", "Attribute Name", "text"]],
  toggle_attribute: [["attribute_name", "Attribute Name", "text"], ["attribute_value", "Attribute Value", "text"]],
  scroll_to: [["scroll_offset", "Scroll Offset", "number"], ["scroll_delay", "Scroll Delay", "unit"]],
  javascript_function: [["js_function_name", "JS Function Name", "text", "fn(maybeEvent, target, options)"]],
  show_element: [["display", "Display", "text", "block"]],
};
const TARGETS = [["this_element", "This Element"], ["target", "Trigger Target"], ["custom", "Custom"]];
const MATCHES = [["everywhere", "Everywhere"], ["limit_to_this_element", "Limit To This Element"], ["closest_parent", "Closest Parent"],
  ["children_of_target", "Children Of Target"]];
const OLD_T = { click: "click", mouseenter: "mouse_enter", mouseleave: "mouse_leave", in_view: "scroll_into_view", out_view: "scroll_out_of_view", page_load: "page_loaded" };
const OLD_A = { toggle_class: "toggle_class", add_class: "add_class", remove_class: "remove_class", toggle: "toggle_element", show: "show_element",
  hide: "hide_element", toggle_attribute: "toggle_attribute", open_popup: "control_popup", close_popup: "control_popup", scroll_to: "scroll_to" };

/* An interaction saved before, in Breakdance's shape (as hw.js reads it). */
export function upgradeInteraction(ix) {
  if (!isPlainObject(ix) || Array.isArray(ix.actions) || !ix.action) return ix;
  const v = ix.value || "";
  const a = { name: OLD_A[ix.action] || ix.action, target: "this_element", legacy: true };
  if (ix.target === "selector") Object.assign(a, { target: "custom", css_selector: ix.selector || "", match: "everywhere" });
  else if (ix.target === "parent" || ix.target === "next") a.target = ix.target;
  if (/_class$/.test(ix.action)) a.css_class = v;
  if (ix.action === "toggle_attribute") a.attribute_name = v;
  if (ix.action === "open_popup") Object.assign(a, { popup: String(v), popup_action: "open" });
  if (ix.action === "close_popup") Object.assign(a, { popup: "", popup_action: "close" });
  if (ix.action === "scroll_to") Object.assign(a, { target: "custom", css_selector: v, match: "everywhere" });
  if (ix.action === "copy") Object.assign(a, { name: "copy_text", text: v });
  return { trigger: OLD_T[ix.trigger] || ix.trigger, target: "this_element", actions: [a], legacy: true };
}

export const InteractionsInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const list = computed(() => (Array.isArray(props.modelValue) ? props.modelValue.map(upgradeInteraction).filter(isPlainObject) : []));
    const put = (l) => emit(ctx, l.length ? l : "");
    const add = () => put([...clone(list.value), { trigger: "click", target: "this_element", actions: [{ name: "toggle_class", target: "this_element", css_class: "is-active" }] }]);
    const del = (i) => { const l = clone(list.value); l.splice(i, 1); put(l); };
    const setIx = (i, k, v) => { const l = clone(list.value); l[i][k] = v; put(l); };
    const addAction = (i) => { const l = clone(list.value); l[i].actions = [...(l[i].actions || []), { name: "add_class", target: "this_element" }]; put(l); };
    const delAction = (i, j) => { const l = clone(list.value); l[i].actions.splice(j, 1); put(l); };
    const setAction = (i, j, k, v) => {
      const l = clone(list.value);
      const a = l[i].actions[j];
      if (k === "name") l[i].actions[j] = { name: v, target: a.target || "this_element", css_selector: a.css_selector, match: a.match, advanced: a.advanced };
      else a[k] = v;
      put(l);
    };
    const setAdvanced = (i, j, k, v) => {
      const l = clone(list.value);
      const a = l[i].actions[j];
      a.advanced = Object.assign({}, a.advanced, { [k]: v });
      put(l);
    };
    const toggleBp = (i, j, id, on) => {
      const cur = (((list.value[i].actions[j] || {}).advanced || {}).disable_at) || [];
      const n = on ? [...new Set([...cur, id])] : cur.filter((x) => x !== id);
      setAdvanced(i, j, "disable_at", n);
    };
    const unitParts = (v) => { const m = /^\s*(-?[\d.]+)\s*(ms|s)?\s*$/.exec(String(v || "")); return m ? [m[1], m[2] || "ms"] : ["", "ms"]; };
    const open = ref({});
    return { list, add, del, setIx, addAction, delAction, setAction, setAdvanced, toggleBp, unitParts, open,
      IX_TRIGGERS, IX_ACTIONS, IX_FIELDS, TARGETS, MATCHES, BREAKPOINTS, popups: boot.popups || [] };
  },
  template: `<div class="hb-ix">
    <div v-for="(x, i) in list" :key="i" class="hb-cond hb-ix__item">
      <div class="hb-row"><span class="hb-sub">Trigger</span>
        <select class="hb-input" :value="x.trigger" @change="setIx(i, 'trigger', $event.target.value)"><option v-for="t in IX_TRIGGERS" :key="t[0]" :value="t[0]">{{ t[1] }}</option></select>
        <button type="button" class="hb-mini" @click="del(i)" aria-label="Remove the interaction">✕</button></div>
      <template v-if="x.trigger === 'key_up' || x.trigger === 'key_down'">
        <label class="hb-row"><span class="hb-sub">Key</span><input class="hb-input" :value="x.key || ''" placeholder="Escape" @change="setIx(i, 'key', $event.target.value)"></label>
        <label class="hb-ctl"><span class="hb-ctl__label">CTRL</span><input class="switch" type="checkbox" :checked="!!x.ctrl_key" @change="setIx(i, 'ctrl_key', $event.target.checked)"></label>
        <label class="hb-ctl"><span class="hb-ctl__label">Shift</span><input class="switch" type="checkbox" :checked="!!x.shift_key" @change="setIx(i, 'shift_key', $event.target.checked)"></label>
      </template>
      <div v-if="x.trigger !== 'page_loaded'" class="hb-row"><span class="hb-sub">Target</span>
        <select class="hb-input" :value="x.target || 'this_element'" @change="setIx(i, 'target', $event.target.value)"><option value="this_element">This Element</option><option value="custom">Custom</option></select></div>
      <template v-if="x.target === 'custom'">
        <input class="hb-input" :value="x.css_selector || ''" placeholder="CSS Selector" @change="setIx(i, 'css_selector', $event.target.value)">
        <select class="hb-input" :value="x.match || 'everywhere'" @change="setIx(i, 'match', $event.target.value)"><option v-for="m in MATCHES.slice(0, 2)" :key="m[0]" :value="m[0]">{{ m[1] }}</option></select>
      </template>
      <span class="hb-ctl__label">Actions</span>
      <div v-for="(a, j) in (x.actions || [])" :key="j" class="hb-cond hb-ix__action">
        <div class="hb-row"><select class="hb-input" :value="a.name" @change="setAction(i, j, 'name', $event.target.value)">
          <option v-for="o in IX_ACTIONS" :key="o[0]" :value="o[0]">{{ o[1] }}</option><option v-if="a.name === 'copy_text'" value="copy_text">Copy Text</option></select>
          <button type="button" class="hb-mini" @click="delAction(i, j)" aria-label="Remove the action">✕</button></div>
        <template v-if="a.name !== 'control_popup' && a.name !== 'javascript_function'">
          <div class="hb-row"><span class="hb-sub">Target</span><select class="hb-input" :value="a.target || 'this_element'" @change="setAction(i, j, 'target', $event.target.value)">
            <option v-for="t in TARGETS" :key="t[0]" :value="t[0]">{{ t[1] }}</option>
            <option v-if="a.target === 'parent'" value="parent">Parent</option><option v-if="a.target === 'next'" value="next">Next Element</option></select></div>
          <template v-if="a.target === 'custom'">
            <input class="hb-input" :value="a.css_selector || ''" placeholder="CSS Selector" @change="setAction(i, j, 'css_selector', $event.target.value)">
            <select class="hb-input" :value="a.match || 'everywhere'" @change="setAction(i, j, 'match', $event.target.value)"><option v-for="m in MATCHES" :key="m[0]" :value="m[0]">{{ m[1] }}</option></select>
          </template>
        </template>
        <template v-for="f in (IX_FIELDS[a.name] || [])" :key="f[0]">
          <label v-if="f[2] === 'unit'" class="hb-row"><span class="hb-sub">{{ f[1] }}</span>
            <input class="hb-input hb-input--tiny" type="number" min="0" :value="unitParts(a[f[0]])[0]" @change="setAction(i, j, f[0], $event.target.value === '' ? '' : $event.target.value + unitParts(a[f[0]])[1])">
            <select class="hb-input hb-input--tiny" :value="unitParts(a[f[0]])[1]" @change="setAction(i, j, f[0], (unitParts(a[f[0]])[0] || '0') + $event.target.value)"><option>ms</option><option>s</option></select></label>
          <label v-else class="hb-row"><span class="hb-sub">{{ f[1] }}</span>
            <input class="hb-input" :type="f[2] === 'number' ? 'number' : 'text'" :value="a[f[0]] ?? ''" :placeholder="f[3] || ''" @change="setAction(i, j, f[0], f[2] === 'number' ? Number($event.target.value) : $event.target.value)"></label>
        </template>
        <template v-if="a.name === 'control_popup'">
          <label class="hb-row"><span class="hb-sub">Popup</span><select class="hb-input" :value="String(a.popup || '')" @change="setAction(i, j, 'popup', $event.target.value)">
            <option value="">All open popups</option><option v-for="p in popups" :key="p.id" :value="String(p.id)">{{ p.title }}</option></select></label>
          <div class="hb-bar" role="radiogroup"><button v-for="o in [['open', 'Open'], ['close', 'Close'], ['toggle', 'Toggle']]" :key="o[0]" type="button" class="hb-bar__btn" :class="{ 'is-on': (a.popup_action || 'open') === o[0] }" @click="setAction(i, j, 'popup_action', o[0])">{{ o[1] }}</button></div>
        </template>
        <label v-if="a.name === 'copy_text'" class="hb-row"><span class="hb-sub">Text</span><input class="hb-input" :value="a.text || ''" @change="setAction(i, j, 'text', $event.target.value)"></label>
        <button type="button" class="hb-link" @click="open[i + ':' + j] = !open[i + ':' + j]">Advanced</button>
        <div v-if="open[i + ':' + j]">
          <label class="hb-ctl"><span class="hb-ctl__label">Run Only Once</span><input class="switch" type="checkbox" :checked="!!(a.advanced && a.advanced.run_only_once)" @change="setAdvanced(i, j, 'run_only_once', $event.target.checked)"></label>
          <span class="hb-sub">Disable At</span>
          <div class="hb-bps"><label v-for="b in BREAKPOINTS" :key="b.id" class="hb-check"><input type="checkbox" :checked="((a.advanced && a.advanced.disable_at) || []).includes(b.id)" @change="toggleBp(i, j, b.id, $event.target.checked)"> {{ b.label }}</label></div>
        </div>
      </div>
      <button type="button" class="btn btn--xs" @click="addAction(i)">Add an action</button>
    </div>
    <button type="button" class="btn btn--xs" @click="add">Add an interaction</button>
  </div>`,
});
