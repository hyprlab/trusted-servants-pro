/* Links and what they point at: the link input (its chooser, its type,
   contact, lightbox and action settings), and the inputs that pick a
   document, a global block or a post. */
import { isEmpty, isPlainObject } from "./compiler.js";
import { api, boot, def, state } from "./store.js";
import { normalizeLink } from "./render.js";
import { HbCollapse, HbIcon, closeOnOutside, emit, objOf } from "./controls-base.js";
import { ToggleInput } from "./controls-basic.js";
import { ImageInput, VideoInput } from "./controls-media.js";

const { defineComponent, computed, ref, onMounted } = window.Vue;

/* ———— Link ———— */

/* Elements of the open document a link can point at or act on. */
function documentNodes() {
  const out = [];
  const walk = (n) => { for (const c of (n && n.children) || []) { out.push(c); walk(c); } };
  walk(state.tree);
  return out;
}

function pageAnchors() {
  const ids = [];
  for (const n of documentNodes()) {
    const p = n.props || {};
    const id = (((p.settings || {}).advanced || {}).id) || p._html_id;
    if (typeof id === "string" && id.trim() && !ids.includes(id.trim())) ids.push(id.trim());
  }
  return ids;
}

function documentSliders() {
  return documentNodes().filter((n) => /slider/.test(n.type) || ((((n.props || {}).design || {}).list || {}).layout === "slider"))
    .map((n) => ({ value: `hw-${state.doc.id}-${n.id}`, label: `${(def(n.type) || {}).label || n.type} #${n.id}` }));
}

const LINK_TYPES = [["url", "URL"], ["lightbox", "Lightbox"], ["contact", "Contact"], ["action", "Action"]];
const CONTACT_TYPES = [["email", "Email"], ["tel", "Tel"], ["sms", "SMS"], ["whatsapp", "WhatsApp"]];
const ACTION_TYPES = [["slider", "Control Slider"], ["popup", "Popup"]];
const SLIDER_ACTIONS = [["next", "Next Slide"], ["previous", "Previous Slide"], ["goto", "Go To Slide"]];
const POPUP_ACTIONS = [["open", "Open"], ["close", "Close"], ["toggle", "Toggle"]];

/* A link value to edit: Breakdance's shape, older Hyprweb links read into it. */
function editableLink(v) {
  const n = normalizeLink(isPlainObject(v) && "$dyn" in v ? "" : v) || { type: "url", url: "" };
  delete n.new_tab;
  if (n.type !== (isPlainObject(v) ? v.type || "url" : "url") || n.ref) delete n.id;
  return JSON.parse(JSON.stringify(n));
}

/* Search for the link chooser: pages, posts, entries and this page's
   anchors (#id). */
export const LinkChooser = defineComponent({
  emits: ["pick", "close"],
  setup(_, ctx) {
    const q = ref("");
    const found = ref([]);
    let timer = null;
    const search = () => {
      clearTimeout(timer);
      timer = setTimeout(async () => {
        // TS Pro: links go to its pages (listed with the builder).
        found.value = [];
      }, 180);
    };
    onMounted(search);
    const match = (t) => !q.value.trim() || String(t || "").toLowerCase().includes(q.value.trim().toLowerCase());
    const groups = computed(() => {
      const out = [];
      const anchors = pageAnchors().filter(match).map((id) => ({ label: "#" + id, url: "#" + id }));
      if (anchors.length) out.push({ label: "On this page", items: anchors });
      const pages = (boot.pages || []).filter((p) => match(p.title)).slice(0, 30)
        .map((p) => ({ label: p.title, sub: p.url, url: p.url, ref: { kind: "page", id: p.id } }));
      if (pages.length) out.push({ label: "Pages", items: pages });
      const posts = found.value.filter((i) => i.group !== "Pages").map((i) => {
        const isPost = /^\d+$/.test(String(i.id));
        return { label: i.title, sub: i.url, url: i.url, ref: isPost ? { kind: "post", id: Number(i.id) } : undefined };
      });
      if (posts.length) out.push({ label: "Posts and tags", items: posts });
      const entries = ((boot.previews || {}).entries || []).filter((e) => match(e.title)).slice(0, 30)
        .map((e) => ({ label: e.title, sub: e.collection, url: "", ref: { kind: "entry", id: e.id } }));
      if (entries.length) out.push({ label: "Collection entries", items: entries });
      return out;
    });
    return { q, search, groups, pick: (i) => ctx.emit("pick", i) };
  },
  template: `<div class="hb-pop hb-linkpick" @keydown.esc="$emit('close')">
    <input class="hb-input" v-model="q" placeholder="Search pages" @input="search" autofocus>
    <div class="hb-linkpick__list">
      <template v-for="g in groups" :key="g.label">
        <div class="hb-pop__label">{{ g.label }}</div>
        <button v-for="(i, k) in g.items" :key="g.label + k" type="button" class="hb-font__opt" @click="pick(i)">{{ i.label }} <small v-if="i.sub">{{ i.sub }}</small></button>
      </template>
      <p v-if="!groups.length" class="hb-help">Nothing found.</p>
    </div>
  </div>`,
});

