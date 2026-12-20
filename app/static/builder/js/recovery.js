/* Unsaved work is kept in this browser until it is saved, and offered back
   if the builder is closed or crashes before that. */
import { redrawAll } from "./canvas.js";
import { hooks, pushHistory, reindex, state } from "./store.js";

const { ref, watch } = window.Vue;

const KEY = "hw-builder-draft-" + state.doc.id;
const work = () => ({ tree: state.tree, look: state.look });

function forget() {
  try { localStorage.removeItem(KEY); } catch (_) { /* storage unavailable */ }
}

/* What this browser kept, if it was made from what is saved now and differs
   from it. Work kept before pages had their look in here has only a tree. */
function kept() {
  try {
    const d = JSON.parse(localStorage.getItem(KEY) || "null");
    if (d && d.basedOn === state.savedAt) {
      d.look = d.look || state.look;
      if (JSON.stringify({ tree: d.tree, look: d.look }) !== JSON.stringify(work())) return d;
    }
  } catch (_) { /* storage unavailable */ }
  forget();
  return null;
}

function keep() {
  if (!state.dirty) { forget(); return; }
  try {
    localStorage.setItem(KEY, JSON.stringify(Object.assign(work(), { basedOn: state.savedAt, time: Date.now() })));
  } catch (_) { /* full or unavailable */ }
}

export function useRecovery() {
  const recovered = ref(kept());
  let timer = null;
  watch(() => state.version, () => { clearTimeout(timer); timer = setTimeout(keep, 1500); });
  watch(() => state.dirty, (d) => { if (!d) forget(); });
  watch(() => state.savedAt, keep);
  const restoreDraft = () => {
    state.tree = recovered.value.tree;
    state.look = recovered.value.look;
    reindex();
    pushHistory("Restored unsaved changes");
    state.dirty = true;
    redrawAll();
    hooks.relook();
    recovered.value = null;
  };
  const dropDraft = () => { forget(); recovered.value = null; };
  return { recovered, restoreDraft, dropDraft };
}
