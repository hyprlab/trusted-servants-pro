/* The live meeting in the bar above the Fellowship website's header. The
   server says who is live and for how many seconds that holds, so the bar asks
   again when a meeting opens or ends, and every 30 seconds for changes made in
   TS Pro admin. */
const bar = document.querySelector("[data-ub-live]");
const center = bar.querySelector(".fe-utility-bar-center");
const { ubLive: address, ubBg = "", ubFg = "" } = bar.dataset;
const hasStatic = bar.dataset.ubStatic === "1";
const EVERY = 30000;
// Everyone's bar turns at the same minute, so each asks a little later.
const LATE = 300 + Math.random() * 1700;

const [visit] = performance.getEntriesByType("navigation");

let over = 0, timer;
/** What the bar says holds for this many seconds. They count from when the
    server was asked, not from its answer: on a slow connection the bar may
    then ask too early, and once more, but never says a thing too long. */
function holdFor(seconds, asked) {
  over = asked + seconds * 1000;
  clearTimeout(timer);
  timer = setTimeout(ask, over - Date.now() + LATE);
}

const make = (tag, className, text = "") => Object.assign(document.createElement(tag), { className, textContent: text });
function badge({ name, join_url: href }) {
  const box = make("div", "fe-utility-live"), pulse = make("span", "fe-utility-live-pulse");
  pulse.setAttribute("aria-hidden", "true");
  box.append(pulse, make("span", "fe-utility-live-label", "LIVE:"), make("span", "fe-utility-live-name", name));
  if (href) box.append(Object.assign(make("a", "fe-utility-live-cta", "Join Zoom Meeting"), { href, target: "_blank", rel: "noopener" }));
  return box;
}

const words = live => live.live ? [live.name, live.join_url ?? ""].join("\n") : "";
const written = selector => center.querySelector(selector);
let said = words({
  live: bar.classList.contains("is-live"),
  name: written(".fe-utility-live-name")?.textContent,
  join_url: written(".fe-utility-live-cta")?.getAttribute("href"),
});
function show(live) {
  if (words(live) === said) return;
  const isNew = live.live && !said;
  said = words(live);
  center.replaceChildren(...live.live ? [badge(live)] : []);
  bar.classList.toggle("is-live", live.live);
  // The bar's own colors, but for the live ones of the style sheet.
  bar.style.background = live.live ? "" : ubBg;
  bar.style.color = live.live ? "" : ubFg;
  // A bar that is there only for the live meeting goes away without one.
  bar.hidden = !live.live && !hasStatic;
  bar.dispatchEvent(new CustomEvent("fe:live", { detail: { isNew } }));
}

async function ask() {
  const asked = Date.now();
  try {
    const answer = await fetch(address, { headers: { Accept: "application/json" } });
    if (!answer.ok) return;
    const live = await answer.json();
    show(live);
    if ("turn" in live) holdFor(live.turn, asked);
  } catch { /* offline: the next time */ }
}

/** Back on the page: never show a meeting that may be over, not even until
    the answer is there. */
function comeBack({ persisted }) {
  const isOldCopy = !persisted && visit?.type === "back_forward" && !visit.transferSize;
  if (!persisted && !isOldCopy) return;
  if (isOldCopy || Date.now() >= over) show({ live: false });
  ask();
}

holdFor(Number(bar.dataset.ubTurn), performance.timeOrigin + (visit?.requestStart ?? 0));
setInterval(ask, EVERY);
document.addEventListener("visibilitychange", () => document.hidden || ask());
addEventListener("pageshow", comeBack);
