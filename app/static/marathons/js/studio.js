/* The marathon editor of TS Pro admin (marathon_admin/marathon.html), with all of
   a marathon on one page. Save stores whatever was changed: the schedule
   (editor.js), and the forms at the side in one request. The site answers with
   the whole page, and what it marks data-piece takes the place of what is here,
   except a form that has changes of its own still to be saved. */
import { $, all, LOST, say } from "./dom.js";
import { store } from "./editor.js";
import { saving } from "./savebar.js";
import { refused, unsaved } from "./unsaved.js";

const studio = $("[data-studio]"), schedule = $("[data-schedule]"), side = $("[data-side]");
let start = () => {};
let sending = false;

/** The site's page in answer, or null when it is another one or none came. */
async function read(url, options) {
  try {
    const reply = await fetch(url, options);
    const page = new DOMParser().parseFromString(await reply.text(), "text/html");
    return $("[data-piece]", page) && { ok: reply.ok, page };
  } catch { return null; }
}
const post = (url, body) => read(url, { method: "POST", body });

// ———— Putting the answer in ————
const piece = (name, page = document) => $(`[data-piece="${name}"]`, page);
function renew(page) {
  const kept = unsaved.all();
  for (const now of all("[data-piece]")) {
    const next = piece(now.dataset.piece, page);
    if (!next || kept.includes(now)) continue;
    const fresh = document.importNode(next, true);
    now.replaceWith(fresh);
    start(fresh);
  }
  $(".topbar > h1").replaceWith(document.importNode($(".topbar > h1", page), true));
  document.title = page.title;
  window.tspRunPageSetups?.();
}
function tell(page) {
  all(".flashes .flash:not([role])", page).forEach(note => say(note.textContent, note.matches(".flash-danger")));
}
/** Open the part with the first note on what to change, in `forms`. */
function openProblem(forms) {
  const part = forms.flatMap(form => all(".has-problem", form))[0]?.closest("[data-studio-panel]");
  if (part) studio._studioShow(part.dataset.studioPanel);
}

// ———— Saving ————
function together(forms) {
  const data = new FormData();
  data.append("csrf_token", $("[name=csrf_token]", forms[0]).value);
  for (const form of forms) for (const [name, value] of new FormData(form)) if (name !== "csrf_token") data.append(name, value);
  return data;
}
async function sendForms(forms) {
  const answer = await post(forms[0].action, together(forms));
  if (!answer) { refused(forms[0], "Not saved. Try again."); say(LOST, true); return false; }
  forms.forEach(form => unsaved.drop(form, answer.ok));
  renew(answer.page);
  if (answer.ok) { tell(answer.page); return true; }
  forms.forEach(form => { unsaved.in = piece(form.dataset.piece); });
  refused(unsaved.in, "Not saved. See the notes in red.");
  openProblem(forms.map(form => piece(form.dataset.piece)));
  return false;
}
/** The dates, the state and the checklist follow the schedule. */
async function follow() {
  const answer = await read(location.href);
  if (answer?.ok) renew(answer.page);
  return true;
}
async function save() {
  const changed = unsaved.all(), forms = changed.filter(box => box !== schedule);
  if (!changed.length) return true;
  saving();
  if (changed.includes(schedule) && !await store()) { openProblem([$("[data-span]")]); return false; }
  if (!forms.length) return follow();
  saving();
  return sendForms(forms);
}
/** One thing at a time, with the side at rest. */
async function busy(work) {
  if (sending) return false;
  sending = side.inert = true;
  try { return await work(); } finally { sending = side.inert = false; }
}
const saveAll = () => busy(save);

// ———— A picture, and the marathon's state: each is stored at once ————
async function send(form, button) {
  const url = form.action, data = new FormData(form, button), says = $("[data-says]", form), said = says?.textContent;
  if (button?.name === "status" && !await saveAll()) return;
  if (says && !button) says.textContent = "Uploading";
  const answer = await busy(() => post(url, data));
  if (answer) { renew(answer.page); tell(answer.page); return; }
  say(LOST, true);
  if (says) { says.textContent = said; form.reset(); }
}

/** `begin` is called with each piece that is brought in. */
export function startStudio(begin) {
  start = begin;
  $("[data-save-all]").addEventListener("click", saveAll);
  document.addEventListener("submit", e => {
    const form = e.target;
    if (e.defaultPrevented || !studio.contains(form) || "leaves" in form.dataset) return;
    e.preventDefault();
    if ("guard" in form.dataset) saveAll(); else send(form, e.submitter);
  });
}
