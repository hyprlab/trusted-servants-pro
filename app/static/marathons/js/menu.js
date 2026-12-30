/* The header's menu: the button that opens it on a small screen, the mega
   menus under its items, and where the utility bar starts on a phone. */
import { $, all } from "./dom.js";
import { startFinder } from "./finder.js";

const SMALL = matchMedia("(max-width: 1080px)");
const WAIT = 130; // ms the mouse may take from an item to its mega menu
let header, toggle, closing;

const itemOf = panel => $(`[data-mx-mega="${panel.dataset.mxMegaPanel}"]`, header);
const panelOf = item => $(`[data-mx-mega-panel="${item.dataset.mxMega}"]`, header);

/** Put a mega menu under its item, as far as it fits beside the page's edges. */
function place(item, panel) {
  const wrap = $(".mx-header-in", header).getBoundingClientRect(), at = item.getBoundingClientRect();
  const left = Math.min(at.left + at.width / 2 - panel.offsetWidth / 2, wrap.right - panel.offsetWidth);
  panel.style.setProperty("--mega-at", SMALL.matches ? "auto" : `${Math.max(wrap.left, left)}px`);
}
/** Open one mega menu, or with none close them all. */
function showMega(item) {
  clearTimeout(closing);
  if (item) place(item, panelOf(item));
  all("[data-mx-mega]", header).forEach(el => {
    el.setAttribute("aria-expanded", String(el === item));
    panelOf(el)?.classList.toggle("is-open", el === item);
  });
  header.classList.toggle("has-mega", Boolean(item));
}
function openNav(open) {
  header.classList.toggle("is-open", open);
  toggle?.setAttribute("aria-expanded", String(open));
  if (!open) showMega(null);
}

const mega = target => target.closest?.("[data-mx-mega]");
const isOpen = item => item.getAttribute("aria-expanded") === "true";
/** An item with an address of its own leads there with a mouse, which has
    opened its mega menu already. A finger or a key opens it. */
function clicked(e) {
  if (e.target.closest("[data-mx-nav]")) return openNav(!header.classList.contains("is-open"));
  if (e.target.closest("[data-mx-mega-back]")) return showMega(null);
  const item = mega(e.target);
  if (!item || (item.hasAttribute("href") && !SMALL.matches && e.pointerType === "mouse")) return;
  e.preventDefault();
  showMega(isOpen(item) && e.pointerType !== "mouse" ? null : item);
}
function pressed(e) {
  if (e.key === "Escape") {
    const open = $('[data-mx-mega][aria-expanded="true"]', header);
    if (open) { open.focus(); showMega(null); } else openNav(false);
  }
  const item = mega(e.target);
  if (item && !item.hasAttribute("href") && ["Enter", " "].includes(e.key)) {
    e.preventDefault();
    if (isOpen(item)) return showMega(null);
    showMega(item);
    setTimeout(() => $("a, input", panelOf(item))?.focus(), 60);
  }
}
function hovered(e) {
  if (SMALL.matches || e.pointerType !== "mouse" || header.classList.contains("is-finding")) return;
  const item = mega(e.target);
  if (item) showMega(item);
  else if (e.target.closest("[data-mx-mega-panel]")) clearTimeout(closing);
  else later();
}
function later() {
  clearTimeout(closing);
  closing = setTimeout(() => showMega(null), WAIT);
}
function startMegas() {
  header.addEventListener("pointerover", hovered);
  header.addEventListener("pointerleave", () => { if (!SMALL.matches) later(); });
  header.addEventListener("focusout", e => { if (e.relatedTarget && !header.contains(e.relatedTarget)) showMega(null); });
  document.addEventListener("pointerdown", e => { if (!header.contains(e.target)) showMega(null); });
  // The Header screen's preview holds one open.
  const held = $(`[data-mx-mega="${new URLSearchParams(location.search).get("__mm")}"]`, header);
  if (held) showMega(held);
}

/** On a phone the utility bar scrolls sideways, from the part chosen for it. */
function startUtilityBar() {
  const bar = $(".mx-util"), row = bar && $(".mx-util-in", bar);
  const first = bar?.dataset.mxUtilStart && $(`[data-mx-util="${bar.dataset.mxUtilStart}"]`, bar);
  if (first && row.scrollWidth > row.clientWidth) row.scrollLeft = first.offsetLeft - (row.clientWidth - first.offsetWidth) / 2;
}

export function startHeader() {
  startUtilityBar();
  header = $("[data-mx-header]");
  if (!header || document.body.hasAttribute("data-hw-canvas")) return;
  toggle = $("[data-mx-nav]", header);
  startFinder(header, () => openNav(false));
  header.addEventListener("click", clicked);
  document.addEventListener("keydown", pressed);
  addEventListener("pagehide", () => openNav(false)); // for when the visitor comes back
  if ($("[data-mx-mega]", header)) startMegas();
}
