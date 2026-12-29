/* The meeting that is on: a ring that fills as it goes by, like the one in the
   site's mark, and the time left. When a meeting starts or ends, what the page
   says about it is fetched again. */
import { $, all } from "./dom.js";

// The ring is 24 ticks long. The style sheet turns the ticks and glides the
// solid part to --at, the ticks used up; it starts as a dot, 1.4 long.
const RING = 24;
const DOT = 1.4;
const circle = extra => `<svg viewBox="0 0 32 32"><circle cx="16" cy="16" r="12" fill="none" stroke-width="4.4" ${extra}/></svg>`;
const FACE = `<span class="mx-ring-ticks">${circle('pathLength="24" stroke-dasharray=".64 .36" stroke-dashoffset="-.18"')}</span>${circle('class="mx-ring-done"')}`;

const two = n => String(n).padStart(2, "0");
function clockOf(seconds) {
  const [h, m, s] = [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, seconds % 60];
  return h ? `${h}:${two(m)}:${two(s)}` : `${m}:${two(s)}`;
}

/** The hours a whole marathon has left, as times.py's `about`. */
const about = minutes => (minutes < 90 ? `${minutes} min` : `${Math.round(minutes / 60)} hr`);
/** The times a ring goes by: one for a meeting, and for a marathon each
    stretch it is on (timetable.py). Between them the ring rests. */
const spansOf = ring => ring.dataset.mxRing.split(",").map(span => span.split("/").map(t => new Date(t).getTime()));
const sum = (spans, length) => spans.reduce((all, [from, to]) => all + Math.max(0, length(from, to)), 0);

function turn(ring, now) {
  if (!ring.firstChild) {
    ring.innerHTML = FACE;
    if ("mxDay" in ring.dataset) ring.ariaHidden = "true"; else ring.setAttribute("role", "img");
    void ring.offsetWidth; // drawn empty first, so that it fills up
  }
  const spans = spansOf(ring), early = now < spans[0][0];
  ring.classList.toggle("is-early", early);
  ring.classList.toggle("is-resting", !spans.some(([from, to]) => from <= now && now < to));
  if (early) return;
  const whole = sum(spans, (from, to) => to - from), ahead = sum(spans, (from, to) => to - Math.max(from, now));
  const left = Math.round(ahead / 1000), gone = 1 - ahead / whole, says = $("[data-mx-left]", ring.parentElement);
  ring.style.setProperty("--at", Math.max(DOT, Math.floor(gone * RING + .001)));
  if ("mxDay" in ring.dataset) return;
  const minutes = Math.ceil(left / 60);
  if (says?.dataset.mxLeft === "about") says.textContent = about(minutes);
  else {
    ring.ariaLabel = `${minutes} minute${minutes === 1 ? "" : "s"} left`;
    if (says) says.textContent = `${clockOf(left)} left`;
  }
}

// ———— A meeting starts or ends ————
const startOf = row => new Date($("time", row).dateTime).getTime();
const endOf = row => new Date(row.dataset.ends).getTime();
const isOld = (row, now) => (row.matches(".is-now") ? endOf(row) : startOf(row)) <= now;
const isStale = (part, now) => {
  const [[from, to]] = spansOf($("[data-mx-ring]", part));
  return (part.matches(".is-now") ? to : from) <= now;
};
/** Whether a meeting on the page has started or ended by then. */
export function changed(now) {
  return all(":is(.mx-mt, .mx-row--meeting):is(.is-now, .is-next)").some(row => isOld(row, now)) || all(".mx-nowcard").some(part => isStale(part, now))
    || all("[data-mx-turns]").some(el => new Date(el.dataset.mxTurns) <= now);
}

/** A marathon's card or row: all but its pictures and its ring. */
function renewCard(card, page) {
  const next = $(`[data-mx-turns][data-of="${card.dataset.of}"].${card.classList[0]}`, page);
  if (!next) { // over, or further down the list than a new page goes
    card.removeAttribute("data-mx-turns");
    $(".mx-card-on", card)?.remove();
    return;
  }
  card.dataset.mxTurns = next.dataset.mxTurns;
  const parts = ".mx-card-body, .mx-card-face p, .mx-row-date, .mx-row-title", fresh = all(parts, next);
  all(parts, card).forEach((part, i) => part.replaceWith(fresh[i].cloneNode(true)));
}

function renew(page) {
  all("[data-mx-turns]").forEach(card => renewCard(card, page));
  const fresh = all("[data-mx-renew]", page);
  all("[data-mx-renew]").forEach(el => {
    const next = fresh.find(part => part.dataset.mxRenew === el.dataset.mxRenew);
    if (next) el.replaceWith(next.cloneNode(true));
    else (el.closest(".mx-livesec") ?? el).remove(); // nothing is on, and nothing soon
  });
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
const LATE = 300 + Math.random() * 2700;
let rest = 0;
async function keepUp(now) {
  if (now < rest || $(".hw-builder-canvas") || !changed(now - LATE)) return;
  rest = now + 10000; // the clock here may be ahead of the server's
  try {
    const answer = await fetch(location.href, { cache: "no-store", headers: { "X-Requested-With": "part" } });
    if (answer.ok) renew(new DOMParser().parseFromString(await answer.text(), "text/html"));
  } catch { /* offline: asked again soon */ }
}

function tick() {
  if (document.hidden) return;
  const now = Date.now();
  all("[data-mx-ring]").forEach(ring => turn(ring, now));
  all("[data-mx-ends]").forEach(el => {
    const left = Math.round((new Date(el.dataset.mxEnds) - now) / 1000);
    el.textContent = `${clockOf(Math.max(0, left))} left`;
  });
  keepUp(now);
}
/** On the second, so that the time left never skips one. */
function run() {
  tick();
  setTimeout(run, 1005 - Date.now() % 1000);
}

export function startNow() {
  run();
  for (const type of ["mx:swap", "mx:renew"]) addEventListener(type, tick);
  document.addEventListener("visibilitychange", tick);
  addEventListener("pageshow", tick); // back again, before it is drawn
}
