/* The parts of the marathon editor, without loading the page again: following
   a tab, and saving. The server sends its whole page, as it does without this;
   what is marked data-part is taken from it (templates/marathons/account/tab.html). */
import { $, all, say } from "./dom.js";
import { offer, saving } from "./savebar.js";
import { mayLeave, unsaved } from "./unsaved.js";

const LOST = "That didn't reach the site. Check your connection and try again. Your changes are still here.";
const part = (name, page = document) => $(`[data-part="${name}"]`, page);
const current = () => $("[aria-current]", part("tabs"));

let started = () => {};
let asked = 0;
let sending = false;
let shown = location.href;

/** `start` is called with each part that is brought in. */
export function onPart(start) { started = start; }

async function read(url, options) {
  const reply = await fetch(url, options);
  return { ok: reply.ok, url: reply.url, page: new DOMParser().parseFromString(await reply.text(), "text/html") };
}
function busy(on) {
  const body = part("body");
  body.inert = on;
  body.classList.toggle("is-loading", on);
}

// ———— Putting the new page in ————
/** The tabs stay, so the shape behind the chosen one slides on. */
function renewTabs(page) {
  const links = all("a", part("tabs")), next = all("a", part("tabs", page));
  links.forEach((link, i) => {
    link.className = next[i].className;
    if (link.innerHTML !== next[i].innerHTML) link.innerHTML = next[i].innerHTML;
    mark(link, next[i].getAttribute("aria-current"));
  });
}
function mark(link, how) {
  if (how) link.setAttribute("aria-current", how); else link.removeAttribute("aria-current");
}
const sameAs = (a, b) => (a.dataset.same ? a.dataset.same === b.dataset.same : a.outerHTML === b.outerHTML);
function renew(page) {
  for (const find of [...["top", "head", "state", "body"].map(name => root => part(name, root)), root => $(".topbar > h1", root)]) {
    const [now, next] = [find(document), find(page)];
    if (now && next && (now === part("body") || !sameAs(now, next))) now.replaceWith(document.importNode(next, true));
  }
  renewTabs(page);
  $("[data-editor]").style.cssText = $("[data-editor]", page).style.cssText;
  document.title = page.title;
}

/** What the site has to say: in TS Pro admin and after a save, for a moment. */
function tell(page, stay) {
  const notes = all("[data-part=said] > *", page), bad = notes.some(note => note.matches(".ac-bad"));
  all(".flashes .flash:not([role])", page).forEach(note => say(note.textContent, note.matches(".flash-danger")));
  if (!part("said")) return;
  if (stay && !bad) { part("said").replaceChildren(); notes.forEach(note => say(note.textContent)); } else part("said").replaceChildren(...notes);
  if (bad) toTop();
}
function toTop() {
  const first = part("head") ?? $("[data-editor]");
  if (first.getBoundingClientRect().top < 0 || part("said")?.childElementCount) (part("said")?.firstElementChild ?? first).scrollIntoView({ block: "start", behavior: "instant" });
}
/** Where the keyboard was is gone with the old part. */
function refocus(stay) {
  if (document.activeElement !== document.body) return;
  const save = stay && $(".ac-save button:last-child");
  (save?.offsetParent ? save : current()).focus({ preventScroll: true });
}
function show({ page, url, ok }, how) {
  const stay = ok && new URL(url).pathname === new URL(shown).pathname;
  renew(page);
  unsaved.in = ok ? null : $("form[data-guard]", part("body"));
  if (how && url !== location.href) history.pushState(null, "", url);
  shown = location.href;
  started(part("body"));
  window.tspRunPageSetups?.();
  dispatchEvent(new Event("mx:swap"));
  if (!stay) toTop();
  tell(page, stay);
  refocus(stay);
}

// ———— Following a tab, and Back ————
function leave(url) {
  unsaved.in = null;
  location.assign(url);
}
/** `how` is "push", or "" when the address has changed already. */
export async function visit(url, how = "push") {
  const mine = ++asked;
  all("a", part("tabs")).forEach(link => mark(link, link.href === url && "page"));
  busy(true);
  try {
    const answer = await read(url);
    if (mine !== asked) return;
    if (answer.ok && part("body", answer.page)) show(answer, how); else leave(url);
  } catch {
    if (mine === asked) leave(url);
  }
}
const opensHere = e => !(e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey);
document.addEventListener("click", async e => {
  const link = e.target.closest("[data-part=tabs] a, [data-part=body] a[data-tab]");
  if (!link || !opensHere(e)) return;
  e.preventDefault();
  if (!sending && link.href !== current().href && await mayLeave()) visit(link.href);
});
addEventListener("popstate", async () => {
  if (!part("body") || location.pathname === new URL(shown).pathname) return;
  if (await mayLeave()) visit(location.href, ""); else history.pushState(null, "", shown);
});

// ———— Saving ————
function sent(form, button) {
  const data = new FormData(form, button);
  return { method: "POST", body: form.enctype === "multipart/form-data" ? data : new URLSearchParams(data) };
}
/** Nothing was stored, and the page is as it was. */
function lost(form, problem) {
  busy(false);
  if (unsaved.in) offer(unsaved.in);
  if ($("[data-says]", form)) form.reset();
  say(problem, true);
}
async function send(form, button) {
  const says = $("[data-says]", form), said = says?.textContent, options = sent(form, button);
  sending = true;
  asked += 1;
  busy(true);
  if (unsaved.in === form) saving();
  if (says && !button) says.textContent = "Uploading";
  let problem = LOST;
  try {
    const answer = await read(form.getAttribute("action") ?? location.href, options);
    if (part("body", answer.page)) { show(answer, "push"); problem = ""; }
    else if (answer.ok) { leave(answer.url); return; }
    else problem = "The site couldn't save that. Try again.";
  } catch { /* said below */ }
  sending = false;
  if (!problem) return;
  if (says) says.textContent = said;
  lost(form, problem);
}
document.addEventListener("submit", async e => {
  const form = e.target;
  if (e.defaultPrevented || !form.closest("[data-part=body]") || form.method !== "post" || "leaves" in form.dataset) return;
  e.preventDefault();
  const button = e.submitter;
  if (sending) return;
  if (await mayLeave(form)) send(form, button); else if ("drop" in form.dataset) form.reset();
});
