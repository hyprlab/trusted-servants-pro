/* TS Pro: a page's width, spacing, background and particles
   (app/page_look.py), which the page's edit screen saves with the content.
   `state.look` holds them by the names of that screen's fields, except the
   dynamic background's three, which are one JSON value here, as the
   ts_dynbg control edits it. Null for anything but a page. The panel that
   edits them is page-settings.js. */
import { boot, hooks, pushHistory, state } from "./store.js";

const LOOK = boot.document.look;
const DYNBG = "bg_dynbg_config_json";

// Each number's lowest, highest and default; the site's width in px and
// its text color, which particles without a color take; the effects.
export const ranges = LOOK ? LOOK.ranges : {};
export const sitePx = LOOK ? LOOK.sitePx : 0;
export const textColor = LOOK ? LOOK.textColor : "";
export const effects = LOOK ? LOOK.effects : [];

const parse = (json) => { try { return JSON.parse(json || "{}") || {}; } catch (_) { return {}; } };

function fromFields(values) {
  const look = Object.assign({}, values, { image: LOOK.image });
  const config = {};
  const modes = parse(values[DYNBG + "__modes"]);
  const knobs = parse(values[DYNBG + "__knobs"]);
  if (Object.keys(modes).length) config.modes = modes;
  if (Object.keys(knobs).length) config.knobs = knobs;
  if (values[DYNBG + "__animate_off"] === "1") config.animate = false;
  for (const part of ["__modes", "__knobs", "__animate_off"]) delete look[DYNBG + part];
  look[DYNBG] = Object.keys(config).length ? JSON.stringify(config) : "";
  return look;
}

if (LOOK) state.look = fromFields(LOOK.values);

/* The look as the edit screen's fields, every one of them, as text. */
export function lookFields() {
  const out = {};
  for (const [k, v] of Object.entries(state.look)) if (k !== "image" && k !== DYNBG) out[k] = String(v ?? "");
  const config = parse(state.look[DYNBG]);
  out[DYNBG + "__modes"] = config.modes ? JSON.stringify(config.modes) : "";
  out[DYNBG + "__knobs"] = config.knobs ? JSON.stringify(config.knobs) : "";
  out[DYNBG + "__animate_off"] = config.animate === false ? "1" : "";
  return out;
}

/* Change some of it as one step of the undo history: `what` names the
   step, and changes to the same thing in quick succession are one step. */
export function setLook(patch, what) {
  Object.assign(state.look, patch);
  pushHistory("Changed the page's " + what, "look:" + what);
  state.dirty = true;
  state.version++;
  hooks.relook();
}
