/* Importing a schedule: text or a CSV file is given, the columns of a table
   are matched, and the meetings are looked over before they join the editor's
   rows. The site reads (app/marathons/importing/) and keeps nothing: what was
   given goes along with every step. */
import { $, all, ask } from "./dom.js";
import { dropZone } from "./drop.js";
import { clockOf, minuteOf, span } from "./span.js";

const DAY = 1440, MOST = 100 * 1024, MANY = 3;
const TOO_LARGE = "That file is larger than 100 KB. Take out what isn't the schedule, or split it.";
let box, forms, give, match, review; // the panel and its steps
const plural = (n, one, more = `${one}s`) => `${n} ${n === 1 ? one : more}`;
const at = row => minuteOf(row.date, row.start);
const long = day => new Date(`${day}T12:00:00Z`).toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric", timeZone: "UTC" });
const hour = start => new Date(`2000-01-01T${start}Z`).toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit", timeZone: "UTC" });

let file = null; // {name, blob}, once one is chosen
let path = ["give"]; // the steps so far
let found = null; // what the site read

const fromFile = () => give.elements.from.value === "file";

// ———— The steps ————
function show(step) {
  Object.entries(forms).forEach(([name, form]) => { form.hidden = name !== step; });
  const steps = path.includes("match") ? 3 : 2;
  $("[data-at]", forms[step]).textContent = step === "give" ? "" : `Step ${path.length} of ${steps}`;
  if (step !== "give") $("h2", forms[step]).focus();
  box.scrollTop = 0;
}
function goTo(step) { path.push(step); show(step); }
function complain(form, text = "") {
  const line = $("[data-problem]", form);
  line.textContent = text;
  line.hidden = !text;
}
async function read(form, more = {}) {
  complain(form);
  const { date, start } = clockOf(span.from);
  const body = new FormData();
  if (fromFile()) body.append("file", file.blob, file.name);
  else body.append("text", give.elements.text.value);
  Object.entries({ start: `${date}T${start}`, timezone: $("[name=timezone]").value, ...more }).forEach(([k, v]) => body.append(k, v));
  const button = $("[data-go]", form);
  button.disabled = true;
  const reply = await ask(box.dataset.read, box.dataset.csrf, body);
  button.disabled = false;
  if (!reply.ok) { complain(form, reply.error); return null; }
  return reply;
}

// ———— 1. The text or the file ————
async function given(more) {
  const reply = await read(give, more);
  if (!reply) return;
  path = ["give"];
  if (reply.columns) { listColumns(reply); goTo("match"); } else toReview(reply);
}
async function choose(picked) {
  complain(give);
  if (picked.size > MOST) { complain(give, TOO_LARGE); return; }
  // Kept as it is now: a file changed later on can't be sent any more.
  file = { name: picked.name, blob: new Blob([await picked.arrayBuffer()]) };
  $("[data-says]", give).textContent = file.name;
  given();
}
function start(e) {
  e.preventDefault();
  if (fromFile() && !file) { complain(give, "Choose a CSV file first."); return; }
  if (!fromFile() && !give.elements.text.value.trim()) { complain(give, "Paste your schedule first."); return; }
  given();
}
function changeSource(e) {
  if (e.target.name !== "from") return;
  complain(give);
  all("[data-from]", give).forEach(part => { part.hidden = part.dataset.from !== e.target.value; });
}

// ———— 2. What each column holds ————
function listColumns({ columns, header, count }) {
  $("[data-about]", match).textContent = `${fromFile() ? file.name : "The table you pasted"} has ${plural(count, "row")}. Check what each column holds.`;
  match.elements.header.checked = header;
  $("[data-as-list]", match).hidden = fromFile();
  $("[data-columns]", match).replaceChildren(...columns.map((column, i) => {
    const row = $("template[data-column]", box).content.firstElementChild.cloneNode(true), select = $("select", row);
    $("b", row).textContent = column.name || `Column ${i + 1}`;
    $("small", row).textContent = column.samples.join(" · ") || "Empty";
    select.value = column.field;
    select.setAttribute("aria-label", `What ${column.name || `column ${i + 1}`} holds`);
    return row;
  }));
  checkColumns();
}
/** Marks the columns that hold the same thing. Gives the problem, if any. */
function checkColumns() {
  const picks = all("select", match), values = picks.map(x => x.value);
  const twice = picks.filter(x => x.value && x.value !== "notes" && values.filter(v => v === x.value).length > 1);
  picks.forEach(x => {
    x.closest(".ac-match").classList.toggle("is-out", !x.value);
    x.closest(".ac-field").classList.toggle("has-problem", twice.includes(x));
  });
  if (twice.length) return `Two columns are set to ${twice[0].selectedOptions[0].text}. Change one of them.`;
  return values.includes("start") || values.includes("date") ? "" : "Choose the column with the start times.";
}
async function changeColumn(e) {
  if (e.target.name !== "header") { complain(match, checkColumns()); return; }
  const reply = await read(match, { header: Number(e.target.checked) });
  if (reply?.columns) listColumns(reply);
}
async function matched(e) {
  e.preventDefault();
  const problem = checkColumns();
  if (problem) { complain(match, problem); return; }
  const columns = JSON.stringify(all("select", match).map(x => x.value));
  const reply = await read(match, { columns, header: Number(match.elements.header.checked) });
  if (reply) toReview(reply);
}
async function asList() {
  const reply = await read(match, { as: "list" });
  if (reply) { path = ["give"]; toReview(reply); }
}

// ———— 3. The meetings ————
/** The days to move the list by when none of it is near the marathon, as with
    last year's schedule. */
