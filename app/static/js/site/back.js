/* A page the browser shows again as it was left, when the visitor goes back.
   It is there at once, but the site may have moved on. It stays only when
   nothing on it can have changed; anything else loads it again. */
import { $ } from "./dom.js";

// The line that marks the present on the calendar stands where it was drawn.
const DRAWN = ".mx-now, .mx-daygrid-now";
const MINUTE = 60000;
const minute = () => Math.floor(Date.now() / MINUTE);
const signOf = page => page.documentElement.dataset.mxSign;

/** What other pages change in this browser: the time zone, light or dark, the
    answer about cookies. */
function choices() {
  try { return `${document.cookie} ${localStorage.getItem("fe-theme")}`; } catch { return document.cookie; }
}

/** Whether the site still says what this page says. Offline it stays: there is
    nothing newer to show. */
async function isRight() {
  let answer;
  try {
    answer = await fetch(location.href, { cache: "no-store", headers: { "X-Requested-With": "part" } });
  } catch { return true; }
  if (!answer.ok || answer.redirected) return false;
  return signOf(new DOMParser().parseFromString(await answer.text(), "text/html")) === signOf(document);
}

/** `isOver(now)` says whether a meeting on the page started or ended since. */
export function startBack(isOver) {
  const drawn = minute();
  let left = choices();
  // A page made again from the browser's copy doesn't know when it was drawn.
  const hasMoved = again => $(DRAWN) && (again || minute() !== drawn);
  const mayBeRight = again => left === choices() && !isOver(Date.now()) && !hasMoved(again);
  addEventListener("pagehide", () => { left = choices(); });
  addEventListener("pageshow", async e => {
    // Shown as it was left, or made again from the browser's copy of it.
    if (!e.persisted && performance.getEntriesByType("navigation")[0]?.type !== "back_forward") return;
    if (!mayBeRight(!e.persisted) || !await isRight()) location.reload();
  });
}
