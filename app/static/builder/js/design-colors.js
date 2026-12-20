/* The site's design colors (Web Frontend > Design) as a popover: every
   color with its swatch, name and hex, under the groups the Design screen
   has. TsSwatch (controls-tspro.js) and the dark-mode color of ColorInput
   (controls-color.js) open it. */
import { boot } from "./store.js";
import { HbIcon, closeOnOutside } from "./controls-base.js";

const { defineComponent, computed, ref, watch, nextTick, onBeforeUnmount } = window.Vue;

/* Each {id: "token:<key>", name, group, value}. */
export const TOKENS = ((boot.tspro || {}).color_tokens || []).filter((t) => t && t.id);

const EDGE = 8;

/* Beside the button, over the canvas, where the whole list fits; on a
   narrow screen, below it or as high as the window. */
function place(pop, button) {
  const r = button.getBoundingClientRect();
  const beside = window.innerWidth - r.right - 2 * EDGE >= pop.offsetWidth;
  const below = window.innerHeight - r.bottom - 2 * EDGE;
  const lowest = window.innerHeight - pop.offsetHeight - EDGE;
  const left = beside ? r.right + EDGE : Math.min(r.left, window.innerWidth - pop.offsetWidth - EDGE);
  const top = beside || below < pop.offsetHeight ? Math.min(r.top, lowest) : r.bottom + EDGE;
  pop.style.left = Math.max(EDGE, left) + "px";
  pop.style.top = Math.max(EDGE, top) + "px";
}

export const DesignColors = defineComponent({
  name: "DesignColors",
  components: { HbIcon },
  props: { current: { type: String, default: "" }, label: { type: String, default: "Design colors" } },
  emits: ["pick"],
  setup(props, ctx) {
    const root = ref(null), button = ref(null), pop = ref(null), search = ref(null);
    const open = ref(false);
    const query = ref("");
    closeOnOutside(root, open);
    const groups = computed(() => {
      const q = query.value.trim().toLowerCase();
      const out = new Map();
      for (const t of TOKENS) {
        if (q && !`${t.group} ${t.name} ${t.value}`.toLowerCase().includes(q)) continue;
        if (!out.has(t.group)) out.set(t.group, []);
        out.get(t.group).push(t);
      }
      return [...out];
    });
    const follow = (e) => {
      if (pop.value && !(e.target instanceof Node && pop.value.contains(e.target))) place(pop.value, button.value);
    };
    const unfollow = () => {
      document.removeEventListener("scroll", follow, true);
      window.removeEventListener("resize", follow);
    };
    watch(open, async (on) => {
      if (!on) return unfollow();
      query.value = "";
      await nextTick();
      if (!pop.value) return;
      pop.value.showPopover(); // the top layer: the panel doesn't cut it off
      place(pop.value, button.value);
      search.value.focus({ preventScroll: true });
      document.addEventListener("scroll", follow, true);
      window.addEventListener("resize", follow);
    });
    onBeforeUnmount(unfollow);
    const close = () => { open.value = false; button.value.focus({ preventScroll: true }); };
    const pick = (t) => { ctx.emit("pick", t); close(); };
    return { root, button, pop, search, open, query, groups, close, pick, TOKENS };
  },
  template: `<div v-if="TOKENS.length" class="hb-design" ref="root">
    <button type="button" class="btn btn--xs hb-design__btn" ref="button" :class="{ 'is-on': current }" :aria-expanded="open" aria-haspopup="dialog"
      :aria-label="label" :title="label" @click="open = !open"><HbIcon name="palette" :size="15"/>Design</button>
    <div v-if="open" ref="pop" popover="manual" class="hb-pop hb-design__pop" role="dialog" :aria-label="label" @keydown.esc.stop="close">
      <label class="hb-searchbox"><HbIcon name="search" :size="15"/><input ref="search" v-model="query" placeholder="Search design colors" aria-label="Search design colors"></label>
      <div class="hb-design__list">
        <template v-for="[group, colors] in groups" :key="group">
          <div class="hb-pop__label">{{ group }}</div>
          <div class="hb-design__group">
            <button v-for="t in colors" :key="t.id" type="button" class="hb-design__color" :class="{ 'is-on': t.id === current }" :aria-pressed="t.id === current" @click="pick(t)">
              <i class="hb-swatch" :style="{ '--sw': t.value || 'transparent' }"></i>
              <span>{{ t.name }}<small>{{ t.value || 'Not set' }}</small></span></button>
          </div>
        </template>
        <p v-if="!groups.length" class="hb-sub">No design color matches.</p>
      </div>
    </div>
  </div>`,
});
