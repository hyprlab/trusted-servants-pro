/* The Marathon website's pages: the header, copying, time zones, filters that
   change the results in place, the calendar's guide and the schedule. Every
   page also works without it. */
import { $, all, say } from "./dom.js";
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
/** Put the new results in, and keep what the visitor was doing. */
function renew(area, fresh) {
  const at = document.activeElement;
  const typing = at?.name === "q" ? at.value : null;
  const control = at?.closest(".mx-seg")?.getAttribute("aria-label");
  const chips = $(".mx-chips", area)?.scrollLeft || 0;
  area.replaceChildren(...fresh.childNodes);
  area.classList.remove("is-loading");
  const row = $(".mx-chips", area);
  if (row) row.scrollLeft = chips;
  if (typing !== null) { const q = $("[name=q]", area); q.focus(); q.value = typing; }
  if (control) $(`.mx-seg[aria-label="${control}"] :is(input:checked, [aria-current])`, area)?.focus({ preventScroll: true });
  startSegments(area);
  startGuide(area);
  offerShare(area);
  countdown();
  dispatchEvent(new Event("mx:swap"));
}
async function swap(url, push) {
  const area = $("[data-mx-swap]");
  const mine = ++asked;
  area.classList.add("is-loading");
  try {
    const page = await (await fetch(url, { headers: { "X-Requested-With": "fetch" } })).text();
    if (mine !== asked) return;
    const fresh = $("[data-mx-swap]", new DOMParser().parseFromString(page, "text/html"));
    if (!fresh) throw new Error("no results in the answer");
    if (push) history.pushState({ mx: 1 }, "", url);
    shown = location.pathname + location.search;
    renew(area, fresh);
  } catch {
    location.assign(url);
  }
}
function formUrl(form) {
  const data = new URLSearchParams();
  new FormData(form).forEach((v, k) => { if (String(v).trim()) data.append(k, v); });
  return form.getAttribute("action") + (data.size ? "?" + data : "");
}
if ($("[data-mx-swap]")) {
  document.addEventListener("submit", e => {
    if (!e.target.matches("[data-mx-filters]")) return;
    e.preventDefault();
    swap(formUrl(e.target), true);
  });
  document.addEventListener("change", e => {
    const form = e.target.closest("[data-mx-filters]");
    if (form && e.target.name !== "q") swap(formUrl(form), true);
  });
  document.addEventListener("click", e => {
    const a = e.target.closest("[data-mx-swap] a[href]");
    if (!a || e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey || a.pathname !== location.pathname || a.getAttribute("href").startsWith("#")) return;
    e.preventDefault();
    swap(a.href, true);
  });
  // Following a link to one meeting is a "popstate" too, on the same page.
  addEventListener("popstate", () => { if (location.pathname + location.search !== shown) swap(location.href, false); });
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