/* Breakdance's link control: an address (with a chooser for pages, posts,
   entries and anchors on this page), and in its settings the Type: URL,
   Lightbox (an image or a video), Contact (email with subject and message,
   phone, SMS, WhatsApp) or Action (control a slider; open, close or toggle
   a popup); Open in new tab, nofollow, and Advanced: the link's ID and
   attributes. Value: {type, url, ref?: {kind, id}, openInNewTab, nofollow,
   lightbox: {type, image, video, disableAutoplay}, contact: {type, email,
   subject, message, phoneNumber}, action: {type, popupOptions: {popupId,
   popupAction}, sliderOptions: {elementId, actionType, slideIndex}},
   html: {id, attributes: [{name, value}]}}. */
export const LinkInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  components: { HbIcon, LinkChooser, ImageInput, VideoInput, ToggleInput, HbCollapse },
  setup(props, ctx) {
    const root = ref(null);
    const v = computed(() => editableLink(props.modelValue));
    const settings = ref(false);
    const chooser = ref(false);
    closeOnOutside(root, chooser);
    const advanced = ref(false);
    const put = (n) => emit(ctx, n);
    const update = (path, x) => {
      const n = editableLink(props.modelValue);
      const keys = path.split(".");
      let o = n;
      for (const k of keys.slice(0, -1)) { if (!isPlainObject(o[k])) o[k] = {}; o = o[k]; }
      const last = keys[keys.length - 1];
      if (isEmpty(x) || x === false) delete o[last];
      else o[last] = x;
      put(n);
    };
    const setUrl = (raw) => {
      const u = String(raw || "").trim().replace(/<(br\s+)?(br)?>/gi, "");
      if (!u) return emit(ctx, "");
      const n = editableLink(props.modelValue);
      n.type = "url";
      if (n.url !== u) delete n.ref;
      n.url = u;
      put(n);
    };
    const pick = (i) => {
      const n = editableLink(props.modelValue);
      n.type = "url";
      n.url = i.url || "";
      if (i.ref) n.ref = i.ref;
      else delete n.ref;
      chooser.value = false;
      put(n);
    };
    const refLabel = computed(() => {
      const r = v.value.ref;
      if (!r) return "";
      if (r.kind === "page") { const p = (boot.pages || []).find((x) => x.id === Number(r.id)); return p ? "Page: " + p.title : "Page"; }
      if (r.kind === "entry") { const e = ((boot.previews || {}).entries || []).find((x) => x.id === Number(r.id)); return e ? "Entry: " + e.title : "Entry"; }
      const p = ((boot.previews || {}).posts || []).find((x) => x.id === Number(r.id));
      return p ? "Post: " + p.title : "Post";
    });
    const typeLabel = computed(() => (LINK_TYPES.find((t) => t[0] === v.value.type) || ["", v.value.type])[1]);
    const contact = computed(() => objOf(v.value.contact));
    const lightbox = computed(() => objOf(v.value.lightbox));
    const action = computed(() => objOf(v.value.action));
    const popup = computed(() => objOf(action.value.popupOptions));
    const slider = computed(() => objOf(action.value.sliderOptions));
    const attrs = computed(() => (Array.isArray(objOf(v.value.html).attributes) ? v.value.html.attributes : []));
    const setAttr = (i, k, x) => { const list = attrs.value.map((a) => Object.assign({}, a)); list[i][k] = x; update("html.attributes", list); };
    const addAttr = () => update("html.attributes", [...attrs.value.map((a) => Object.assign({}, a)), { name: "", value: "" }]);
    const delAttr = (i) => { const list = attrs.value.slice(); list.splice(i, 1); update("html.attributes", list); };
    const sliders = computed(() => { void state.version; return documentSliders(); });
    return { root, v, settings, chooser, advanced, update, setUrl, pick, refLabel, typeLabel, contact, lightbox, action, popup, slider,
      attrs, setAttr, addAttr, delAttr, sliders, popups: boot.popups || [], LINK_TYPES, CONTACT_TYPES, ACTION_TYPES, SLIDER_ACTIONS, POPUP_ACTIONS };
  },
  template: `<div class="hb-link" ref="root" :class="{ 'is-expanded': settings }">
    <div class="hb-link__input">
      <input v-if="v.type === 'url'" class="hb-input" :value="v.url || ''" placeholder="Paste or type an URL" spellcheck="false" @change="setUrl($event.target.value)">
      <button v-else type="button" class="hb-input hb-link__type" @click="settings = !settings">{{ typeLabel }}</button>
      <button type="button" class="hb-link__act" title="Choose a page, post, entry or anchor" :aria-expanded="chooser" @click="chooser = !chooser"><HbIcon name="link" :size="14"/></button>
      <button type="button" class="hb-link__act" :class="{ 'is-on': settings }" title="Link settings" :aria-expanded="settings" @click="settings = !settings; chooser = false"><HbIcon name="settings" :size="14"/></button>
      <LinkChooser v-if="chooser" @pick="pick" @close="chooser = false"/>
    </div>
    <p v-if="v.type === 'url' && refLabel" class="hb-help">{{ refLabel }}: the address follows it if it moves.</p>
    <HbCollapse><div v-if="settings" class="hb-link__settings">
      <div class="hb-typo__row"><span class="hb-sub">Type</span><select class="hb-input" :value="v.type" @change="update('type', $event.target.value)">
        <option v-for="t in LINK_TYPES" :key="t[0]" :value="t[0]">{{ t[1] }}</option></select></div>
      <template v-if="v.type === 'lightbox'">
        <div class="hb-bar" v-seg>
          <button type="button" class="hb-bar__btn" :class="{ 'is-on': lightbox.type === 'image' }" @click="update('lightbox.type', 'image')"><HbIcon name="image" :size="14"/> Image</button>
          <button type="button" class="hb-bar__btn" :class="{ 'is-on': lightbox.type === 'video' }" @click="update('lightbox.type', 'video')"><HbIcon name="video" :size="14"/> Video</button>
        </div>
        <div v-if="lightbox.type === 'image'" class="hb-field"><span class="hb-sub">Image</span>
          <ImageInput :ctl="{}" :modelValue="lightbox.image" @update:modelValue="update('lightbox.image', $event)"/></div>
        <template v-if="lightbox.type === 'video'">
          <div class="hb-field"><span class="hb-sub">Video</span><VideoInput :ctl="{}" :modelValue="lightbox.video" @update:modelValue="update('lightbox.video', $event)"/></div>
          <div class="hb-typo__row hb-typo__row--toggle"><span class="hb-sub">Disable Autoplay</span><ToggleInput :ctl="{}" :modelValue="!!lightbox.disableAutoplay" @update:modelValue="update('lightbox.disableAutoplay', $event)"/></div>
        </template>
      </template>
      <template v-if="v.type === 'contact'">
        <select class="hb-input" :value="contact.type || ''" @change="update('contact.type', $event.target.value)">
          <option value="" disabled>Select a type...</option><option v-for="t in CONTACT_TYPES" :key="t[0]" :value="t[0]">{{ t[1] }}</option></select>
        <template v-if="contact.type === 'email'">
          <label class="hb-field"><span class="hb-sub">Email</span><input class="hb-input" type="email" :value="contact.email || ''" @change="update('contact.email', $event.target.value.trim())"></label>
          <label class="hb-field"><span class="hb-sub">Subject</span><input class="hb-input" :value="contact.subject || ''" @change="update('contact.subject', $event.target.value)"></label>
        </template>
        <label v-if="['tel', 'sms', 'whatsapp'].includes(contact.type)" class="hb-field"><span class="hb-sub">Phone Number</span>
          <input class="hb-input" type="tel" :value="contact.phoneNumber || ''" @change="update('contact.phoneNumber', $event.target.value.trim())"></label>
        <label v-if="['email', 'whatsapp'].includes(contact.type)" class="hb-field"><span class="hb-sub">Message</span>
          <textarea class="hb-input" rows="3" :value="contact.message || ''" @change="update('contact.message', $event.target.value)"></textarea></label>
      </template>
      <template v-if="v.type === 'action'">
        <select class="hb-input" :value="action.type || ''" @change="update('action.type', $event.target.value)">
          <option value="" disabled>Select a type...</option><option v-for="t in ACTION_TYPES" :key="t[0]" :value="t[0]">{{ t[1] }}</option></select>
        <template v-if="action.type === 'slider'">
          <div class="hb-typo__row"><span class="hb-sub">Slider</span><select class="hb-input" :value="slider.elementId || ''" @change="update('action.sliderOptions.elementId', $event.target.value)">
            <option value="">Choose…</option><option v-for="s in sliders" :key="s.value" :value="s.value">{{ s.label }}</option></select></div>
          <div class="hb-typo__row"><span class="hb-sub">Action</span><select class="hb-input" :value="slider.actionType || ''" @change="update('action.sliderOptions.actionType', $event.target.value)">
            <option value="">Choose…</option><option v-for="t in SLIDER_ACTIONS" :key="t[0]" :value="t[0]">{{ t[1] }}</option></select></div>
          <div v-if="slider.actionType === 'goto'" class="hb-typo__row"><span class="hb-sub">Slide #</span>
            <input class="hb-input" type="number" min="1" :value="slider.slideIndex ?? ''" @input="update('action.sliderOptions.slideIndex', $event.target.value === '' ? '' : Number($event.target.value))"></div>
        </template>
        <template v-if="action.type === 'popup'">
          <label class="hb-field"><span class="hb-sub">Popup</span><select class="hb-input" :value="popup.popupId ?? ''" @change="update('action.popupOptions.popupId', Number($event.target.value) || '')">
            <option value="">Select a popup...</option><option v-for="p in popups" :key="p.id" :value="p.id">{{ p.title }}</option></select></label>
          <label class="hb-field"><span class="hb-sub">Action</span><select class="hb-input" :value="popup.popupAction || 'open'" @change="update('action.popupOptions.popupAction', $event.target.value)">
            <option v-for="t in POPUP_ACTIONS" :key="t[0]" :value="t[0]">{{ t[1] }}</option></select></label>
        </template>
      </template>
      <div v-if="v.type === 'url' || v.type === 'contact'" class="hb-typo__row hb-typo__row--toggle"><span class="hb-sub">Open in new tab</span>
        <ToggleInput :ctl="{}" :modelValue="!!v.openInNewTab" @update:modelValue="update('openInNewTab', $event)"/></div>
      <div v-if="v.type === 'url'" class="hb-typo__row hb-typo__row--toggle"><span class="hb-sub">nofollow</span>
        <ToggleInput :ctl="{}" :modelValue="!!v.nofollow" @update:modelValue="update('nofollow', $event)"/></div>
      <div class="hb-subacc" :class="{ 'is-open': advanced }">
        <button type="button" class="hb-subacc__head" @click="advanced = !advanced" :aria-expanded="advanced"><span :class="{ 'is-set': !!(v.html && (v.html.id || attrs.length)) }">Advanced</span><HbIcon name="chevron-down" :size="13" class="hb-sec__caret"/></button>
        <div v-if="advanced" class="hb-subacc__body">
          <label class="hb-field"><span class="hb-sub">ID</span><input class="hb-input" :value="(v.html && v.html.id) || ''" spellcheck="false" @change="update('html.id', $event.target.value.trim())"></label>
          <div class="hb-field"><span class="hb-sub">Attributes</span>
            <div v-for="(a, i) in attrs" :key="i" class="hb-row">
              <input class="hb-input" :value="a.name" placeholder="Name" aria-label="Name" @change="setAttr(i, 'name', $event.target.value.trim())">
              <input class="hb-input" :value="a.value" placeholder="Value" aria-label="Value" @change="setAttr(i, 'value', $event.target.value)">
              <button type="button" class="hb-mini" title="Remove" @click="delAttr(i)">✕</button>
            </div>
            <button type="button" class="btn btn--xs" @click="addAttr">Add attribute</button></div>
        </div>
      </div>
    </div></HbCollapse>
  </div>`,
});

