/* A marathon's schedule on its page: a tab for each day, a search over all of
   them, and links that open at one meeting. */
import { $, all } from "./dom.js";
import { startNow } from "./now.js";
import { peek } from "./peek.js";

let box, tabs, panels, find, kind;
const tabOf = el => tabs.find(t => t.getAttribute("aria-controls") === el.closest(".mx-daypanel")?.id);

function show(tab, focus) {
  tabs.forEach(t => {
    t.setAttribute("aria-selected", String(t === tab));
    t.tabIndex = t === tab ? 0 : -1;
  });
  panels.forEach(p => p.toggleAttribute("data-shut", p.id !== tab.getAttribute("aria-controls")));
  if (focus) tab.focus();
}

function openTarget() {
  const row = /^#m\d+$/.test(location.hash) && $(location.hash, box);
  if (!row) return;
  if (tabOf(row)) show(tabOf(row));
  row.scrollIntoView({ block: "center" });
}

/** Hide a day's rows that don't match, and count the ones that do. */
function filterDay(panel, words, wanted) {
  let here = 0;
  all(".mx-mt", panel).forEach(row => {
    const ok = words.every(w => row.dataset.find.includes(w)) && (!wanted || row.dataset.kind === wanted);
    row.hidden = !ok;
    if (ok) here += 1;
  });
  all(".mx-part", panel).forEach(part => { part.hidden = !$(".mx-mt:not([hidden])", part); });
  return here;
}
function countOn(tab, count) {
  $("[data-mx-count]", tab).textContent = `${count} meeting${count === 1 ? "" : "s"}`;
  tab.disabled = !count;
}

// Matches are counted on every day's tab; a day with none steps aside.
function filter() {
  const words = (find?.value || "").toLowerCase().split(/\s+/).filter(Boolean);
  let total = 0;
  panels.forEach(panel => {
    const here = filterDay(panel, words, kind?.value || "");
    total += here;
    if (tabOf(panel)) countOn(tabOf(panel), here);
  });
  $("[data-mx-none]", box).hidden = total > 0;
  const open = tabs.find(t => t.getAttribute("aria-selected") === "true");
  const next = open?.disabled && tabs.find(t => !t.disabled);
  if (next) show(next);
}

function start() {
  box = $("[data-mx-schedule]");
  tabs = all("[role=tab]", box);
  panels = all(".mx-daypanel", box);
  find = $("[data-mx-find]", box);
  kind = $("[data-mx-kind]", box);
  box.addEventListener("click", e => {
    const tab = e.target.closest("[role=tab]");
    if (tab) show(tab);
  });
  box.addEventListener("keydown", e => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (!step || !e.target.matches("[role=tab]")) return;
    show(tabs[(tabs.indexOf(e.target) + step + tabs.length) % tabs.length], true);
  });
  find?.addEventListener("input", filter);
  kind?.addEventListener("change", filter);
  peek(box);
}

// The other clock brings a new schedule: same day, same search.
addEventListener("mx:swap", () => {
  const day = tabs.find(t => t.getAttribute("aria-selected") === "true")?.id;
  const [words, wanted] = [find?.value, kind?.value];
  start();
  const tab = tabs.find(t => t.id === day);
  if (tab) show(tab);
  if (words) find.value = words;
  if (wanted) kind.value = wanted;
  if (words || wanted) filter();
});
addEventListener("hashchange", openTarget);
start();
openTarget();
startNow();
