/* Media: an image or a gallery from the media library, a video, an icon
   (from the library or an SVG file), an image size and a focus point. */
import { isPlainObject } from "./compiler.js";
import { HbIcon, emit, pickIcon, pickMedia } from "./controls-base.js";

const { defineComponent, computed, ref } = window.Vue;

/* ———— Media ———— */

const mediaValue = (m) => ({ url: m.url, alt: m.alt || "", id: m.id, width: m.width || undefined, height: m.height || undefined });

/* Breakdance's media control: one image from the media library or an
   address. Value: {url, alt, id, width, height}. */
export const ImageInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const url = computed(() => (isPlainObject(props.modelValue) ? props.modelValue.url : props.modelValue) || "");
    const choose = async () => {
      const m = await pickMedia("image");
      if (m) emit(ctx, mediaValue(m));
    };
    const setUrl = (u) => emit(ctx, u ? Object.assign({}, isPlainObject(props.modelValue) ? props.modelValue : {}, { url: u, id: undefined }) : "");
    return { url, choose, setUrl };
  },
  template: `<div class="hb-image">
    <button type="button" class="hb-image__thumb" @click="choose" :aria-label="url ? 'Change the image' : 'Choose an image'">
      <img v-if="url" :src="url" alt=""><span v-else>Choose</span></button>
    <div class="hb-image__side">
      <input class="hb-input" :value="url" placeholder="Or an address: https://…" @change="setUrl($event.target.value.trim())">
      <div class="hb-row"><button type="button" class="btn btn--xs" @click="choose">Media library</button>
        <button v-if="url" type="button" class="btn btn--xs btn--quiet" @click="$emit('update:modelValue', '')">Remove</button></div>
    </div>
  </div>`,
});

/* The media control with "multiple" (a gallery): a list of images, added
   from the media library, reordered by dragging, each removable. Value:
   [{url, alt, id, width, height}]. */
export const GalleryInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  components: { HbIcon },
  setup(props, ctx) {
    const list = computed(() => (Array.isArray(props.modelValue) ? props.modelValue.filter((x) => isPlainObject(x) || typeof x === "string") : []));
    const urlOf = (x) => (isPlainObject(x) ? x.url : x) || "";
    const add = async () => {
      const m = await pickMedia("image");
      if (m) emit(ctx, [...list.value, mediaValue(m)]);
    };
    const del = (i) => { const n = list.value.slice(); n.splice(i, 1); emit(ctx, n.length ? n : ""); };
    const dragging = ref(-1);
    const drop = (i) => {
      const from = dragging.value;
      dragging.value = -1;
      if (from < 0 || from === i) return;
      const n = list.value.slice();
      const [x] = n.splice(from, 1);
      n.splice(i, 0, x);
      emit(ctx, n);
    };
    return { list, urlOf, add, del, dragging, drop };
  },
  template: `<div class="hb-gallery">
    <div v-if="list.length" class="hb-gallery__grid">
      <div v-for="(m, i) in list" :key="i + urlOf(m)" class="hb-gallery__item" :class="{ 'is-dragging': dragging === i }" draggable="true"
        @dragstart="dragging = i" @dragend="dragging = -1" @dragover.prevent @drop.prevent="drop(i)">
        <img :src="urlOf(m)" alt="">
        <button type="button" class="hb-gallery__del" :aria-label="'Remove image ' + (i + 1)" @click="del(i)"><HbIcon name="x" :size="12"/></button>
      </div>
    </div>
    <p v-else class="hb-help">No images yet.</p>
    <div class="hb-row"><button type="button" class="btn btn--xs" @click="add">Add images</button>
      <button v-if="list.length" type="button" class="btn btn--xs btn--quiet" @click="$emit('update:modelValue', '')">Remove all</button></div>
  </div>`,
});

export const MediaInput = defineComponent({
  props: ["ctl", "modelValue", "placeholder"], emits: ["update:modelValue"],
  components: { ImageInput, GalleryInput },
  template: `<GalleryInput v-if="ctl.multiple" :ctl="ctl" :modelValue="modelValue" @update:modelValue="$emit('update:modelValue', $event)"/>
    <ImageInput v-else :ctl="ctl" :modelValue="modelValue" :placeholder="placeholder" @update:modelValue="$emit('update:modelValue', $event)"/>`,
});

/* Breakdance's video control: an address (YouTube, Vimeo, Dailymotion, or
   a video file) or a video from the media library, limited to the
   control's providers when it names them. Value, as Breakdance's: {url,
   embedUrl, format: "video", type: "oembed" | "video", source: <provider>
   | "local", provider, videoId, thumbnail, mime}. */
