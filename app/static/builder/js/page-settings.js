/* TS Pro: the Page settings panel (a page's width, spacing, background
   and particles) and its effect on the canvas: the server draws the page with the unsaved
   settings, and the page's own element is taken from that. */
import { api, hooks, state, toast } from "./store.js";
import { ControlRow, HbIcon, pickMedia } from "./controls.js";
import { frameDoc } from "./canvas.js";
import { urls } from "./host.js";
import { effects, lookFields, ranges, setLook, sitePx, textColor } from "./page-look.js";

const { defineComponent, computed } = window.Vue;

/* ———— The canvas ———— */

/* A running particle canvas carries its size, which the drawn one lacks. */
function markup(nodes) {
  return nodes.map((n) => {
    const copy = n.cloneNode(true);
    if (copy.querySelectorAll) copy.querySelectorAll("canvas").forEach((c) => ["width", "height", "style"].forEach((a) => c.removeAttribute(a)));
    return copy.outerHTML || "";
  }).join("");
}

function layersOf(article, root) {
  const out = [];
  for (let n = article.firstChild; n && n !== root; n = n.nextSibling) out.push(n);
  return out;
}

/* Running particles with the same effect take the new settings as they are
   (tspBuilderCanvasRefresh applies them) instead of starting over. */
function retune(live, fresh) {
  const [was, now] = [live, fresh].map((a) => a.querySelector(".fe-pp-particles canvas"));
  if (was && now && was.dataset.effect === now.dataset.effect) Object.assign(was.dataset, now.dataset);
}

/* Puts the drawn page's background, width and spacing on the canvas's. The
   background's layers are replaced only when they differ, so its motion
   doesn't start over while a slider moves. */
function wear(html) {
  const doc = frameDoc();
  const live = doc && doc.querySelector("article.fe-pp");
  const fresh = new DOMParser().parseFromString(html, "text/html").querySelector("article.fe-pp");
  if (!live || !fresh) return;
  const root = live.querySelector("#hw-canvas-root");
  const drawn = fresh.querySelector("#hw-canvas-root");
  live.className = fresh.className;
  live.setAttribute("style", fresh.getAttribute("style") || "");
  root.setAttribute("style", drawn.getAttribute("style") || "");
  retune(live, fresh);
  const old = layersOf(live, root);
  const next = layersOf(fresh, drawn);
  if (markup(old) !== markup(next)) {
    old.forEach((n) => n.remove());
    root.before(...next.map((n) => doc.importNode(n, true)));
  }
  doc.defaultView.tspBuilderCanvasRefresh(live);
}

let drawing = false;
let again = false;

/* One request at a time; a change made during one is drawn after it. */
async function relook() {
  if (drawing) { again = true; return; }
  drawing = true;
  do {
    again = false;
    try { wear((await api("POST", urls.look, { look: lookFields() })).html); } catch (err) { toast(err.message, true); }
  } while (again);
  drawing = false;
}
if (state.look) hooks.relook = relook;

/* ———— The panel ———— */

const WHAT = { width_mode: "width", max_width: "width", full_padding_pct: "width", bg_color: "background color",
  bg_color_dark: "background color", bg_color_dark_mode: "background color", bg_dynamic_key: "dynamic background",
  bg_dynbg_config_json: "dynamic background", bg_tile_scale: "background image", bg_mode: "background image" };

/* A number at its default shows as not set, with the default behind it, and
   resetting one goes back to it. */
const binding = {
  get: (path) => {
    const v = state.look[path];
    if (!(path in ranges)) return v || undefined;
    return Number(v) === ranges[path][2] ? undefined : Number(v);
  },
  inherited: (path) => (path === "particle_color" ? textColor : path in ranges ? ranges[path][2] : undefined),
  set: (path, value) => {
    const v = path in ranges && (value === "" || value === undefined) ? ranges[path][2] : value;
    setLook({ [path]: v ?? "" }, WHAT[path] || (path.startsWith("particle_") ? "particles" : "spacing"));
  },
};

const number = (key, label, unit, step, help) => ({ key, label, type: "number", min: ranges[key][0], max: ranges[key][1], step, units: [unit], help });

/* A choice that always has one value. */
const Choice = defineComponent({
  props: ["label", "name", "options"],
  setup(props) {
    const value = computed(() => state.look[props.name]);
    const pick = (v) => { if (v !== value.value) binding.set(props.name, v); };
    return { value, pick };
  },
  template: `<div class="hb-ctl"><div class="hb-ctl__head"><span class="hb-ctl__label">{{ label }}</span></div>
    <div class="hb-bar" v-seg role="radiogroup" :aria-label="label">
      <button v-for="o in options" :key="o[0]" type="button" class="hb-bar__btn" role="radio" :aria-checked="value === o[0]"
        :class="{ 'is-on': value === o[0] }" :title="o[2]" @click="pick(o[0])">{{ o[1] }}</button></div></div>`,
});

