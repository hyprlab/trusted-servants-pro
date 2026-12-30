// SPDX-License-Identifier: AGPL-3.0-or-later
// The search box above the Settings sections: results as you type, in the
// place of the section list, and the way to the setting that is picked.
const shared = window.tspAdmin.settingsSearch;
const modal = document.getElementById("settings-modal");
const input = modal.querySelector("[data-settings-search]");
const clear = modal.querySelector("[data-settings-search-clear]");
const sections = modal.querySelector(".settings-tabs");
const results = modal.querySelector("[data-settings-results]");
const list = results.querySelector("[role=listbox]");
const none = results.querySelector("[data-settings-none]");
const status = modal.querySelector("[data-settings-search-status]");
const everywhere = results.querySelector("[data-open-search]");

const MOST = 25;
let entries = [];
let hits = [];
let current = -1;

// ———— the way to a setting ————

const calm = window.matchMedia("(prefers-reduced-motion: reduce)");

function scrollTo(scroller, el, smooth) {
  const box = scroller.getBoundingClientRect(), at = el.getBoundingClientRect();
  const top = scroller === scroller.ownerDocument.scrollingElement ? 0 : box.top;
  const spare = scroller.clientHeight - at.height;
  scroller.scrollTo({
    top: scroller.scrollTop + at.top - top - (spare > 40 ? Math.min(spare / 2, 120) : 20),
    behavior: smooth && !calm.matches ? "smooth" : "auto",
  });
}

// One at a time, whether in the dialog or in a section's frame.
let found = null;
let fading = 0;
function mark(el) {
  if (found) found.classList.remove("settings-found");
  found = el;
  void el.offsetWidth; // so the same one can be marked twice in a row
  el.classList.add("settings-found");
  clearTimeout(fading);
  fading = setTimeout(() => el.classList.remove("settings-found"), 2400);
}

// A setting that is hidden for now (the relay's fields while mail goes out
// by SMTP) is shown by its card.
function shown(el) {
  return el.getClientRects().length ? el : el.closest(".data-card") || el.closest(".settings-pane");
}

function revealIn(pane, entry, smooth) {
  const target = shown(entry.el);
  scrollTo(pane, target, smooth);
  mark(target);
  const control = target === entry.el && !target.matches(".data-card")
    && (target.matches("a, button") ? target : target.querySelector("input:not([type=hidden]), select, textarea"));
  // Not on a touch screen, where it would bring up the keyboard.
  if (control && window.matchMedia("(pointer: fine)").matches) control.focus({ preventScroll: true });
}

// The frame loads when its section is first opened.
function revealInFrame(frame, selector) {
  const show = () => {
    const doc = frame.contentDocument, el = doc && doc.querySelector(selector);
    if (!el) return false;
    scrollTo(doc.scrollingElement, el, false);
    mark(el);
    return true;
  };
  const doc = frame.contentDocument;
  const ready = doc && doc.readyState === "complete" && doc.URL !== "about:blank";
  if (!ready || !show()) frame.addEventListener("load", show, { once: true });
}

function reveal(entry) {
  if (!entry.tab.dataset.tab) { entry.tab.click(); return; }
  const wasOpen = entry.tab.classList.contains("active");
  entry.tab.click();
  const pane = modal.querySelector(".settings-pane.active");
  if (entry.inFrame) revealInFrame(pane.querySelector("iframe"), entry.inFrame);
  else if (entry.el) revealIn(pane, entry, wasOpen);
  else pane.scrollTop = 0;
}

function pick(i) {
  const hit = hits[i];
  if (!hit) return;
  select(i);
  if (!hit.entry.href) { reveal(hit.entry); return; }
  // A screen of the website: a page of its own. Changes not saved yet
  // stay here, and it opens beside them.
  const unsaved = !document.getElementById("settings-save-bar").hidden;
  if (unsaved) window.open(hit.entry.href, "_blank", "noopener");
  else window.location.assign(hit.entry.href);
}

// ———— the results ————