const VIDEO_FILE_RE = /\.(mp4|m4v|webm|ogv|flv|mov)(\?.*)?$/i;

export function parseVideo(url) {
  const u = String(url || "").trim();
  if (!u) return null;
  if (VIDEO_FILE_RE.test(u)) {
    const ext = VIDEO_FILE_RE.exec(u)[1].toLowerCase();
    const mime = { ogv: "video/ogg", flv: "video/x-flv", mov: "video/quicktime", m4v: "video/mp4" }[ext] || `video/${ext}`;
    return { url: u, mime, embedUrl: u, format: "video", type: "video", source: "local" };
  }
  let m = /(?:youtube(?:-nocookie)?\.com\/(?:watch\?(?:.*&)?v=|embed\/|shorts\/|live\/|v\/)|youtu\.be\/)([\w-]{6,})/i.exec(u);
  if (m) {
    return { url: u, embedUrl: `https://www.youtube.com/embed/${m[1]}`, format: "video", type: "oembed", source: "youtube",
      provider: "youtube", videoId: m[1], thumbnail: `https://i.ytimg.com/vi/${m[1]}/hqdefault.jpg` };
  }
  m = /vimeo\.com\/(?:video\/|channels\/[\w-]+\/|groups\/[\w-]+\/videos\/)?(\d+)/i.exec(u);
  if (m) {
    return { url: u, embedUrl: `https://player.vimeo.com/video/${m[1]}`, format: "video", type: "oembed", source: "vimeo",
      provider: "vimeo", videoId: m[1] };
  }
  m = /(?:dailymotion\.com\/(?:embed\/)?video\/|dai\.ly\/)([a-z0-9]+)/i.exec(u);
  if (m) {
    return { url: u, embedUrl: `https://www.dailymotion.com/embed/video/${m[1]}`, format: "video", type: "oembed",
      source: "dailymotion", provider: "dailymotion", videoId: m[1] };
  }
  return null;
}

export const VideoInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const v = computed(() => (isPlainObject(props.modelValue) ? props.modelValue : (typeof props.modelValue === "string" && props.modelValue ? parseVideo(props.modelValue) || { url: props.modelValue } : null)));
    const error = ref("");
    const providers = computed(() => (props.ctl && Array.isArray(props.ctl.providers) ? props.ctl.providers : []));
    const onInput = (raw) => {
      error.value = "";
      const u = String(raw || "").trim();
      if (!u) return emit(ctx, "");
      const parsed = parseVideo(u);
      if (!parsed) { error.value = "Unable to retrieve a video from this URL"; return; }
      if (parsed.provider && providers.value.length && !providers.value.includes(parsed.provider)) {
        error.value = `Videos from ${parsed.provider} are not allowed for this field. Allowed embed platforms are ${providers.value.join(", ")}`;
        return;
      }
      emit(ctx, parsed);
    };
    const upload = async () => {
      const m = await pickMedia("video");
      if (!m) return;
      error.value = "";
      emit(ctx, { url: m.url, mime: m.mime || "", embedUrl: m.url, format: "video", type: "video", source: "local" });
    };
    return { v, error, onInput, upload, providers };
  },
  template: `<div class="hb-video">
    <p v-if="error" class="hb-alert hb-alert--error">{{ error }}</p>
    <div class="hb-row">
      <input class="hb-input" :value="v ? v.url : ''" placeholder="Paste or type URL" spellcheck="false" @change="onInput($event.target.value)">
      <button type="button" class="btn btn--xs" @click="upload">Upload</button>
    </div>
    <div v-if="v && v.url" class="hb-video__preview">
      <img v-if="v.thumbnail" :src="v.thumbnail" alt="">
      <span class="hb-sub">{{ v.type === 'video' ? 'Video file' : (v.provider || 'Video') + (v.videoId ? ': ' + v.videoId : '') }}</span>
    </div>
  </div>`,
});

/* Breakdance's icon control: an icon from the icon library, or an SVG
   file of one's own (its markup kept, scripts and handlers taken out).
   Value: {svg, kind: "stroke" | "fill" | "custom", name, viewBox} or {url}. */
