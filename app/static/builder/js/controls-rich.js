/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* The rich text input: a small editor with its HTML a click away, and a
   bar for the link the caret stands in or the text about to be one. */
import { LinkChooser } from "./controls-link.js";
import { HbIcon, closeOnOutside, emit } from "./controls-base.js";
import { ToggleInput } from "./controls-basic.js";

const { computed, defineComponent, nextTick, ref, watch, onMounted } = window.Vue;

const BARE_EMAIL = /^[^\s@/:]+@[^\s@/:]+\.[a-z]{2,}$/i;
const BARE_DOMAIN = /^[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}([:/?#].*)?$/i;

/* An address as people type it, as a link needs it. */
export function linkAddress(raw) {
  const url = raw.trim();
  if (BARE_EMAIL.test(url)) return "mailto:" + url;
  return BARE_DOMAIN.test(url) ? "https://" + url : url;
}

function setNewTab(a, on) {
  if (on) {
    a.target = "_blank";
    a.rel = "noopener";
  } else {
    a.removeAttribute("target");
    a.removeAttribute("rel");
  }
}

/* The selection, when it is in `area`. */
function selectedIn(area) {
  const sel = document.getSelection();
  return sel.rangeCount && area && area.contains(sel.anchorNode) ? sel.getRangeAt(0) : null;
}

/* The link a selection stands in, or the first one it takes in. */
function linkAt(area, range) {
  if (!range) return null;
  const at = range.commonAncestorContainer;
  const around = (at.nodeType === 1 ? at : at.parentElement).closest("a[href]");
  if (around && area.contains(around)) return around;
  return range.collapsed ? null : [...area.querySelectorAll("a[href]")].find((a) => range.intersectsNode(a)) || null;
}

const addressText = (url) => url.replace(/^(https?:\/\/|mailto:)/, "");

/* Links the text of `range`; with no text, the address is the text. */
function insertLink(area, range, url) {
  area.focus();
  const sel = document.getSelection();
  if (range) { sel.removeAllRanges(); sel.addRange(range); }
  if (range && !range.collapsed) document.execCommand("createLink", false, url);
  else {
    const a = document.createElement("a");
    a.setAttribute("href", url);
    a.textContent = addressText(url);
    document.execCommand("insertHTML", false, a.outerHTML);
  }
  return linkAt(area, selectedIn(area));
}

/* The link in the bar: `link` is its values, or null. A new one has no
   element (`a`), only the text's `range`, until something is typed. */
function useLinks(area, save) {
  const link = ref(null);
  const address = ref(null);
  let [range, a] = [null, null];

  const edit = (el) => {
    a = el;
    link.value = { isNew: !el, url: el ? el.getAttribute("href") : "", newTab: !!el && el.target === "_blank" };
  };
  const close = () => { a = null; link.value = null; };
  /* The caret moved: the bar follows it. */
  const follow = () => {
    const el = linkAt(area.value, selectedIn(area.value));
    if (!el) close();
    else if (el !== a) edit(el);
  };
  const open = async () => {
    range = selectedIn(area.value);
    edit(linkAt(area.value, range));
    await nextTick();
    address.value.focus();
    address.value.select();
  };
  /* What is typed in the address shows at once; the first of it makes a
     new link. */
  const type = (raw) => {
    link.value.url = raw;
    const url = linkAddress(raw);
    if (!url) return;
    if (a) {
      if (a.textContent === addressText(a.getAttribute("href"))) a.textContent = addressText(url);
      a.setAttribute("href", url);
    } else {
      a = insertLink(area.value, range, url);
      if (!a) return;
      link.value.isNew = false;
      setNewTab(a, link.value.newTab);
      address.value.focus();
    }
    save();
  };
  const setTab = (on) => {
    link.value.newTab = on;
    if (a) { setNewTab(a, on); save(); }
  };
  const remove = () => { a.replaceWith(...a.childNodes); save(); close(); };
  // Undo and the HTML view draw the text anew.
  const check = () => { if (a && !a.isConnected) close(); };
  return { link, address, follow, open, close, type, setTab, remove, check };
}

export const RichInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  components: { HbIcon, LinkChooser, ToggleInput },
  setup(props, ctx) {
    const root = ref(null);
    const el = ref(null);
    const source = ref(false);
    const chooser = ref(false);
    const input = () => emit(ctx, el.value.innerHTML);
    const links = useLinks(el, input);
    const sync = () => {
      if (el.value && el.value.innerHTML !== (props.modelValue || "")) el.value.innerHTML = props.modelValue || "";
      links.check();
    };
    onMounted(sync);
    watch(() => props.modelValue, () => { if (document.activeElement !== el.value) sync(); });
    closeOnOutside(root, computed({ get: () => !!links.link.value, set: links.close }));
    watch(links.link, (on) => { if (!on) chooser.value = false; });
    const cmd = (c, v) => {
      el.value.focus();
      document.execCommand(c, false, v || null);
      input();
    };
    const toggleSource = () => { links.close(); source.value = !source.value; nextTick(sync); };
    const pick = (page) => { chooser.value = false; links.type(page.url); links.close(); };
    const { link, address, follow, open, close, type, setTab, remove } = links;
    const leave = () => { close(); el.value.focus(); };
    return { root, el, source, chooser, input, cmd, toggleSource, pick, link, address, follow, open, type, leave, setTab, remove };
  },
  template: `<div class="hb-rich" ref="root">
    <div class="hb-rich__bar">
      <select class="hb-rich__block" @change="cmd('formatBlock', $event.target.value); $event.target.value = ''">
        <option value="">Style</option><option value="p">Paragraph</option><option value="h2">Heading 2</option><option value="h3">Heading 3</option><option value="h4">Heading 4</option><option value="blockquote">Quote</option><option value="pre">Code</option></select>
      <button type="button" @mousedown.prevent="cmd('bold')" title="Bold"><b>B</b></button>
      <button type="button" @mousedown.prevent="cmd('italic')" title="Italic"><i>I</i></button>
      <button type="button" @mousedown.prevent="cmd('underline')" title="Underline"><u>U</u></button>
      <button type="button" :class="{ 'is-on': !!link }" :disabled="source" @mousedown.prevent @click="open" title="Link"><HbIcon name="link" :size="14"/></button>
      <button type="button" @mousedown.prevent="cmd('insertUnorderedList')" title="Bulleted list">•</button>
      <button type="button" @mousedown.prevent="cmd('insertOrderedList')" title="Numbered list">1.</button>
      <button type="button" @mousedown.prevent="cmd('removeFormat')" title="Clear formatting">⌫</button>
      <button type="button" :class="{ 'is-on': source }" @click="toggleSource" title="HTML">&lt;/&gt;</button>
    </div>
    <div v-if="link" class="hb-rich__link" @keydown.esc.stop="leave">
      <div class="hb-link__input">
        <input ref="address" class="hb-input" :value="link.url" placeholder="Paste or type an address" aria-label="Link address" spellcheck="false"
          @input="type($event.target.value)" @keydown.enter.prevent="leave">
        <button type="button" class="hb-link__act" title="Choose a page" :aria-expanded="chooser" @mousedown.prevent @click="chooser = !chooser"><HbIcon name="search" :size="14"/></button>
        <button v-if="!link.isNew" type="button" class="hb-link__act" title="Remove the link" @mousedown.prevent @click="remove"><HbIcon name="unlink" :size="14"/></button>
        <LinkChooser v-if="chooser" @pick="pick" @close="chooser = false"/>
      </div>
      <div class="hb-typo__row hb-typo__row--toggle"><span class="hb-sub">Open in new tab</span>
        <ToggleInput :ctl="{}" :modelValue="link.newTab" @update:modelValue="setTab"/></div>
    </div>
    <textarea v-if="source" class="hb-input hb-code" rows="8" :value="modelValue || ''" @input="$emit('update:modelValue', $event.target.value)"></textarea>
    <div v-else ref="el" class="hb-rich__area" contenteditable="true" @input="input" @keyup="follow" @mouseup="follow"></div>
  </div>`,
});
