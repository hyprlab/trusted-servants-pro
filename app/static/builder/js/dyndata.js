/* Dynamic data in the builder: a field's value from its raw value (the
   server's snapshot, /admin/builder/dynamic) and its options, then the
   Advanced options (Fallback, Limit Characters, Prepend, Append).

   The twin of compute() and finish() in hyprweb/builder/dynamic_values.py: the same
   value for the same raw value and options (tests/test_parity_dynamic.py).
   No Vue here, so Node can run it. */

const isObj = (v) => v !== null && typeof v === "object" && !Array.isArray(v);

/* What a control accepts (ctl.dynamic: Breakdance's return types, or the
   older kinds text, html, image and url). */
const ACCEPTS = { string: "string", text: "string", html: "string", url: "url", image: "image_url", image_url: "image_url",
  video: "video", gallery: "gallery", google_map: "google_map", query: "query", repeater: "repeater" };

export function accepted(kind) {
  const list = Array.isArray(kind) ? kind : [kind || "string"];
  return new Set(list.map((k) => ACCEPTS[k] || k));
}

export function fits(field, kind) {
  if (field.hidden) return false;
  const acc = accepted(kind);
  return (field.returns || ["string"]).some((r) => acc.has(r));
}

/* Options a value saved before fields had options means (dynamic.compute
   reads a value without "options" the same way). */
export const LEGACY_OPTIONS = {
  "post.date": { type: "published" }, "post.time": { type: "published" }, "entry.date": { type: "published" },
  "archive.title": { disable_prefix: true },
};

/* ———— Dates: PHP date() formats, as WordPress and Breakdance write them ———— */

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
  "November", "December"];
const pad = (n, w = 2) => String(n).padStart(w, "0");
const DAY_MS = 86400000;

export function parseIso(v) {
  const m = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?)?/.exec(String(v === null || v === undefined ? "" : v));
  if (!m) return null;
  const [y, mo, d, h, mi, s] = m.slice(1).map((x) => (x ? Number(x) : 0));
  if (mo < 1 || mo > 12 || h > 23 || mi > 59 || s > 59) return null;
  const t = Date.UTC(y, mo - 1, d, h, mi, s);
  const dt = new Date(t);
  if (dt.getUTCDate() !== d || dt.getUTCMonth() !== mo - 1) return null;
  return dt;
}

function ordinal(n) {
  if (n % 100 >= 11 && n % 100 <= 13) return "th";
  return { 1: "st", 2: "nd", 3: "rd" }[n % 10] || "th";
}

function isoWeek(dt) {
  const d = new Date(Date.UTC(dt.getUTCFullYear(), dt.getUTCMonth(), dt.getUTCDate()));
  d.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7) + 3);
  const year = d.getUTCFullYear();
  const jan4 = new Date(Date.UTC(year, 0, 4));
  const week = 1 + Math.round(((d - jan4) / DAY_MS - 3 + ((jan4.getUTCDay() + 6) % 7)) / 7);
  return [year, week];
}

