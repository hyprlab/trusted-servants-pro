/* The "query" control: Breakdance's WP Query control on Hyprweb's posts,
   pages and collections' entries. Its value is the shape Breakdance saves
   ({active: "custom", custom: {...}}); builder/loop_query.py runs it. No value
   means the archive's own items on an archive, else the latest posts.
   WordPress's Text and Array (PHP) modes have no counterpart here. */
import { boot } from "./store.js";

const { defineComponent, computed, ref } = window.Vue;

const isObj = (v) => v !== null && typeof v === "object" && !Array.isArray(v);

export function defaultCustom() {
  return {
    source: "post_types", postTypes: ["post"], postsPerPage: 8, totalPosts: null, offset: null,
    conditions: [[]], metaQuery: undefined, orderBy: "date", orderField: "", order: "DESC", date: "all",
    beforeDate: null, afterDate: null, ignoreCurrentPost: false, ignoreStickyPosts: false,
    includeByTaxonomies: [], includeByAuthor: false,
  };
}

const ORDER_BY = [["date", "Date"], ["modified", "Last modified date"], ["title", "Title"], ["menu_order", "Menu order"],
  ["rand", "Random"], ["field", "Collection field"]];
const DATES = [["all", "All"], ["-1 day", "Past day"], ["-1 week", "Past week"], ["-1 month", "Past Month"],
  ["-3 months", "Past Three month"], ["-1 year", "Past Year"], ["custom", "Custom"]];
const COMPARES = ["=", "!=", ">", ">=", "<", "<=", "LIKE", "NOT LIKE", "IN", "NOT IN", "BETWEEN", "NOT BETWEEN", "EXISTS",
  "NOT EXISTS"];
const META_TYPES = ["CHAR", "NUMERIC", "DECIMAL", "DATE", "DATETIME"];

/* The conditions a query can hold (Breakdance's query_builder conditions). */
const RULES = [
  { slug: "post-dropdown-post", label: "Post", operands: ["is", "is not"], values: "posts" },
  { slug: "post-dropdown-page", label: "Page", operands: ["is", "is not"], values: "pages" },
  { slug: "post-dropdown-entry", label: "Entry", operands: ["is", "is not"], values: "entries" },
  { slug: "has-taxonomy", label: "Has Taxonomy", operands: ["is one of", "is none of", "is all of"], values: "tags" },
  { slug: "post-author", label: "Author", operands: ["is", "is not"], values: "authors" },
  { slug: "featured-image", label: "Featured Image", operands: ["is"], values: "set" },
  { slug: "featured", label: "Featured", operands: ["is"], values: "yesno" },
  { slug: "post-date", label: "Post Date", operands: ["is after", "is before"], values: "date" },
  { slug: "post-modified-date", label: "Post Modified Date", operands: ["is after", "is before"], values: "date" },
];

