/* "Times in Eastern", and the list its Change button opens: a popover that
   points at the button, with a search over every time zone. The choice is kept
   in a cookie (head.js), and the server writes the times from it. */
import { $, all } from "./dom.js";

const GAP = 12; // from the button to the popover, its arrow in between
const EDGE = 12; // the popover stays this far from the window's sides
const CORNER = 20; // the arrow stays this far from the popover's corners

let pop, search, list, rows = [], opener, active;

function part(tag, name, text, attributes = {}) {
  const el = Object.assign(document.createElement(tag), { className: name, textContent: text });
  Object.entries(attributes).forEach(([key, value]) => el.setAttribute(key, value));
  return el;
}
const isOpen = () => Boolean(pop?.matches(":popover-open"));

/** Every zone as [address, name, where]: the common ones first, then by city. */
function zones(button) {
  const common = Object.fromEntries(JSON.parse(button.dataset.common)), now = button.dataset.mxZone;
  const named = zone => {
    const [city, ...above] = zone.replaceAll("_", " ").split("/").reverse();
    const known = common[zone];
    return [zone, known ?? city, known && known !== city ? city : above[0] ?? ""];
  };
  const rest = new Set([now, "UTC", ...(Intl.supportedValuesOf?.("timeZone") ?? [])]);
  Object.keys(common).forEach(zone => rest.delete(zone));
  return [...Object.keys(common).map(named), ...[...rest].map(named).sort((a, b) => a[1].localeCompare(b[1]))];
}

const formats = new Map();
/** A zone's clock. Hundreds take a moment to make, so they are kept. */
function format(zone) {
  if (!formats.has(zone)) formats.set(zone, new Intl.DateTimeFormat("en-US", { timeZone: zone, hour: "numeric", minute: "2-digit", timeZoneName: "long" }));
  return formats.get(zone);
}
/** The time in a zone, and the words that find it: "eastern", "est". */
function clock(zone) {
  try {
    const parts = format(zone).formatToParts();
    const name = parts.find(p => p.type === "timeZoneName").value;
    const short = name.split(" ").map(word => word[0]).join("");
    return [parts.filter(p => p.type !== "timeZoneName").map(p => p.value).join("").trim(), `${name} ${short} ${short.replace("DT", "ST")}`];
  } catch {
    return ["", ""]; // a zone the server knows and this browser doesn't
  }
}
function row([zone, name, where], n) {
  const [time, words] = clock(zone);
  const el = part("div", "", "", { role: "option", id: `mx-zone-${n}`, "aria-selected": String(zone === opener.dataset.mxZone) });
  el.append(part("b", "", name), part("small", "", where), part("time", "", time));
  el.dataset.zone = zone;
  el.words = `${zone.replaceAll("_", " ")} ${name} ${words}`.toLowerCase().split(/[\s/]+/);
  return el;
}

function mark(el) {
  active?.classList.remove("is-active");
  active = el;
  el?.classList.add("is-active");
  if (el) search.setAttribute("aria-activedescendant", el.id);
  else search.removeAttribute("aria-activedescendant");
}
/** Show the zones with a word that starts with each word asked for, those with
    the very word first. */
function find() {
  const asked = search.value.toLowerCase().split(/[\s/]+/).filter(Boolean);
  rows.forEach(el => { el.hidden = !asked.every(a => el.words.some(word => word.startsWith(a))); });
  const exact = el => asked.length > 0 && asked.every(a => el.words.includes(a));
  list.append(...rows.filter(exact), ...rows.filter(el => !exact(el)));
  const first = all("[data-zone]:not([hidden])", list)[0];
  $(".mx-zones-none", pop).hidden = Boolean(first);
  list.scrollTop = 0;
  mark(asked.length ? first : null);
}
function step(by) {
  const open = all("[data-zone]:not([hidden])", list);
  const at = open.indexOf(active);
  mark(open[at < 0 ? 0 : Math.max(0, Math.min(open.length - 1, at + by))]);
  active?.scrollIntoView({ block: "nearest" });
}

