/* What the property panel's inputs share: the motion of opening and
   closing (v-seg, HbCollapse), the icon set and HbIcon, the pickers that
   open the builder's modals, and the helpers inputs read and write their
   values with. */
import { isEmpty, isPlainObject } from "./compiler.js";
import { state } from "./store.js";

const { defineComponent, h, reactive, watch, Transition } = window.Vue;

/* ———— Motion ———— */
const MOTION_MS = 220;
const MOTION_EASE = "cubic-bezier(.2, .8, .2, 1)";
const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/* v-seg on a segmented control (.hb-bar, .hb-bps): a thumb under the chosen
   button that slides to the next one chosen. The thumb is the container's
   ::before, placed by --seg-x and --seg-w; it appears without sliding the
   first time, and hides when nothing is chosen. */
function placeThumb(el) {
  const on = el.querySelector(":scope > .is-on");
  if (!on || !on.offsetWidth) {
    el.classList.remove("has-thumb");
    return;
  }
  el.style.setProperty("--seg-x", on.offsetLeft + "px");
  el.style.setProperty("--seg-y", on.offsetTop + "px");
  el.style.setProperty("--seg-w", on.offsetWidth + "px");
  el.style.setProperty("--seg-h", on.offsetHeight + "px");
  if (!el.classList.contains("has-thumb")) {
    el.classList.add("has-thumb", "is-placing");
    requestAnimationFrame(() => requestAnimationFrame(() => el.classList.remove("is-placing")));
  }
}
export const segDirective = {
  mounted(el) {
    el.classList.add("hb-seg");
    requestAnimationFrame(() => placeThumb(el));
    if (window.ResizeObserver) {
      el.__segObserver = new ResizeObserver(() => placeThumb(el));
      el.__segObserver.observe(el);
    }
  },
  updated(el) { requestAnimationFrame(() => placeThumb(el)); },
  unmounted(el) { if (el.__segObserver) el.__segObserver.disconnect(); },
};

/* Wraps one element shown with v-if, and opens and closes it by its height,
   so a section or a row's children slide rather than jump. */
export const HbCollapse = defineComponent({
  name: "HbCollapse",
  setup(_, { slots }) {
    const run = (el, opening, done) => {
      if (reducedMotion()) return done();
      const full = el.scrollHeight + "px";
      const cs = getComputedStyle(el);
      const pad = [cs.paddingTop, cs.paddingBottom];
      const closed = () => { el.style.height = "0px"; el.style.paddingTop = "0px"; el.style.paddingBottom = "0px"; el.style.opacity = "0"; };
      const openUp = () => { el.style.height = full; el.style.paddingTop = pad[0]; el.style.paddingBottom = pad[1]; el.style.opacity = "1"; };
      el.style.overflow = "hidden";
      el.style.transition = "none";
      if (opening) closed(); else openUp();
      void el.offsetHeight;
      el.style.transition = `height ${MOTION_MS}ms ${MOTION_EASE}, padding ${MOTION_MS}ms ${MOTION_EASE}, opacity ${MOTION_MS}ms ease`;
      if (opening) openUp(); else closed();
      let finished = false;
      const end = (e) => {
        if (finished || (e && (e.target !== el || e.propertyName !== "height"))) return;
        finished = true;
        el.removeEventListener("transitionend", end);
        done();
      };
      el.addEventListener("transitionend", end);
      setTimeout(end, MOTION_MS + 80);
    };
    const clean = (el) => {
      for (const p of ["height", "paddingTop", "paddingBottom", "opacity", "overflow", "transition"]) el.style[p] = "";
    };
    return () => h(Transition, {
      css: false,
      onEnter: (el, done) => run(el, true, done), onAfterEnter: clean,
      onLeave: (el, done) => run(el, false, done), onAfterLeave: clean,
    }, slots);
  },
});

/* ———— Icons ———— */
export const icons = reactive({ lucide: null, brands: null });

export async function loadIcons() {
  if (icons.lucide) return;
  const [l, b] = await Promise.all([
    fetch("/static/builder/data/icons-lucide.json").then((r) => r.json()),
    fetch("/static/builder/data/icons-brands.json").then((r) => r.json()),
  ]);
  icons.lucide = l;
  icons.brands = b;
}

export const HbIcon = defineComponent({
  name: "HbIcon",
  props: { name: String, size: { type: Number, default: 18 } },
  setup(props) {
    return () => {
      const set = icons.lucide || {};
      const i = set[props.name] || set["square"];
      return h("svg", {
        class: "hb-i", width: props.size, height: props.size, viewBox: "0 0 24 24", fill: "none",
        stroke: "currentColor", "stroke-width": 1.8, "stroke-linecap": "round", "stroke-linejoin": "round",
        "aria-hidden": "true", innerHTML: i ? i.s : "",
      });
    };
  },
});

/* ———— Helpers ———— */
export function unitParts(v) {
  const s = v === null || v === undefined ? "" : String(v).trim();
  const m = s.match(/^(-?\d*\.?\d+)\s*([a-z%]*)$/i);
  if (m) return { num: m[1], unit: m[2] || "", raw: false };
  return { num: s, unit: "", raw: s !== "" };
}

export function emit(ctx, v) { ctx.emit("update:modelValue", v); }

/* Closes a control's floating panel (open) on a press outside its root. */
export function closeOnOutside(root, open) {
  const onDown = (e) => { if (open.value && root.value && !root.value.contains(e.target)) open.value = false; };
  watch(open, (on) => {
    if (on) document.addEventListener("pointerdown", onDown, true);
    else document.removeEventListener("pointerdown", onDown, true);
  });
}

/* A value with a breakpoint's own setting per key ({"@base": v, ...}) is
   handled by the row; inside composite values, a plain object. */
export const objOf = (v) => (isPlainObject(v) ? v : {});

/* Inside a composite value (typography, spacing...): one key's change,
   and one key's placeholder. */
export function subUpdate(props, ctx, key, v) {
  const next = Object.assign({}, isPlainObject(props.modelValue) ? props.modelValue : {});
  if (isEmpty(v)) delete next[key];
  else next[key] = v;
  emit(ctx, Object.keys(next).length ? next : "");
}

export function ph(props, key) {
  return isPlainObject(props.placeholder) ? props.placeholder[key] : undefined;
}

/* ———— Modals ———— */

export function pickMedia(kind = "image") {
  return new Promise((resolve) => { state.modal = { type: "media", kind, resolve }; });
}

export function pickIcon() {
  return new Promise((resolve) => { state.modal = { type: "icon", resolve }; });
}

export function pickDynamic(kind) {
  return new Promise((resolve) => { state.modal = { type: "dynamic", kind, resolve }; });
}
