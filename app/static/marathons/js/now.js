/* The meeting that is on: a ring that fills as it goes by, like the one
   in the site's mark. When a meeting starts or ends, what the page says
   about it is fetched again. */
import { $, all } from "./dom.js";

// The ring is 24 long. A tick is .64 of it, with half a gap on either side.
const RING = 24;
const EDGE = .18;
const CAP = .7; // a round end reaches this far past the line
const FACE = `<svg viewBox="0 0 32 32" aria-hidden="true"><g fill="none" stroke-width="4.4" transform="rotate(-90 16 16)">
  <circle class="mx-ring-left" cx="16" cy="16" r="12" pathLength="24"/><circle class="mx-ring-done" cx="16" cy="16" r="12" pathLength="24"/></g></svg><span class="mx-peek"><b></b></span>`;

/** Solid up to `at`, ticks from the next whole one on. */
function drawRing(dial, at) {
  const from = EDGE + CAP;
  const done = Math.max(0, at - EDGE - CAP - from);
  const first = Math.min(RING, Math.ceil(Math.max(at, 2 * from) - .1));
  const ticks = Array.from({ length: RING - first }, () => `${1 - 2 * EDGE} ${2 * EDGE}`);
  $(".mx-ring-done", dial).setAttribute("stroke-dasharray", `${done} ${RING}`);
  $(".mx-ring-done", dial).setAttribute("stroke-dashoffset", -from);
  $(".mx-ring-left", dial).setAttribute("stroke-dasharray", `0 ${first + EDGE} ${ticks.join(" ")} 0 ${RING}`);
}

function wordsFor(minutes) {
  if (minutes <= 1) return minutes === 1 ? "1 minute left" : "Ending now";
  if (minutes < 120) return `${minutes} minutes left`;
  const rest = minutes % 60;
  return `${Math.floor(minutes / 60)} hours${rest ? ` ${rest} min` : ""} left`;
}

function wake(dial) {
  dial.innerHTML = FACE;
  dial.setAttribute("role", "img");
  dial.tabIndex = 0;
  dial.addEventListener("pointerenter", () => place(dial));
  dial.addEventListener("focus", () => place(dial));
}

/** Its popover opens upward, unless the site's header is in the way, and stays
    clear of the window's edge. */
function place(dial) {
  const card = $(".mx-peek", dial);
  const box = dial.getBoundingClientRect();
  const head = $(".mx-header")?.getBoundingClientRect().bottom || 0;
  const over = box.left + (box.width + card.offsetWidth) / 2 + 10 - document.documentElement.clientWidth;
  card.classList.toggle("is-below", box.top - card.offsetHeight - 12 < head + 4);
  card.style.setProperty("--x", `calc(-50% - ${Math.max(0, over)}px)`);
  card.style.setProperty("--at", `calc(50% + ${Math.max(0, over)}px)`);
}

function turn(dial, now) {
  if (!dial.firstChild) wake(dial);
  const [from, to] = dial.dataset.mxRing.split("/").map(t => new Date(t).getTime());
  drawRing(dial, RING * Math.max(0, Math.min(1, (now - from) / (to - from))));
  const words = wordsFor(Math.max(0, Math.ceil((to - now) / 60000)));
  if (dial.ariaLabel === words) return;
  dial.ariaLabel = words;
  $(".mx-peek b", dial).textContent = words;
  place(dial);
}

// ———— A meeting starts or ends ————
const startOf = row => new Date($("time", row).dateTime).getTime();
const endOf = row => new Date(row.dataset.ends).getTime();
const isOld = (row, now) => (row.matches(".is-now") ? endOf(row) : startOf(row)) <= now;

function renew(page) {
  const fresh = all("[data-mx-renew]", page);
  all("[data-mx-renew]").forEach((el, i) => { if (fresh[i]) el.replaceWith(fresh[i]); });
  all(".mx-mt").forEach(row => {
    const next = page.getElementById(row.id);
    if (!next || next.className === row.className) return;
    next.hidden = row.hidden; // as the search left it
    row.replaceWith(next);
  });
  all(".mx-strip a").forEach(link => {
    const next = $(`.mx-strip a[href="${link.hash}"]`, page);
    if (next) link.className = next.className;
  });
  all(".mx-days [role=tab]").forEach(tab => {
    const next = page.getElementById(tab.id);
    if (!next) return;
    tab.className = next.className;
    tab.firstElementChild.textContent = next.firstElementChild.textContent;
  });
  dispatchEvent(new Event("mx:renew"));
}

// Everyone's page turns at the same minute, so each asks a little later.
const LATE = 500 + Math.random() * 3500;
let rest = 0;
async function keepUp(now) {
  if (now < rest || !all(".mx-mt.is-now, .mx-mt.is-next").some(row => isOld(row, now - LATE))) return;
  rest = now + 10000; // the clock here may be ahead of the server's
  try {
    const answer = await fetch(location.href, { cache: "no-store" });
    if (answer.ok) renew(new DOMParser().parseFromString(await answer.text(), "text/html"));
  } catch { /* offline: asked again soon */ }
}

function tick() {
  if (document.hidden) return;
  const now = Date.now();
  all("[data-mx-ring]").forEach(dial => turn(dial, now));
  keepUp(now);
}

export function startNow() {
  tick();
  setInterval(tick, 1000);
  for (const type of ["mx:swap", "mx:renew"]) addEventListener(type, tick);
  document.addEventListener("visibilitychange", tick);
}
