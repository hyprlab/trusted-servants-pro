/* The header's search. Its button opens a field toward the left, and what it
   finds shows under it as you type (templates/marathons/_found.html). Enter
   leads to the list of marathons, or to the row chosen with the arrow keys. */
import { $, all } from "./dom.js";

const WAIT = 150; // ms without a letter before it looks
const GAP = 16; // from the logo to the open field
const LEAST = 300; // px of room for the field, or the logo makes way for it
const OVER = 400; // px it takes then
let header, form, input, button, found, says;
let typing, asked, active;

const isOpen = () => form.classList.contains("is-open");

function mark(row) {
  active?.setAttribute("aria-selected", "false");
  active = row;
  row?.setAttribute("aria-selected", "true");
  if (row) input.setAttribute("aria-activedescendant", row.id);
  else input.removeAttribute("aria-activedescendant");
}
/** One row up or down; past either end is the field itself. */
function step(by) {
  const rows = [null, ...all('[role="option"]', found)];
  mark(rows.at((rows.indexOf(active ?? null) + by) % rows.length));
  active?.scrollIntoView({ block: "nearest" });
}

/** Show what was found, or with nothing put the list away. */
function show(results) {
  mark(null);
  found.replaceChildren(...(results ? [results] : []));
  found.hidden = !results;
  found.scrollTop = 0;
  const rows = all('[role="option"]', found);
  rows.forEach((row, n) => { row.id = `mx-found-${n}`; });
  input.setAttribute("aria-expanded", String(rows.length > 0));
  const count = all(".mx-found:not(.mx-found--all)", found).length;
  says.textContent = !results ? "" : count ? `${count} result${count === 1 ? "" : "s"}` : $(".mx-found-none", found).textContent;
}
function stop() {
  clearTimeout(typing);
  asked?.abort();
}
async function look() {
  stop();
  const words = input.value.trim();
  if (!words) return show(null);
  asked = new AbortController();
  try {
    const url = `${form.dataset.mxFinder}?q=${encodeURIComponent(words)}`;
    const page = await (await fetch(url, { signal: asked.signal })).text();
    show($("[data-mx-found]", new DOMParser().parseFromString(page, "text/html")));
  } catch (e) {
    if (e.name !== "AbortError") show(null); // Enter still leads to the list
  }
}

/** How wide the field gets before it reaches the logo. */
function measure() {
  const at = button.getBoundingClientRect(), logo = $("[data-mx-logo]", header)?.getBoundingClientRect();
  const room = !logo ? OVER : (logo.left > at.left ? logo.left - at.left : at.right - logo.right) - GAP;
  header.classList.toggle("is-tight", room < LEAST);
  form.style.setProperty("--room", `${room < LEAST ? OVER : room}px`);
}
function toggle(open) {
  if (open) measure();
  form.classList.toggle("is-open", open);
  header.classList.toggle("is-finding", open);
  button.setAttribute("aria-expanded", String(open));
  button.ariaLabel = open ? "Close search" : "Search";
  if (open) return input.focus({ preventScroll: true });
  stop();
  input.value = "";
  show(null);
}
function pressed(e) {
  if (!isOpen()) return;
  const move = { ArrowDown: 1, ArrowUp: -1 }[e.key];
  if (move && e.target === input) step(move);
  else if (e.key === "Escape") { toggle(false); button.focus(); } else return;
  e.preventDefault();
  e.stopPropagation();
}

/** `closeMenu` puts the small screen's menu and the mega menus away. */
export function startFinder(within, closeMenu) {
  header = within;
  form = $("[data-mx-finder]", header);
  if (!form) return;
  [input, button, found, says] = ["input", "button", ".mx-finder-found", '[role="status"]'].map(part => $(part, form));
  button.type = "button";
  button.setAttribute("aria-expanded", "false");
  Object.entries({ role: "combobox", "aria-autocomplete": "list", "aria-controls": "mx-found", "aria-expanded": "false" })
    .forEach(([name, value]) => input.setAttribute(name, value));
  button.addEventListener("click", () => { closeMenu(); toggle(!isOpen()); });
  input.addEventListener("input", () => { clearTimeout(typing); typing = setTimeout(look, WAIT); });
  form.addEventListener("keydown", pressed);
  form.addEventListener("submit", e => {
    if (active || !input.value.trim()) e.preventDefault();
    active?.click();
  });
  form.addEventListener("focusout", e => { if (isOpen() && e.relatedTarget && !form.contains(e.relatedTarget)) toggle(false); });
  document.addEventListener("pointerdown", e => { if (isOpen() && !form.contains(e.target)) toggle(false); });
  addEventListener("resize", () => { if (isOpen()) measure(); });
  addEventListener("pagehide", () => toggle(false)); // for when the visitor comes back
}