export const DocumentInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  setup(props) {
    const list = computed(() => ({ block: boot.blocks, popup: boot.popups, header: boot.headers, footer: boot.footers }[props.ctl.kind] || []));
    return { list };
  },
  template: `<div class="hb-docpick">
    <select class="hb-input" :value="modelValue || ''" @change="$emit('update:modelValue', Number($event.target.value) || '')">
      <option value="">Choose…</option><option v-for="d in list" :key="d.id" :value="d.id">{{ d.title }}</option></select>
    <a v-if="modelValue" class="hb-sub hb-open" :href="'/admin/builder/' + modelValue" target="_blank">Open it in a new tab</a>
  </div>`,
});

/* A global block, by id. */
export const BlockInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  components: { DocumentInput },
  setup(props) { return { c: computed(() => Object.assign({ kind: "block" }, props.ctl)) }; },
  template: `<DocumentInput :ctl="c" :modelValue="modelValue" @update:modelValue="$emit('update:modelValue', $event)"/>`,
});

export const PostInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  setup() { return { posts: (boot.previews && boot.previews.posts) || [] }; },
  template: `<select class="hb-input hb-select" :value="modelValue || ''" @change="$emit('update:modelValue', Number($event.target.value) || '')">
    <option value="">Choose a post…</option><option v-for="p in posts" :key="p.id" :value="p.id">{{ p.title }}</option></select>`,
});