const BackgroundImage = defineComponent({
  components: { HbIcon },
  setup() {
    const image = computed(() => state.look.image);
    const choose = async () => {
      const m = await pickMedia("image");
      if (m && m.id) setLook({ bg_image_media_id: String(m.id), image: m.url }, "background image");
    };
    const remove = () => setLook({ bg_image_media_id: "none", image: "" }, "background image");
    return { image, choose, remove };
  },
  template: `<div class="hb-ctl is-wide"><div class="hb-ctl__head"><span class="hb-ctl__label">Image</span></div>
    <div class="hb-tsmedia">
      <button v-if="image" type="button" class="hb-tsmedia__thumb" @click="choose" title="Choose another"><img :src="image" alt=""></button>
      <div class="hb-row"><button type="button" class="btn btn--xs" @click="choose">{{ image ? 'Change…' : 'Choose…' }}</button>
        <button v-if="image" type="button" class="btn btn--xs" @click="remove">Remove</button></div>
    </div></div>`,
});

const EFFECT = { key: "particle_effect", label: "Effect", type: "select",
  options: [{ value: "", label: "None" }].concat(effects.map((e) => ({ value: e, label: e[0].toUpperCase() + e.slice(1) }))) };

const SPACING = ["pad_top", "pad_bottom", "pad_x", "section_gap", "block_margin_y"];

export const PageSettingsPanel = defineComponent({
  components: { BackgroundImage, Choice, ControlRow },
  setup() {
    const look = computed(() => state.look);
    const flush = () => setLook(Object.fromEntries(SPACING.map((k) => [k, 0])), "spacing");
    // A number typed past its range is brought back when its field is left.
    const settle = () => {
      const over = {};
      for (const [k, [low, high]] of Object.entries(ranges)) {
        const v = Math.round(Math.max(low, Math.min(high, Number(look.value[k]) || 0)));
        if (v !== Number(look.value[k])) over[k] = v;
      }
      if (Object.keys(over).length) setLook(over, "width");
    };
    return { look, binding, flush, settle, sitePx, number, EFFECT };
  },
  template: `<div class="hb-panel__body hb-docset" @focusout="settle">
    <h4 class="hb-label">Width</h4>
    <Choice label="Page width" name="width_mode" :options="[['site', 'Site', 'Follow Design › Layout'], ['boxed', 'Own', 'A maximum width for this page only'], ['full', 'Full', 'Edge to edge, with a side gutter']]"/>
    <p v-if="look.width_mode === 'site'" class="hb-help">{{ sitePx }} px, from Design › Layout.</p>
    <ControlRow v-if="look.width_mode === 'boxed'" :ctl="number('max_width', 'Maximum', 'px', 10)" :binding="binding"/>
    <ControlRow v-if="look.width_mode === 'full'" :ctl="number('full_padding_pct', 'Side gutter', '%', 1)" :binding="binding"/>
    <h4 class="hb-label">Spacing</h4>
    <ControlRow :ctl="number('pad_top', 'Top', 'px', 1, 'Space above the first section')" :binding="binding"/>
    <ControlRow :ctl="number('pad_bottom', 'Bottom', 'px', 1, 'Space below the last section')" :binding="binding"/>
    <ControlRow :ctl="number('pad_x', 'Sides', 'px', 1, 'Space left and right of the content')" :binding="binding"/>
    <ControlRow :ctl="number('section_gap', 'Section gap', 'px', 1, 'Space between sections')" :binding="binding"/>
    <ControlRow :ctl="number('block_margin_y', 'Block margin', 'px', 1, 'Space above and below each block')" :binding="binding"/>
    <div class="hb-row"><button type="button" class="btn btn--xs" @click="flush" title="Set all five to 0, so the content touches the header, the footer and the sides">No spacing</button></div>
    <h4 class="hb-label">Background</h4>
    <ControlRow :ctl="{ key: 'bg_color', label: 'Color', type: 'ts_color', dark: 'bg_color_dark', mode: 'bg_color_dark_mode' }" :binding="binding"/>
    <BackgroundImage/>
    <Choice v-if="look.image" label="Fit" name="bg_mode" :options="[['cover', 'Cover', 'Fill the page'], ['tile', 'Tile', 'Repeat it']]"/>
    <ControlRow v-if="look.image && look.bg_mode === 'tile'" :ctl="number('bg_tile_scale', 'Tile scale', '%', 5)" :binding="binding"/>
    <ControlRow :ctl="{ key: 'bg_dynamic_key', label: 'Dynamic background', type: 'ts_dynbg', config: 'bg_dynbg_config_json' }" :binding="binding"/>
    <h4 class="hb-label">Particles</h4>
    <ControlRow :ctl="EFFECT" :binding="binding"/>
    <template v-if="look.particle_effect">
      <ControlRow :ctl="number('particle_speed', 'Speed', '%', 10)" :binding="binding"/>
      <ControlRow :ctl="number('particle_size', 'Size', '%', 10)" :binding="binding"/>
      <ControlRow :ctl="number('particle_opacity', 'Opacity', '%', 5)" :binding="binding"/>
      <ControlRow :ctl="{ key: 'particle_color', label: 'Color', type: 'ts_color', dark: 'particle_color_dark', mode: 'particle_color_dark_mode' }" :binding="binding"/>
    </template>
  </div>`,
});