function phpChar(ch, dt) {
  const y = dt.getUTCFullYear(), mo = dt.getUTCMonth() + 1, d = dt.getUTCDate();
  const h = dt.getUTCHours(), mi = dt.getUTCMinutes(), s = dt.getUTCSeconds();
  const wd = (dt.getUTCDay() + 6) % 7;
  const h12 = h % 12 || 12;
  switch (ch) {
    case "d": return pad(d);
    case "D": return DAYS[wd].slice(0, 3);
    case "j": return String(d);
    case "l": return DAYS[wd];
    case "N": return String(wd + 1);
    case "S": return ordinal(d);
    case "w": return String((wd + 1) % 7);
    case "z": return String(Math.round((Date.UTC(y, mo - 1, d) - Date.UTC(y, 0, 1)) / DAY_MS));
    case "W": return pad(isoWeek(dt)[1]);
    case "F": return MONTHS[mo - 1];
    case "m": return pad(mo);
    case "M": return MONTHS[mo - 1].slice(0, 3);
    case "n": return String(mo);
    case "t": return String(new Date(Date.UTC(y, mo, 0)).getUTCDate());
    case "L": return (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0 ? "1" : "0";
    case "o": return String(isoWeek(dt)[0]);
    case "Y": return String(y);
    case "y": return pad(y % 100);
    case "a": return h < 12 ? "am" : "pm";
    case "A": return h < 12 ? "AM" : "PM";
    case "g": return String(h12);
    case "G": return String(h);
    case "h": return pad(h12);
    case "H": return pad(h);
    case "i": return pad(mi);
    case "s": return pad(s);
    case "u": return "000000";
    case "v": return "000";
    case "e": case "T": return "UTC";
    case "P": return "+00:00";
    case "p": return "Z";
    case "O": return "+0000";
    case "Z": case "I": return "0";
    case "U": return String(Math.floor(dt.getTime() / 1000));
    case "c": return phpDate("Y-m-d\\TH:i:sP", dt);
    case "r": return phpDate("D, d M Y H:i:s O", dt);
    default: return ch;
  }
}

export function phpDate(fmt, dt) {
  let out = "";
  for (let i = 0; i < fmt.length; i++) {
    if (fmt[i] === "\\") { i++; if (i < fmt.length) out += fmt[i]; } else out += phpChar(fmt[i], dt);
  }
  return out;
}

/* WordPress's human_time_diff: "5 mins", "2 hours", "3 weeks". */
export function humanDiff(a, b) {
  const diff = Math.abs(Math.trunc((b.getTime() - a.getTime()) / 1000));
  const steps = [[60, 1, "second"], [3600, 60, "min"], [86400, 3600, "hour"], [604800, 86400, "day"],
    [2592000, 604800, "week"], [31536000, 2592000, "month"]];
  for (const [limit, unit, name] of steps) {
    if (diff < limit) {
      const n = unit > 1 ? Math.max(1, Math.floor((diff * 2 + unit) / (unit * 2))) : Math.max(1, diff);
      return `${n} ${name}${n === 1 ? "" : "s"}`;
    }
  }
  const n = Math.max(1, Math.floor((diff * 2 + 31536000) / (31536000 * 2)));
  return `${n} year${n === 1 ? "" : "s"}`;
}

/* ———— Videos ———— */

const VIDEO_RES = [
  ["youtube", /(?:youtube(?:-nocookie)?\.com\/(?:watch\?(?:[^#]*&)?v=|embed\/|shorts\/|live\/)|youtu\.be\/)([\w-]{6,})/, "https://www.youtube.com/embed/"],
  ["vimeo", /vimeo\.com\/(?:video\/|channels\/[\w-]+\/)?(\d+)/, "https://player.vimeo.com/video/"],
  ["dailymotion", /(?:dailymotion\.com\/(?:embed\/)?video\/|dai\.ly\/)([a-zA-Z0-9]+)/, "https://www.dailymotion.com/embed/video/"],
];

export function videoOf(url) {
  if (isObj(url)) return url.url ? url : null;
  url = String(url === null || url === undefined ? "" : url).trim();
  if (!url) return null;
  for (const [provider, rx, embed] of VIDEO_RES) {
    const m = rx.exec(url);
    if (m) return { url, provider, videoId: m[1], embedUrl: embed + m[1], type: "oembed", title: "", thumbnail: "", format: "" };
  }
  return { url, provider: "video", videoId: "", embedUrl: url, type: "video", title: "", thumbnail: "", format: "" };
}

/* ———— Values ———— */

function toInt(v, dflt = 0) {
  if (v === null || v === undefined || typeof v === "object" || v === "") return dflt;
  const n = Number(v);
  return Number.isFinite(n) ? Math.trunc(n) : dflt;
}

const has = (v) => v !== null && v !== undefined;
const str = (v) => (has(v) ? String(v) : "");

function quote(s) {
  return encodeURIComponent(s);
}

/* A field's value from its raw value and options, before the Advanced
   options: [value, isHtml]. opts null: a value saved before fields had
   options. */
export function compute(path, raw, opts, env, meta, esc) {
  const fmt = (meta && meta.fmt) || "text";
  const html = !!meta && meta.kind === "html";
  const legacy = opts === null || opts === undefined;
  const o = opts || {};
  if (fmt === "date" || fmt === "time" || fmt === "now") {
    let stamp;
    if (fmt === "now") stamp = raw;
    else if (isObj(raw)) stamp = raw[legacy ? "published" : (o.type || "modified")];
    else stamp = raw;
    const dt = parseIso(stamp);
    if (!dt) return ["", false];
    if (legacy && fmt === "date") {
      if (!isObj(raw)) return [str(raw), false];
      return [phpDate(env.date_format || "F j, Y", dt), false];
    }
    let form = legacy ? "" : (has(o.format) ? o.format : "");
    if (form === "Custom") form = o.format_custom || o.custom_format || "";
    if (form === "Human") return [humanDiff(dt, parseIso(env.now) || dt), false];
    if (!form) form = env[fmt === "time" ? "time_format" : "date_format"] || "F j, Y";
    return [phpDate(form, dt), false];
  }
  if (fmt === "terms") {
    const terms = Array.isArray(raw) ? raw : [];
    const sep = has(o.separator) ? String(o.separator) : ", ";
    if (o.link) return [terms.map((t) => `<a href="${esc(t.url || "")}" rel="tag">${esc(t.name || "")}</a>`).join(sep), true];
    return [terms.map((t) => str(t.name)).join(sep), false];
  }
  if (fmt === "comments") {
    if (!has(raw)) return ["", false];
    const n = toInt(raw);
    if (n === 0) return [has(o.zero) ? String(o.zero) : "No comments", false];
    if (n === 1) return [has(o.one) ? String(o.one) : "One comment", false];
    return [(has(o.more) ? String(o.more) : "% comments").split("%").join(String(n)), false];
  }
  if (fmt === "archive_title") {
    if (!isObj(raw)) return ["", false];
    return [legacy || o.disable_prefix ? str(raw.title) : str(raw.prefix) + str(raw.title), false];
  }
  if (fmt === "rss") {
    if (["pingback_url", "comments_atom_url", "comments_rss2_url"].includes(o.type)) return ["", false];
    return [str(raw), false];
  }
  if (fmt === "logout") {
    let url = str(raw);
    const redirect = str(o.redirect_url);
    if (url && redirect) url += (url.includes("?") ? "&" : "?") + "redirect_to=" + quote(redirect);
    return [url, false];
  }
  if (fmt === "name") {
    if (!isObj(raw)) return ["", false];
    return [str(raw[o.name_field || "display_name"]), false];
  }
  if (fmt === "param") {
    if (!isObj(raw)) return [str(raw), false];
    const v = raw[str(o.parameter_name)];
    return [has(v) ? String(v) : "", false];
  }
  if (fmt === "attachment") {
    const items = Array.isArray(raw) ? raw : [];
    const i = toInt(o.image_index, 0);
    return [i >= 0 && i < items.length ? items[i] : null, false];
  }
  if (fmt === "custom" || fmt === "custom_image" || fmt === "custom_video") {
    let v = isObj(raw) ? raw[str(o.key)] : null;
    if (fmt === "custom_image") v = isObj(v) ? v : (v ? { url: String(v), alt: "" } : null);
    else if (fmt === "custom_video") v = videoOf(v);
    else v = has(v) ? String(v) : "";
    return [v, false];
  }
  if (!has(raw)) return [null, false];
  if (typeof raw === "object") return [raw, false];
  return [String(raw), html];
}

const IMAGE_CONTROLS = new Set(["image", "media", "background"]);
const LIST_CONTROLS = new Set(["repeater", "gallery"]);
const HTML_CONTROLS = new Set(["richtext", "html"]);

/* The value as the control's type takes it, with the Advanced options. */
export function finish(v, isHtml, dyn, controlType, esc, safe) {
  if (IMAGE_CONTROLS.has(controlType)) {
    if (Array.isArray(v)) v = v.length ? v[0] : null;
    if (isObj(v) && v.url) return v;
    if (typeof v === "string" && v) return { url: v, alt: "" };
    for (const k of ["fallback_image", "fallback"]) if (isObj(dyn[k]) && dyn[k].url) return dyn[k];
    return null;
  }
  if (controlType === "video") {
    const got = videoOf(typeof v === "string" || isObj(v) ? v : "");
    if (got) return got;
    const fb = dyn.fallback_video;
    return typeof fb === "string" || isObj(fb) ? videoOf(fb) : null;
  }
  if (LIST_CONTROLS.has(controlType)) {
    const items = Array.isArray(v) ? v : (isObj(v) && v.url ? [v] : []);
    if (controlType === "gallery") return items;
    return items.filter(isObj).map((x) => ({ type: "image", image: x, caption: x.caption || "" }));
  }
  if (isObj(v)) v = v.url || "";
  else if (Array.isArray(v)) v = "";
  let text = has(v) ? String(v) : "";
  if (text === "") {
    const fb = dyn.fallback;
    text = typeof fb === "string" || typeof fb === "number" ? String(fb) : "";
    isHtml = false;
  }
  const limit = toInt(dyn.truncate, 0);
  if (limit > 0 && Array.from(text).length > limit) {
    text = Array.from(text.replace(/<[^>]*>/g, "")).slice(0, limit).join("") + "...";
    isHtml = false;
  }
  if (text === "") return controlType === "link" ? { type: "url", url: "" } : "";
  const before = str(("before" in dyn ? dyn.before : dyn.beforeContent) || "");
  const after = str(("after" in dyn ? dyn.after : dyn.afterContent) || "");
  if (isHtml || HTML_CONTROLS.has(controlType)) return safe(esc(before) + (isHtml ? text : esc(text)) + esc(after));
  const out = `${before}${text}${after}`;
  return controlType === "link" ? { type: "url", url: out } : out;
}

/* The raw value of a field in a snapshot. */
export function rawOf(path, values) {
  if (path.startsWith("url.param.")) {
    const args = values["url.param"];
    const v = isObj(args) ? args[path.slice(10)] : undefined;
    return has(v) ? String(v) : "";
  }
  const v = values[path];
  return v === undefined ? null : v;
}

export function metaOf(path, values, kinds) {
  const m = values.$meta && values.$meta[path];
  if (m) return m;
  const kind = (kinds && kinds[path]) || "text";
  return { fmt: "text", kind };
}

const DEFAULT_ENV = { date_format: "F j, Y", time_format: "g:i a" };

/* One dynamic value, ready for the element (dynamic.value's twin). */
export function resolveDyn(dyn, values, controlType, { esc, safe, kinds } = {}) {
  values = values || {};
  const path = String(dyn.$dyn || "");
  const env = Object.assign({ now: new Date().toISOString().slice(0, 19) }, DEFAULT_ENV, values.$env || {});
  const opts = isObj(dyn.options) ? dyn.options : null;
  const [v, isHtml] = compute(path, rawOf(path, values), opts, env, metaOf(path, values, kinds), esc);
  return finish(v, isHtml, dyn, controlType, esc, safe);
}
