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

function turn(ring, now) {
  if (!ring.firstChild) {
    ring.innerHTML = FACE;
    ring.setAttribute("role", "img");
    void ring.offsetWidth; // drawn empty first, so that it fills up
  }
  const [from, to] = ring.dataset.mxRing.split("/").map(t => new Date(t).getTime());
  const gone = Math.max(0, Math.min(1, (now - from) / (to - from)));
  ring.style.setProperty("--at", Math.max(DOT, Math.floor(gone * RING + .001)));
  const left = Math.max(0, Math.round((to - now) / 1000));
  const minutes = Math.ceil(left / 60);
  ring.ariaLabel = `${minutes} minute${minutes === 1 ? "" : "s"} left`;
  $("[data-mx-left]", ring.parentElement).textContent = `${clockOf(left)} left`;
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
  all("[data-mx-ring]").forEach(ring => turn(ring, now));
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
}
