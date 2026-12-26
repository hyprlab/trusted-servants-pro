/* A page the browser shows again as it was left, when the visitor goes back,
   on both websites. It is there at once, but the site may have moved on. It
   stays only when nothing on it can have changed; anything else loads it
   again. The server says which pages are the same with data-page-sign: on
   the Marathon website app/marathons/freshness.py, on the Fellowship website
   app/page_sign.py. */

// The line that marks the present on the calendar stands where it was drawn.
const DRAWN = ".mx-now, .mx-daygrid-now";
const MINUTE = 60000;
const minute = () => Math.floor(Date.now() / MINUTE);
const signOf = page => page.documentElement.dataset.pageSign;

/** What other pages change in this browser: the time zone, light or dark, the
    answer about cookies. */
function choices() {
  try { return `${document.cookie} ${localStorage.getItem("fe-theme")}`; } catch { return document.cookie; }
}

/** Whether the site still says what this page says. Offline it stays: there is
    nothing newer to show. */
async function isRight() {
  const headers = { "X-Requested-With": "part" }, { pageSeed } = document.documentElement.dataset;
  if (pageSeed) headers["X-Page-Seed"] = pageSeed; // the same random background
  let answer;
  try {
    answer = await fetch(location.href, { cache: "no-store", headers });
  } catch { return true; }
  if (!answer.ok || answer.redirected) return false;
  return signOf(new DOMParser().parseFromString(await answer.text(), "text/html")) === signOf(document);
}

/** `isOver(now)` says whether something on the page started or ended since. */
export function startBack(isOver = () => false) {
  // The answer to a form that was sent: loading it again would send it again.
  if (signOf(document) === undefined) return;
  const drawn = minute();
  let left = choices();
  // A page made again from the browser's copy doesn't know when it was drawn.
  const hasMoved = again => document.querySelector(DRAWN) && (again || minute() !== drawn);
  // Browsers may keep a page without a sign all the same.
  const mayBeRight = again => signOf(document) && left === choices() && !isOver(Date.now()) && !hasMoved(again);
  addEventListener("pagehide", () => { left = choices(); });
  addEventListener("pageshow", async e => {
    // Shown as it was left, or made again from the browser's copy of it.
    if (!e.persisted && performance.getEntriesByType("navigation")[0]?.type !== "back_forward") return;
    if (!mayBeRight(!e.persisted) || !await isRight()) location.reload();
  });
}

/** Leave the page as a new visit finds it: menus and dialogs closed, and
    nothing of what someone typed into a form. */
export function tidyOnLeave() {
  addEventListener("pagehide", () => {
    // A popup named in the address belongs to the address.
    if (!document.querySelector(".fe-popup.is-open") || !location.hash) {
      document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
    }
    document.getElementById("fe-header")?.classList.remove("fe-nav-open");
    for (const form of document.querySelectorAll("form[method=post]")) {
      form.reset();
      // What a checkbox shows or hides follows it.
      for (const box of form.querySelectorAll("[type=checkbox]")) box.dispatchEvent(new Event("change", { bubbles: true }));
    }
  });
}
