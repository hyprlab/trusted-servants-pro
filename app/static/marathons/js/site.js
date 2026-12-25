/* The Marathon website's pages: the header, copying, time zones, filters that
   change the results in place, the calendar's guide and the schedule. Every
   page also works without it. */
import { $, all, say } from "./dom.js";
import { startGrow } from "./grow.js";
import { morph } from "./morph.js";
import { startNow } from "./now.js";
import { startSegments } from "./segments.js";

// ———— Header ————
const header = $("[data-mx-header]");
const toggle = $("[data-mx-nav]");
function openNav(open) {
  header.classList.toggle("is-open", open);
  toggle.setAttribute("aria-expanded", String(open));
}
if (header) {
  toggle.addEventListener("click", () => openNav(!header.classList.contains("is-open")));
  document.addEventListener("keydown", e => { if (e.key === "Escape") openNav(false); });
}

// ———— Copying and the message that says so ————
// Clipboard access needs https; an install on plain http copies the old way.
function copyOld(text) {
  const area = document.createElement("textarea");
  area.value = text;
  area.style.cssText = "position:fixed;opacity:0";
  document.body.append(area);
  area.select();
  const ok = document.execCommand("copy");
  area.remove();
  if (!ok) throw new Error("copy refused");
}
async function copy(text) {
  try {
    if (navigator.clipboard) await navigator.clipboard.writeText(text);
    else copyOld(text);
    say("Copied");
  } catch {
    window.prompt("Copy this:", text);
  }
}

function changeTheme() {
  const root = document.documentElement;
  const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
  root.setAttribute("data-theme", next);
  try { localStorage.setItem("fe-theme", next); } catch { /* not kept, still changed */ }
  dispatchEvent(new Event("mx:theme"));
}

document.addEventListener("click", e => {
  const copier = e.target.closest("[data-mx-copy]");
  if (copier) copy(copier.dataset.mxCopy);
  if (e.target.closest("[data-mx-theme]")) changeTheme();
  const share = e.target.closest("[data-mx-share]");
  if (share) navigator.share({ title: share.dataset.title, url: share.dataset.mxShare }).catch(() => {});
  all("details.mx-menu[open]").forEach(d => { if (!d.contains(e.target)) d.open = false; });
});
function offerShare(root) {
  if (navigator.share) all("[data-mx-share]", root).forEach(b => { b.hidden = false; });
}
offerShare(document);
startSegments(document);

// ———— Time zone ————
function fillZones(select) {
  if (select.options.length > 1 || !Intl.supportedValuesOf) return;
  const current = select.value;
  Intl.supportedValuesOf("timeZone").forEach(z => {
    if (z !== current) select.append(new Option(z.replaceAll("_", " "), z));
  });
}
for (const type of ["pointerdown", "focusin"]) {
  document.addEventListener(type, e => { if (e.target.matches?.("[data-mx-zone]")) fillZones(e.target); });
}
document.addEventListener("change", e => {
  if (!e.target.matches("[data-mx-zone]")) return;
  window.mxSetZone(e.target.value, true);
  location.reload();
});

// ———— Filters: the results change without leaving the page ————
let asked = 0;
let shown = location.pathname + location.search;
const LESS = matchMedia("(prefers-reduced-motion: reduce)");
/** Put the new results in. The filter bar stays, and moves to its new state. */
function renew(area, fresh) {
  const control = document.activeElement?.closest(".mx-seg")?.getAttribute("aria-label");
  const [bar, next] = [area, fresh].map(el => $(":scope > [data-mx-filters]", el));
  if (bar && next) { morph(bar, next); next.remove(); }
  all(":scope > *", area).forEach(el => { if (el !== bar) el.remove(); });
  const results = [...fresh.children];
  area.append(...results);
  area.classList.remove("is-loading");
  if (bar && !LESS.matches) results.forEach(el => el.animate({ opacity: [.35, 1] }, { duration: 380, easing: "ease-out" }));
  if (control) $(`.mx-seg[aria-label="${control}"] :is(input:checked, [aria-current])`, area)?.focus({ preventScroll: true });
  startSegments(area);
  startGuide(area);
  settle(area);
  dispatchEvent(new Event("mx:swap"));
}
/** What new marathons on the page need. */
function settle(area) {
  shown = location.pathname + location.search;
  offerShare(area);
  countdown();
}
startGrow(settle);
/** `how` the address changes: "push", "replace", or "" when it already has. */
async function swap(url, how) {
  const area = $("[data-mx-swap]");
  const mine = ++asked;
  area.classList.add("is-loading");
  try {
    const page = await (await fetch(url, { headers: { "X-Requested-With": "fetch" } })).text();
    if (mine !== asked) return;
    const fresh = $("[data-mx-swap]", new DOMParser().parseFromString(page, "text/html"));
    if (!fresh) throw new Error("no results in the answer");
    if (how) history[`${how}State`]({ mx: 1 }, "", url);
    shown = location.pathname + location.search;
    renew(area, fresh);
  } catch {
    location.assign(url);
  }
}
function formUrl(form) {
  const data = new URLSearchParams();
  const dated = form.elements.when?.value === "dates";
  new FormData(form).forEach((v, k) => {
    const idle = (k === "when" && v === "upcoming") || (!dated && ["from", "to"].includes(k));
    if (String(v).trim() && !idle) data.append(k, v);
  });
  return form.getAttribute("action") + (data.size ? "?" + data : "");
}