export function cleanSvg(text) {
  const doc = new DOMParser().parseFromString(String(text || ""), "image/svg+xml");
  const svg = doc.documentElement;
  if (!svg || svg.nodeName.toLowerCase() !== "svg" || doc.querySelector("parsererror")) return null;
  svg.querySelectorAll("script, foreignObject, iframe, object, embed").forEach((n) => n.remove());
  for (const el of [svg, ...svg.querySelectorAll("*")]) {
    for (const a of [...el.attributes]) {
      if (/^on/i.test(a.name) || /^\s*javascript:/i.test(a.value) || ((a.name === "href" || a.name === "xlink:href") && !/^#/.test(a.value))) el.removeAttribute(a.name);
    }
  }
  let box = svg.getAttribute("viewBox");
  if (!box) {
    const w = parseFloat(svg.getAttribute("width")), hgt = parseFloat(svg.getAttribute("height"));
    box = w && hgt ? `0 0 ${w} ${hgt}` : "0 0 24 24";
  }
  return { svg: svg.innerHTML.trim(), kind: "custom", viewBox: box.trim().replace(/\s+/g, " ") };
}

export const IconInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const choose = async () => { const i = await pickIcon(); if (i) emit(ctx, i); };
    const error = ref("");
    const upload = async (e) => {
      const f = e.target.files && e.target.files[0];
      e.target.value = "";
      if (!f) return;
      error.value = "";
      const icon = cleanSvg(await f.text());
      if (!icon || !icon.svg) { error.value = "That file isn't an SVG image."; return; }
      emit(ctx, Object.assign(icon, { name: "upload:" + f.name.replace(/\.svg$/i, "") }));
    };
    const svg = computed(() => {
      const v = props.modelValue;
      if (!isPlainObject(v)) return "";
      if (v.url) return `<img src="${v.url}" alt="" style="width:22px;height:22px">`;
      if (v.kind === "custom") return `<svg viewBox="${v.viewBox || "0 0 24 24"}" width="22" height="22" fill="currentColor">${v.svg}</svg>`;
      return v.kind === "fill"
        ? `<svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor">${v.svg}</svg>`
        : `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${v.svg}</svg>`;
    });
    return { choose, svg, upload, error };
  },
  template: `<div class="hb-iconin">
    <button type="button" class="hb-iconin__btn" @click="choose" :aria-label="modelValue ? 'Change the icon' : 'Choose an icon'"><span v-if="svg" v-html="svg"></span><span v-else class="hb-sub">None</span></button>
    <button type="button" class="btn btn--xs" @click="choose">{{ modelValue ? 'Change' : 'Choose' }}</button>
    <label class="btn btn--xs btn--quiet">Upload SVG<input type="file" accept=".svg,image/svg+xml" hidden @change="upload"></label>
    <button v-if="modelValue" type="button" class="btn btn--xs btn--quiet" @click="$emit('update:modelValue', '')">Remove</button>
    <p v-if="error" class="hb-help">{{ error }}</p>
  </div>`,
});

const SIZES = [["", "Full"], ["large", "Large (1600)"], ["medium", "Medium (900)"], ["small", "Small (480)"], ["thumbnail", "Thumbnail (240)"]];
export const MediaSizeInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  setup() { return { SIZES }; },
  template: `<select class="hb-input hb-select" :value="modelValue || ''" @change="$emit('update:modelValue', $event.target.value)">
    <option v-for="s in SIZES" :key="s[0]" :value="s[0]">{{ s[1] }}</option></select>`,
});

/* A point on a square, in percent ({x, y}); "grid_mode" snaps to thirds. */
export const FocusPointInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const v = computed(() => (isPlainObject(props.modelValue) ? props.modelValue : { x: 50, y: 50 }));
    const pickAt = (e) => {
      const r = e.currentTarget.getBoundingClientRect();
      let x = Math.round(((e.clientX - r.left) / r.width) * 100), y = Math.round(((e.clientY - r.top) / r.height) * 100);
      if (props.ctl.grid_mode) { x = Math.round(x / 50) * 50; y = Math.round(y / 50) * 50; }
      emit(ctx, { x: Math.max(0, Math.min(100, x)), y: Math.max(0, Math.min(100, y)) });
    };
    const setAxis = (k, n) => emit(ctx, Object.assign({}, v.value, { [k]: n === "" ? 50 : Number(n) }));
    return { v, pickAt, setAxis };
  },
  template: `<div class="hb-focus">
    <div class="hb-focus__pad" :class="{ 'is-grid': ctl.grid_mode }" @click="pickAt"><span class="hb-focus__dot" :style="{ left: v.x + '%', top: v.y + '%' }"></span></div>
    <div class="hb-grid2"><label class="hb-mini-field">X <input class="hb-input" type="number" min="0" max="100" :value="v.x" @change="setAxis('x', $event.target.value)">%</label>
      <label class="hb-mini-field">Y <input class="hb-input" type="number" min="0" max="100" :value="v.y" @change="setAxis('y', $event.target.value)">%</label></div>
  </div>`,
});