export const QueryInput = defineComponent({
  props: ["ctl", "modelValue"], emits: ["update:modelValue"],
  setup(props, ctx) {
    const open = ref(false);
    const value = computed(() => (isObj(props.modelValue) ? props.modelValue : null));
    const c = computed(() => Object.assign(defaultCustom(), (value.value && isObj(value.value.custom)) ? value.value.custom : {}));
    const put = (patch) => ctx.emit("update:modelValue", { active: "custom", custom: Object.assign({}, c.value, patch) });
    const num = (v) => (v === "" || v === null || v === undefined ? null : Number(v));
    const clear = () => { ctx.emit("update:modelValue", ""); open.value = false; };

    const postTypes = computed(() => [
      { value: "post", label: "Posts" }, { value: "page", label: "Pages" },
      ...(boot.collections || []).map((col) => ({ value: `collection:${col.id}`, label: col.name })),
    ]);
    const hasType = (t) => (c.value.postTypes || []).includes(t);
    const toggleType = (t, on) => {
      const list = (c.value.postTypes || []).filter((x) => x !== t);
      if (on) list.push(t);
      put({ postTypes: list.length ? list : ["post"] });
    };
    const hasCollection = computed(() => (c.value.postTypes || []).some((t) => String(t).startsWith("collection:")));
    const taxes = computed(() => c.value.includeByTaxonomies || []);
    const toggleTax = (t, on) => put({ includeByTaxonomies: on ? [...new Set([...taxes.value, t])] : taxes.value.filter((x) => x !== t) });

    // Conditions: the first group, all must hold.
    const conds = computed(() => (Array.isArray(c.value.conditions) && Array.isArray(c.value.conditions[0]) ? c.value.conditions[0] : []));
    const putConds = (list) => put({ conditions: [list] });
    const ruleOf = (r) => RULES.find((x) => x.slug === r.ruleSlug) || RULES[0];
    const addCond = () => putConds([...conds.value, { ruleSlug: "has-taxonomy", operand: "is one of", value: [] }]);
    const delCond = (i) => { const l = conds.value.slice(); l.splice(i, 1); putConds(l); };
    const updCond = (i, k, x) => {
      const l = conds.value.map((r) => Object.assign({}, r));
      l[i][k] = x;
      if (k === "ruleSlug") {
        const rule = ruleOf(l[i]);
        l[i].operand = rule.operands[0];
        l[i].value = ["set", "yesno", "date"].includes(rule.values) ? (rule.values === "set" ? "set" : rule.values === "yesno" ? "yes" : "") : [];
      }
      putConds(l);
    };
    const choices = (kind) => {
      if (kind === "posts") return ((boot.previews && boot.previews.posts) || []).map((p) => ({ id: p.id, label: p.title }));
      if (kind === "entries") return ((boot.previews && boot.previews.entries) || []).map((e) => ({ id: e.id, label: `${e.collection}: ${e.title}` }));
      if (kind === "pages") return (boot.pages || []).map((p) => ({ id: p.id, label: p.title || p.name }));
      if (kind === "tags") return (boot.tags || []).map((t) => ({ id: t.id, label: t.name }));
      if (kind === "authors") return (boot.authors || []).map((a) => ({ id: a.id, label: a.name }));
      return [];
    };
    const ids = (v) => (Array.isArray(v) ? v.map((x) => (isObj(x) ? Number(x.value) : Number(x))) : []);
    const toggleId = (i, id, on) => {
      const cur = ids(conds.value[i].value).filter((x) => x !== id);
      updCond(i, "value", on ? [...cur, id] : cur);
    };

    // Meta query: entries' fields.
    const mq = computed(() => (isObj(c.value.metaQuery) ? c.value.metaQuery : { relation: "AND", metaQueries: [] }));
    const putMq = (next) => put({ metaQuery: next.metaQueries.length ? next : undefined });
    const addMeta = () => putMq({ relation: mq.value.relation || "AND", metaQueries: [...(mq.value.metaQueries || []), { key: "", value: "", compare: "=", type: "CHAR" }] });
    const delMeta = (i) => { const l = (mq.value.metaQueries || []).slice(); l.splice(i, 1); putMq({ relation: mq.value.relation, metaQueries: l }); };
    const updMeta = (i, k, x) => {
      const l = (mq.value.metaQueries || []).map((q) => Object.assign({}, q));
      l[i][k] = x;
      putMq({ relation: mq.value.relation, metaQueries: l });
    };
    const showMetaValue = (q) => q.compare !== "EXISTS" && q.compare !== "NOT EXISTS";

    const summary = computed(() => {
      if (!value.value) return "Default: the archive's own posts on an archive, else the latest 8 posts.";
      const x = c.value;
      if (x.source === "related") return `Related · ${x.postsPerPage ?? 3} posts`;
      const names = (x.postTypes || []).map((t) => (postTypes.value.find((p) => p.value === t) || { label: t }).label);
      const order = (ORDER_BY.find((o) => o[0] === x.orderBy) || ORDER_BY[0])[1];
      return `${names.join(", ")} · ${x.postsPerPage === -1 ? "all" : (x.postsPerPage ?? 8)} per page · ${order}, ${x.order === "ASC" ? "ascending" : "descending"}`;
    });

    return { open, value, c, put, num, clear, postTypes, hasType, toggleType, hasCollection, taxes, toggleTax, conds, RULES,
      ruleOf, addCond, delCond, updCond, choices, ids, toggleId, mq, putMq, addMeta, delMeta, updMeta, showMetaValue,
      ORDER_BY, DATES, COMPARES, META_TYPES, summary };
  },
  template: `<div class="hb-conds hb-query">
    <p class="hb-help">{{ summary }}</p>
    <div class="hb-row">
      <button type="button" class="btn btn--xs" @click="open = !open">{{ open ? 'Close' : 'Edit Query' }}</button>
      <button v-if="value" type="button" class="btn btn--xs" @click="clear">Use the default</button>
    </div>
    <div v-if="open" class="hb-conds">
      <div class="hb-cond">
        <span class="hb-sub">Source</span>
        <select class="hb-input" :value="c.source" @change="put({ source: $event.target.value })">
          <option value="post_types">Post Types</option><option value="related">Related</option></select>
        <template v-if="c.source === 'post_types'">
          <span class="hb-sub">Include</span>
          <div class="hb-picklist"><label v-for="t in postTypes" :key="t.value" class="hb-check"><input type="checkbox" :checked="hasType(t.value)" @change="toggleType(t.value, $event.target.checked)"> {{ t.label }}</label></div>
        </template>
        <template v-else>
          <span class="hb-sub">Include by</span>
          <label class="hb-check"><input type="checkbox" :checked="taxes.includes('tags')" @change="toggleTax('tags', $event.target.checked)"> Tags</label>
          <label class="hb-check"><input type="checkbox" :checked="!!c.includeByAuthor" @change="put({ includeByAuthor: $event.target.checked })"> Author</label>
          <p class="hb-help">Posts sharing the shown post's tags or author; entries of the same collection.</p>
        </template>
      </div>
      <div class="hb-cond">
        <span class="hb-sub">Amount</span>
        <div class="hb-grid2">
          <label class="hb-sub">Posts per page<input class="hb-input" type="number" min="-1" :value="c.postsPerPage ?? ''" @input="put({ postsPerPage: num($event.target.value) })"></label>
          <label class="hb-sub">Total posts<input class="hb-input" type="number" min="0" :value="c.totalPosts ?? ''" @input="put({ totalPosts: num($event.target.value) })"></label>
          <label v-if="c.source === 'post_types' && c.postsPerPage !== -1" class="hb-sub">Offset<input class="hb-input" type="number" min="0" :value="c.offset ?? ''" @input="put({ offset: num($event.target.value) })"></label>
        </div>
        <p v-if="c.totalPosts && c.totalPosts < (c.postsPerPage || 0)" class="hb-help">Total posts can't be smaller than Posts Per Page.</p>
      </div>
      <div v-if="c.source === 'post_types'" class="hb-cond">
        <span class="hb-sub">Conditions</span>
        <div v-for="(r, i) in conds" :key="i" class="hb-cond">
          <div class="hb-row">
            <select class="hb-input" :value="r.ruleSlug" @change="updCond(i, 'ruleSlug', $event.target.value)"><option v-for="x in RULES" :key="x.slug" :value="x.slug">{{ x.label }}</option></select>
            <button type="button" class="hb-mini" @click="delCond(i)" aria-label="Remove">✕</button>
          </div>
          <select class="hb-input" :value="r.operand" @change="updCond(i, 'operand', $event.target.value)"><option v-for="o in ruleOf(r).operands" :key="o" :value="o">{{ o }}</option></select>
          <select v-if="ruleOf(r).values === 'set'" class="hb-input" :value="r.value" @change="updCond(i, 'value', $event.target.value)"><option value="set">set</option><option value="not set">not set</option></select>
          <select v-else-if="ruleOf(r).values === 'yesno'" class="hb-input" :value="r.value" @change="updCond(i, 'value', $event.target.value)"><option value="yes">yes</option><option value="no">no</option></select>
          <input v-else-if="ruleOf(r).values === 'date'" class="hb-input" type="date" :value="r.value || ''" @input="updCond(i, 'value', $event.target.value)">
          <div v-else class="hb-picklist">
            <p v-if="!choices(ruleOf(r).values).length" class="hb-help">Nothing to choose from yet.</p>
            <label v-for="o in choices(ruleOf(r).values)" :key="o.id" class="hb-check"><input type="checkbox" :checked="ids(r.value).includes(o.id)" @change="toggleId(i, o.id, $event.target.checked)"> {{ o.label }}</label>
          </div>
        </div>
        <button type="button" class="btn btn--xs" @click="addCond">Add a condition</button>
      </div>
      <div v-if="hasCollection" class="hb-cond">
        <span class="hb-sub">Meta Query</span>
        <p class="hb-help">Entries whose fields match, by field key.</p>
        <select v-if="(mq.metaQueries || []).length > 1" class="hb-input" :value="mq.relation" @change="putMq({ relation: $event.target.value, metaQueries: mq.metaQueries })"><option value="AND">All match (AND)</option><option value="OR">Any matches (OR)</option></select>
        <div v-for="(q, i) in (mq.metaQueries || [])" :key="i" class="hb-cond">
          <div class="hb-row">
            <input class="hb-input" :value="q.key" placeholder="Field key" @change="updMeta(i, 'key', $event.target.value.trim())">
            <button type="button" class="hb-mini" @click="delMeta(i)" aria-label="Remove">✕</button>
          </div>
          <div class="hb-grid2">
            <select class="hb-input" :value="q.compare" @change="updMeta(i, 'compare', $event.target.value)"><option v-for="o in COMPARES" :key="o" :value="o">{{ o }}</option></select>
            <select class="hb-input" :value="q.type" @change="updMeta(i, 'type', $event.target.value)"><option v-for="o in META_TYPES" :key="o" :value="o">{{ o }}</option></select>
          </div>
          <input v-if="showMetaValue(q)" class="hb-input" :value="Array.isArray(q.value) ? q.value.join(', ') : q.value" placeholder="Value (a, b for lists)" @change="updMeta(i, 'value', $event.target.value)">
        </div>
        <button type="button" class="btn btn--xs" @click="addMeta">Add a clause</button>
      </div>
      <div class="hb-cond">
        <span class="hb-sub">Order</span>
        <div class="hb-grid2">
          <select class="hb-input" :value="c.orderBy" @change="put({ orderBy: $event.target.value })"><option v-for="o in ORDER_BY" :key="o[0]" :value="o[0]">{{ o[1] }}</option></select>
          <select class="hb-input" :value="c.order" @change="put({ order: $event.target.value })"><option value="DESC">Descending</option><option value="ASC">Ascending</option></select>
        </div>
        <input v-if="c.orderBy === 'field'" class="hb-input" :value="c.orderField || ''" placeholder="Field key" @change="put({ orderField: $event.target.value.trim() })">
        <span class="hb-sub">Date</span>
        <select class="hb-input" :value="c.date" @change="put({ date: $event.target.value })"><option v-for="o in DATES" :key="o[0]" :value="o[0]">{{ o[1] }}</option></select>
        <div v-if="c.date === 'custom'" class="hb-grid2">
          <label class="hb-sub">Before Date<input class="hb-input" type="date" :value="c.beforeDate || ''" @input="put({ beforeDate: $event.target.value || null })"></label>
          <label class="hb-sub">After Date<input class="hb-input" type="date" :value="c.afterDate || ''" @input="put({ afterDate: $event.target.value || null })"></label>
        </div>
        <template v-if="c.source === 'post_types'">
          <label class="hb-check"><input type="checkbox" :checked="!!c.ignoreCurrentPost" @change="put({ ignoreCurrentPost: $event.target.checked })"> Ignore current post</label>
          <label v-if="hasType('post')" class="hb-check" title="Featured posts come first unless this is on."><input type="checkbox" :checked="!!c.ignoreStickyPosts" @change="put({ ignoreStickyPosts: $event.target.checked })"> Ignore sticky posts</label>
        </template>
      </div>
    </div>
  </div>`,
});