/** Under the button, or over it when there is more room above. */
function place() {
  const at = opener.getBoundingClientRect(), wide = document.documentElement.clientWidth;
  const need = pop.offsetHeight + GAP + EDGE;
  const below = innerHeight - at.bottom >= need || at.top < innerHeight - at.bottom;
  const middle = at.left + at.width / 2;
  const left = Math.max(EDGE, Math.min(middle - pop.offsetWidth / 2, wide - pop.offsetWidth - EDGE));
  pop.classList.toggle("is-below", below);
  pop.style.left = `${left + scrollX}px`;
  pop.style.top = `${scrollY + (below ? at.bottom + GAP : at.top - GAP - pop.offsetHeight)}px`;
  pop.style.setProperty("--tip", `${Math.max(CORNER, Math.min(middle - left, pop.offsetWidth - CORNER))}px`);
}

function pick(el) {
  const { zone } = el.dataset;
  const same = zone === opener.dataset.mxZone;
  close(true);
  if (same) return;
  window.mxSetZone(zone, true);
  location.reload();
}
function pressed(e) {
  const move = { ArrowDown: 1, ArrowUp: -1, PageDown: 7, PageUp: -7 }[e.key];
  if (move) step(move);
  else if (e.key === "Enter" && active) pick(active);
  else if (e.key === "Escape") close(true);
  else if (e.key === "Tab") return close(true); // and on from the button
  else return;
  e.preventDefault();
  e.stopPropagation();
}
function build() {
  pop = part("div", "mx-pop mx-zones", "", { popover: "manual", id: "mx-zones", role: "dialog", "aria-label": "Time zone", tabindex: "-1" });
  search = part("input", "", "", { type: "search", role: "combobox", placeholder: "City or time zone", "aria-label": "Find a time zone", "aria-controls": "mx-zone-list", "aria-expanded": "true", "aria-autocomplete": "list", autocomplete: "off", spellcheck: "false" });
  list = part("div", "mx-zones-list", "", { role: "listbox", id: "mx-zone-list", "aria-label": "Time zones" });
  pop.append(search, list, part("p", "mx-zones-none", "No time zone matches."));
  document.body.append(pop);
  search.addEventListener("input", find);
  pop.addEventListener("keydown", pressed);
  pop.addEventListener("focusout", e => { if (e.relatedTarget && e.relatedTarget !== opener && !pop.contains(e.relatedTarget)) close(); });
  list.addEventListener("click", e => { const el = e.target.closest("[data-zone]"); if (el) pick(el); });
}

function open(button) {
  if (!pop) build();
  opener = button;
  rows = zones(button).map(row);
  list.replaceChildren();
  search.value = "";
  find();
  pop.showPopover();
  place();
  button.setAttribute("aria-expanded", "true");
  const now = rows.find(el => el.dataset.zone === button.dataset.mxZone);
  mark(now);
  list.scrollTop = now.offsetTop - list.clientHeight / 2 + now.offsetHeight / 2;
  // A finger would get the keyboard over the list: there it opens when asked.
  (matchMedia("(pointer: coarse)").matches ? pop : search).focus({ preventScroll: true });
}
function close(back) {
  if (!isOpen()) return;
  pop.hidePopover();
  opener.setAttribute("aria-expanded", "false");
  if (back) opener.focus({ preventScroll: true });
}

export function startZones() {
  if (document.body.hasAttribute("data-hw-canvas")) return;
  document.addEventListener("click", e => {
    const button = e.target.closest("[data-mx-zone]");
    if (!button) return;
    if (isOpen()) close(true); else open(button);
  });
  // Ready by the time the mouse presses.
  document.addEventListener("pointerover", e => {
    const button = !formats.size && e.target.closest("[data-mx-zone]");
    if (button) zones(button).forEach(([zone]) => clock(zone));
  });
  document.addEventListener("pointerdown", e => {
    if (isOpen() && !pop.contains(e.target) && !e.target.closest("[data-mx-zone]")) close();
  });
  addEventListener("resize", () => { if (isOpen()) place(); });
  addEventListener("mx:swap", () => close());
}