function openFilters(form, open) {
  form.classList.toggle("is-open", open);
  $("[data-mx-more]", form).setAttribute("aria-expanded", String(open));
}
document.addEventListener("click", e => {
  const button = e.target.closest("[data-mx-more]");
  if (button) openFilters(button.form, !button.form.classList.contains("is-open"));
});
document.addEventListener("keydown", e => {
  const form = e.key === "Escape" && e.target.closest?.("[data-mx-filters].is-open");
  if (!form || e.target.closest("select, [name=q]")) return; // theirs to handle
  openFilters(form, false);
  $("[data-mx-more]", form).focus();
});
let typing;
/** Show what the form asks for: here, or on the page that has the results. */
function ask(form, how) {
  clearTimeout(typing);
  if ($("[data-mx-swap]")) swap(formUrl(form), how);
  else location.assign(formUrl(form));
}
document.addEventListener("submit", e => {
  if (!e.target.matches("[data-mx-filters]")) return;
  e.preventDefault();
  ask(e.target, "push");
});
document.addEventListener("change", e => {
  const form = e.target.closest("[data-mx-filters]");
  if (form && e.target.name !== "q") ask(form, "push");
});
if ($("[data-mx-swap]")) {
  document.addEventListener("input", e => {
    const form = e.target.name === "q" && e.target.closest("[data-mx-filters]");
    if (!form) return;
    clearTimeout(typing);
    typing = setTimeout(ask, 320, form, "replace");
  });
  document.addEventListener("click", e => {
    const a = e.target.closest("[data-mx-swap] a[href]");
    if (!a || e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey || a.pathname !== location.pathname || a.getAttribute("href").startsWith("#")) return;
    e.preventDefault();
    swap(a.href, "push");
  });
  // Following a link to one meeting is a "popstate" too, on the same page.
  addEventListener("popstate", () => { if (location.pathname + location.search !== shown) swap(location.href, ""); });
}

// ———— The day guide opens at the present, or at its first meeting ————
function startGuide(root) {
  all(".mx-guide--day", root).forEach(guide => {
    const inner = guide.firstElementChild;
    const name = parseFloat(getComputedStyle(guide).getPropertyValue("--name")) || 0;
    const lefts = all(".mx-slot", guide).map(s => parseFloat(s.style.left));
    const at = guide.dataset.now ? Number(guide.dataset.now) : Math.min(...lefts, 100);
    if (at < 100) guide.scrollLeft = (inner.scrollWidth - name) * at / 100 - 90;
  });
}
startGuide(document);

// ———— The hero's movement: its theme's own script, only where there is one ————
function startHeroes() {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  all("[data-mx-motion]:not([data-mx-moving])").forEach(async hero => {
    hero.dataset.mxMoving = "";
    (await import(hero.dataset.mxMotion)).default(hero);
  });
}
startHeroes();
// The page builder draws the hero again after every change.
if (document.body.hasAttribute("data-hw-canvas")) {
  new MutationObserver(startHeroes).observe(document.body, { childList: true, subtree: true });
}

// "in 25 min" beside the next meeting's time.
function countdown() {
  all("[data-mx-until]").forEach(el => {
    const minutes = Math.round((new Date(el.dateTime) - Date.now()) / 60000);
    el.dataset.text ??= el.textContent;
    if (minutes === 0) el.textContent = `${el.dataset.text}, starting now`;
    else if (minutes > 0 && minutes < 90) el.textContent = `${el.dataset.text}, in ${minutes} min`;
  });
}
countdown();
setInterval(countdown, 30000);
startNow();
addEventListener("mx:renew", countdown);