function select(i) {
  current = i;
  Array.from(list.children).forEach((row, n) => {
    row.classList.toggle("is-current", n === i);
    row.setAttribute("aria-selected", n === i ? "true" : "false");
  });
  const row = list.children[i];
  if (row) input.setAttribute("aria-activedescendant", row.id);
  else input.removeAttribute("aria-activedescendant");
  if (row && row.offsetTop < results.scrollTop) results.scrollTop = row.offsetTop - 8;
  else if (row) results.scrollTop = Math.max(results.scrollTop, row.offsetTop + row.offsetHeight + 8 - results.clientHeight);
}

// The title, with the start of each word that was searched for marked.
function markedTitle(title, words) {
  const span = document.createElement("span");
  span.className = "settings-hit-title";
  title.match(/[\p{L}\p{N}]+[^\p{L}\p{N}]*|[^\p{L}\p{N}]+/gu).forEach(part => {
    const word = words.find(w => part.toLowerCase().startsWith(w));
    if (!word) { span.append(part); return; }
    const m = document.createElement("mark");
    m.textContent = part.slice(0, word.length);
    span.append(m, part.slice(word.length));
  });
  return span;
}

function resultRow({ entry }, i, words) {
  const row = document.createElement("div");
  row.className = "settings-hit";
  row.id = "settings-hit-" + i;
  row.setAttribute("role", "option");
  const text = document.createElement("span");
  text.className = "settings-hit-text";
  text.append(markedTitle(entry.title, words));
  const path = [entry.isSection ? "" : entry.label, entry.context].filter(Boolean).join(" › ");
  if (path) {
    const where = document.createElement("span");
    where.className = "settings-hit-path";
    where.textContent = path;
    text.append(where);
  }
  const icon = document.createElement("span");
  icon.className = "settings-tab-icon";
  icon.setAttribute("aria-hidden", "true");
  icon.append((entry.icon.matches("svg") ? entry.icon : entry.icon.querySelector("svg")).cloneNode(true));
  row.append(icon, text);
  return row;
}

function show(query) {
  const answer = shared.search(query, entries);
  hits = answer.hits.slice(0, MOST);
  const words = answer.terms.flatMap(t => t.typed).sort((a, b) => b.length - a.length);
  list.replaceChildren(...hits.map((hit, i) => resultRow(hit, i, words)));
  none.hidden = hits.length > 0;
  none.textContent = "No settings match “" + query + "”.";
  status.textContent = hits.length ? hits.length + (hits.length === 1 ? " result" : " results") : none.textContent;
  results.scrollTop = 0;
  select(hits.length ? 0 : -1);
}

function update() {
  const query = input.value.trim();
  clear.hidden = !input.value;
  sections.hidden = !!query;
  results.hidden = !query;
  input.setAttribute("aria-expanded", query ? "true" : "false");
  if (query) show(query);
  else { hits = []; select(-1); status.textContent = ""; }
}

function reset() {
  if (!input.value) return;
  input.value = "";
  update();
}

// ———— the box ————

const KEYS = {
  ArrowDown: () => select(Math.min(current + 1, hits.length - 1)),
  ArrowUp: () => select(Math.max(current - 1, 0)),
  Enter: () => pick(current),
  Escape: reset,
};

// Read again each time, so what a save or a module changed is known.
input.addEventListener("focus", () => { entries = shared.readEntries(modal); });
input.addEventListener("input", update);
input.addEventListener("keydown", e => {
  if (e.isComposing || !input.value || !KEYS[e.key]) return;
  e.preventDefault();
  e.stopPropagation(); // Escape empties the box before it closes Settings
  KEYS[e.key]();
});
clear.addEventListener("click", () => { reset(); input.focus(); });
list.addEventListener("click", e => {
  const row = e.target.closest(".settings-hit");
  if (row) pick(Array.from(list.children).indexOf(row));
});
// On to the search of everything, with the same words. That dialog opens
// on the last search it kept.
everywhere.addEventListener("click", () => {
  document.getElementById("search-input").value = "";
  try { sessionStorage.setItem("tsp.search.q", input.value.trim()); } catch (err) {}
  window.tspAdmin.closeModal(modal);
});
new MutationObserver(() => { if (!modal.classList.contains("open")) reset(); })
  .observe(modal, { attributes: true, attributeFilter: ["class"] });