function away(rows) {
  const first = Math.min(...rows.map(at)), last = Math.max(...rows.map(at));
  if (last >= span.from - DAY && first <= span.to + DAY) return 0;
  return Math.floor(span.from / DAY) - Math.floor(first / DAY);
}
/** The rows as they will be added, with what was chosen below them. */
function ready() {
  const typed = Number(review.elements.minutes.value) || span.slot;
  const by = review.elements.shift.checked ? away(found.rows) * DAY : 0;
  return found.rows.map(({ open, upto, ...row }) => ({
    ...row, ...clockOf(at(row) + by), minutes: open ? Math.min(typed, upto || typed) : row.minutes,
  }));
}
function notes(rows) {
  const out = [], over = rows.filter(r => at(r) < span.from || at(r) + r.minutes > span.to).length;
  if (found.carried) out.push(`The list is in ${found.carried} time. The times below are in this marathon's own time zone.`);
  if (found.free) out.push(`${plural(found.free, "open slot")} left empty.`);
  if (over && !away(rows)) out.push(`${plural(over, "meeting is", "meetings are")} outside the times above. The marathon grows to fit.`);
  return out;
}
function line(row) {
  const el = document.createElement("li"), time = document.createElement("span"), what = document.createElement("div");
  time.append(hour(row.start), Object.assign(document.createElement("small"), { textContent: `${row.minutes} min` }));
  const more = [row.title && row.speaker, row.kind, row.host && `Hosted by ${row.host}`, row.language, row.room, row.notes, (row.online_url || row.online_id) && "Its own link"].filter(Boolean);
  what.append(Object.assign(document.createElement("b"), { textContent: row.title || row.speaker || row.kind || "No name yet" }));
  if (more.length) what.append(Object.assign(document.createElement("small"), { textContent: more.join(" · ") }));
  el.append(time, what);
  return el;
}
function draw() {
  const rows = ready().sort((a, b) => at(a) - at(b)), days = new Map();
  rows.forEach(r => days.set(r.date, [...(days.get(r.date) || []), line(r)]));
  $("[data-found]", review).replaceChildren(...Array.from(days, ([day, lines]) => {
    const part = document.createElement("section"), list = document.createElement("ul");
    list.append(...lines);
    part.append(Object.assign(document.createElement("h3"), { textContent: long(day) }), list);
    return part;
  }));
  $("[data-notes]", review).replaceChildren(...notes(rows).map(text => Object.assign(document.createElement("p"), { textContent: text })));
}
function showLeft({ left, left_count: count }) {
  const part = $("[data-left]", review), extra = count - left.length;
  part.hidden = !count;
  part.open = count > 0 && count <= MANY;
  $("summary", part).textContent = `${plural(count, "line")} left out`;
  $("ul", part).replaceChildren(...[...left, ...(extra ? [`and ${extra} more`] : [])].map(text => Object.assign(document.createElement("li"), { textContent: text })));
}
/** How to join the whole marathon, when the list says. On its own it only
    fills a gap: what the marathon has already stays unless it is ticked. */
function offerOnline({ online }) {
  const part = $("[data-online]", review);
  part.hidden = !online;
  review.elements.online.checked = !!online && !online.instead;
  if (!online) return;
  $("b", part).textContent = online.instead ? "Use this to join the marathon, in place of what it has now" : "Use this to join the marathon";
  $("small", part).replaceChildren(...online.says.flatMap(text => [document.createElement("br"), text]).slice(1));
}
function toReview(reply) {
  found = reply;
  const n = found.rows.length, open = found.rows.filter(r => r.open).length, far = away(found.rows);
  $("[data-title]", review).textContent = `${plural(n, "meeting")} found`;
  $("[data-go]", review).textContent = `Add ${plural(n, "meeting")}`;
  review.elements.minutes.value = Math.min(span.slot, 600);
  $("[data-length]", review).hidden = !open;
  $("[data-length] span", review).textContent = open === n ? "Minutes for each meeting" : `Minutes for the ${open === 1 ? "one" : open} with no end time`;
  review.elements.shift.checked = !!far;
  $("[data-shift]", review).hidden = !far;
  if (far) $("[data-shift] span", review).textContent = `Move them to this marathon's dates. The list starts on ${long(found.rows[0].date)}, ${found.rows[0].date.slice(0, 4)}.`;
  offerOnline(found);
  showLeft(found);
  draw();
  goTo("review");
}
function back(e) {
  if (!e.target.closest("[data-back]")) return;
  path.pop();
  show(path.at(-1));
}

function clear() {
  file = found = null;
  path = ["give"];
  all("form", box).forEach(form => form.reset());
  $("[data-says]", give).textContent = "Choose a CSV file";
  all("[data-from]", give).forEach(part => { part.hidden = part.dataset.from !== "text"; });
  $(".has-thumb", give)?.dispatchEvent(new Event("change"));
  show("give");
}

function listen(add) {
  box.addEventListener("click", back);
  give.addEventListener("submit", start);
  give.addEventListener("change", changeSource);
  dropZone($("[data-file]", give), choose);
  match.addEventListener("change", changeColumn);
  match.addEventListener("submit", matched);
  $("[data-as-list]", match).addEventListener("click", asList);
  review.addEventListener("input", e => { if (!["replace", "online"].includes(e.target.name)) draw(); });
  review.addEventListener("submit", e => {
    e.preventDefault();
    add(ready(), review.elements.replace.checked, review.elements.online.checked ? found.online : null);
    box.close();
    clear();
  });
}

/** Set up the page's import panel. It calls `add(rows, replace, online)`
    with the meetings, and how to join the marathon if that was wanted. */
export function importing(add) {
  box = $("[data-import]");
  forms = Object.fromEntries(all("[data-step]", box).map(form => [form.dataset.step, form]));
  ({ give, match, review } = forms);
  file = found = null;
  path = ["give"];
  listen(add);
}
