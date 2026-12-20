/* TS Pro: the builder opens in a frame over a page's or popup's edit
   screen, whose form saves the content with the page's other settings
   (drafts, publishing and History as before). The edit screen gives the
   frame `window.tspBuilderHost` (static/js/page_builder_host.js); this
   module is the builder's side of it. Opened on its own (no edit screen
   around it), the builder still works but can't save. */
import { api as server, boot, state, toast } from "./store.js";
import { lookFields } from "./page-look.js";

const { reactive, watch } = window.Vue;

function hostApi() {
  try { return window.parent !== window ? window.parent.tspBuilderHost || null : null; } catch (_) { return null; }
}

export const host = reactive({
  connected: !!hostApi(),
  dirty: false,      // the edit screen has unsaved changes (its save bar shows)
  saving: null,      // "draft" | "publish" while one runs
  message: "",
  hasDraft: false,
  published: true,
});

export const urls = (boot.tspro && boot.tspro.urls) || {};

let pushTimer = null;
// What the edit screen's form holds: at first, what both started from.
const sent = { tree: JSON.stringify(state.tree), look: JSON.stringify(state.look) };

/* The content and the page's look, to the edit screen's form, a moment
   after each change. */
export function pushContent(now = false) {
  const api = hostApi();
  if (!api) return;
  clearTimeout(pushTimer);
  const send = () => {
    const tree = JSON.stringify(state.tree);
    const look = JSON.stringify(state.look);
    if (tree !== sent.tree) api.setContent(tree);
    if (look !== sent.look) api.setPage(lookFields());
    Object.assign(sent, { tree, look });
  };
  if (now) send();
  else pushTimer = setTimeout(send, 250);
}

export function saveVia(action) {
  const api = hostApi();
  if (!api) { toast("Open the builder from the page's edit screen to save.", true); return; }
  pushContent(true);
  host.saving = action;
  api.save(action);
}

export function publishDraft() {
  const api = hostApi();
  if (api && api.publishDraft) { host.saving = "publish"; api.publishDraft(); }
}

export function exitBuilder() {
  const api = hostApi();
  if (state.dirty) pushContent(true);
  if (api) api.exit();
  else window.close();
}

export function openPreview() {
  const api = hostApi();
  if (state.dirty) pushContent(true);
  if (api && api.preview) api.preview();
}

/* The save just made is what later unsaved work starts from (recovery.js).
   Until this is known, or if asking fails, that work counts as made from
   the save before, and isn't offered back. */
async function noteSaved() {
  try { state.savedAt = (await server("GET", urls.saved)).updated_at; } catch (_) { /* as above */ }
}

/* The edit screen's save state, as its yellow bar shows it. */
export function attachHost() {
  const api = hostApi();
  if (!api) return;
  api.onStatus((s) => {
    const wasSaving = host.saving;
    host.dirty = !!s.dirty;
    host.message = s.message || "";
    host.hasDraft = !!s.hasDraft;
    host.published = s.published !== false;
    if (wasSaving && !s.dirty && !s.saving) {
      host.saving = null;
      state.dirty = false;
      noteSaved();
      toast(wasSaving === "draft" ? "Draft saved" : (boot.document && boot.document.kind !== "page" && boot.document.kind !== "popup") ? "Saved" : "Published");
    } else if (wasSaving && s.failed) {
      host.saving = null;
      toast("The save failed. Try again.", true);
    }
  });
  watch(() => state.version, () => { if (state.dirty) pushContent(); });
  // The edit screen opens it at an element (a click in its preview) or at
  // the page's settings.
  window.addEventListener("message", (e) => {
    if (e.source !== window.parent || !e.data || e.data.type !== "tsp-builder-show") return;
    if (e.data.panel === "page" && state.look) { state.panel = "page"; return; }
    state.selectedId = e.data.select || null;
    if (state.selectedId) state.panel = "props";
  });
}
