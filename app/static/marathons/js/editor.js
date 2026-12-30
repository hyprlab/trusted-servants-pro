/* The schedule editor of a fellowship's marathon: every meeting in rows by
   day, and between them the time slots still open. Typing in a slot makes it
   a meeting; the ones left empty aren't sent. Nothing is stored until Save.
   account.js starts it on each page that has a schedule. */
import { $, all, ask, say } from "./dom.js";
import { importing } from "./importer.js";
import { asTyped, clockOf, holds, minuteOf, nextStart, show, slots, span, startSpan, told, watch } from "./span.js";
import { saving } from "./savebar.js";
import { visit } from "./tabs.js";
import { refused, stored, touch } from "./unsaved.js";

let box;
const FIELDS = ["date", "start", "minutes", "title", "kind", "speaker", "host", "language", "room", "notes", "online_url", "online_id", "online_passcode"];
const SAID = FIELDS.slice(3); // what is typed in, as against when it is
let nextKey = 1;
const keyed = list => list.map(r => ({ ...r, key: String(nextKey++) }));
let rows = [];
let shown = [];
let history = [];
let online = null; // how to join the marathon, when an import brought it

const minutesOf = r => minuteOf(r.date, r.start);
const lastOf = r => minutesOf(r) + Number(r.minutes);
const complete = r => r.date && r.start && Number(r.minutes) > 0;
const isFree = r => r.slot && !SAID.some(k => r[k]);
const inOrder = list => list.sort((a, b) => (complete(a) && complete(b) ? minutesOf(a) - minutesOf(b) : 0));
const sorted = () => inOrder(rows);
const plural = n => `${n} meeting${n === 1 ? "" : "s"}`;

const changed = () => touch(box);
function remember() {
  history.push(JSON.stringify({ rows, span, online }));
  $("[data-undo]", box).hidden = false;
}

function dayTitle(day) {
  if (!day) return "No day yet";
  return new Date(day + "T12:00:00Z").toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric", timeZone: "UTC" });
}
function overlapText(before, row) {
  if (!before || !complete(before) || !complete(row)) return "";
  const over = lastOf(before) - minutesOf(row);
  if (over <= 0) return "";
  return `Overlaps the one before by ${over >= 60 ? `${+(over / 60).toFixed(1)} hr` : `${over} min`}`;
}

function rowElement(row, before) {
  const el = $("template[data-row]", box).content.firstElementChild.cloneNode(true);
  el.dataset.key = row.key;
  all("[data-k]", el).forEach(input => { input.value = row[input.dataset.k] ?? ""; });
  const gap = overlapText(before, row);
  el.classList.toggle("is-gap", !!gap);
  el.classList.toggle("is-free", !!isFree(row));
  if (gap) el.dataset.gap = gap;
  if (row.open) openMore(el, true);
  summarize(el, row);
  if (row.problem) {
    el.classList.add("is-wrong");
    const line = $(".ac-problem", el);
    line.textContent = row.problem;
    line.hidden = false;
  }
  return el;
}
// What a shut row holds, so nothing filled in is out of sight.
function summarize(el, row) {
  const parts = [row.host && `Hosted by ${row.host}`, row.language, row.room, row.notes, (row.online_url || row.online_id) && "Its own link"].filter(Boolean);
  const line = $(".ac-row-sum", el);
  line.textContent = parts.join(" · ");
  line.hidden = !parts.length || !$(".ac-row-more", el).hidden;
}
function openMore(el, open) {
  $(".ac-row-more", el).hidden = !open;
  $("[data-more]", el).setAttribute("aria-expanded", String(open));
}

// The marathon reaches as far as its meetings do.
function reach() {
  for (const r of rows) {
    if (!complete(r) || !holds(minutesOf(r))) continue;
    span.from = Math.min(span.from, minutesOf(r));
    span.to = Math.max(span.to, lastOf(r));
  }
  show();
}
function count() {
  const n = rows.filter(r => !isFree(r)).length;
  $("[data-count]", box).textContent = n ? plural(n) : "Schedule";
  all("[data-replace]", box).forEach(x => { x.hidden = n === 0; });
  all(".ac-day", box).forEach(day => { $("h3 small", day).textContent = tally(shown.filter(r => r.date === day.dataset.day)); });
}
function tally(list) {
  const open = list.filter(isFree).length, held = list.length - open;
  return [held && plural(held), open && `${open} open`].filter(Boolean).join(", ");
}
function dayElement(day) {
  const section = document.createElement("section"), head = document.createElement("h3");
  section.className = "ac-day";
  section.dataset.day = day;
  head.append(dayTitle(day), document.createElement("small"));
  section.append(head);
  return section;
}
function draw() {
  rows = rows.filter(r => !isFree(r));
  reach();
  shown = inOrder([...rows, ...slots(sorted().filter(complete).map(r => [minutesOf(r), lastOf(r)]))]);
  const groups = new Map();
  shown.forEach(r => groups.set(r.date, [...(groups.get(r.date) || []), r]));
  let before = null;
  $("[data-days]", box).replaceChildren(...Array.from(groups, ([day, list]) => {
    const section = dayElement(day);
    list.forEach(r => { section.append(rowElement(r, before)); before = r; });
    return section;
  }));
  count();
}
const find = el => shown.find(r => r.key === el.closest(".ac-row").dataset.key);
const elementOf = row => $(`.ac-row[data-key="${row.key}"]`, box);

function add(row, focus = "title") {
  remember();
  row.key = String(nextKey++);
  rows.push(row);
  changed();
  draw();
  const el = elementOf(row);
  el.scrollIntoView({ block: "center" });
  $(`[data-k=${focus}]`, el).focus();
}
// The first key typed in an open slot makes it a meeting of its own.
function take(row, el) {
  remember();
  row.key = el.dataset.key = String(nextKey++);
  rows.push(row);
}

function typed(e) {
  const key = e.target.dataset.k;
  if (!key) return;
  const row = find(e.target), el = e.target.closest(".ac-row");
  if (!rows.includes(row)) take(row, el);
  row[key] = key === "minutes" ? Number(e.target.value) : e.target.value;
  if (!SAID.includes(key)) row.slot = false;
  delete row.problem;
  el.classList.remove("is-wrong");
  el.classList.toggle("is-free", !!isFree(row));
  $(".ac-problem", el).hidden = true;
  count();
  changed();
}
// A new time or day moves the row to its place once the field is left.
function moved(e) {
  if (!["start", "date", "minutes"].includes(e.target.dataset.k)) return;
  const row = find(e.target), key = e.target.dataset.k;
  row.open = !$(".ac-row-more", elementOf(row)).hidden;
  if (!complete(row)) return;
  setTimeout(() => {
    const now = document.activeElement;
    const at = now?.closest?.(".ac-row") && { row: find(now), key: now.dataset.k };
    draw();
    const back = at && elementOf(at.row);
    if (back && at.key) $(`[data-k=${at.key}]`, back).focus();
    else if (now === document.body) $(`[data-k=${key}]`, elementOf(row)).focus();
  }, 0);
}

function pressed(e) {
  if (e.target.closest("[data-add]")) add({ ...clockOf(nextStart(span.to)), minutes: span.slot });
  const more = e.target.closest("[data-more]");
  if (more) {
    const el = more.closest(".ac-row"), open = $(".ac-row-more", el).hidden;
    find(more).open = open;
    openMore(el, open);
    summarize(el, find(more));
  }
  const remove = e.target.closest("[data-remove]");
  if (remove) {
    remember();
    const gone = find(remove);
    rows = rows.filter(r => r !== gone);
    changed();
    draw();
    say("Removed. Undo brings it back.");
  }
  const twin = e.target.closest("[data-double]");
  if (twin) { const row = find(twin); add({ ...row, ...clockOf(nextStart(lastOf(row))), id: undefined, slot: false, open: true }); }
  if (e.target.closest("[data-undo]")) {
    const past = JSON.parse(history.pop());
    ({ rows, online } = past);
    Object.assign(span, past.span);
    $("[data-undo]", box).hidden = history.length === 0;
    changed();
    draw();
  }
  const button = e.target.closest("[data-save-now], [data-save-on]");
  if (button) save(button);
}

// A list or a file adds rows; nothing is stored until Save.
function bring(found, replace, joining) {
  remember();
  online = joining || online;
  const made = keyed(found);
  rows = replace ? made : rows.concat(made);
  changed();
  draw();
  say(`${plural(made.length)}${joining ? " and how to join" : ""} added. Save to keep ${made.length === 1 && !joining ? "it" : "them"}.`);
}

// Another start, end, slot length or break. A new day moves every meeting; a new
// time adds or takes open slots, and stops at a meeting.
function retime({ from, to, slot, every, days }) {
  remember();
  Object.assign(span, { from, to, slot, every });
  if (days) rows.filter(r => r.date).forEach(r => { r.date = clockOf(minuteOf(r.date, "00:00") + days * 1440).date; });
  changed();
  draw();
  if (span.from !== from || span.to !== to) say("There are meetings then. Move or remove them first.");
}

async function save(button) {
  const buttons = all("[data-save-now], [data-save-on]", box);
  buttons.forEach(b => { b.disabled = true; });
  saving();
  const next = await store() && "saveOn" in button.dataset && box.dataset.next;
  buttons.forEach(b => { b.disabled = false; });
  if (next) visit(new URL(next, location.href).href);
}
/** Send the schedule. Returns whether the site stored it. */
export async function store() {
  const here = box;
  rows = sorted().filter(r => !isFree(r));
  const sent = rows.map(r => ({ id: r.id, ...Object.fromEntries(FIELDS.map(k => [k, r[k] ?? ""])) }));
  const reply = await ask(box.dataset.save, box.dataset.csrf, { when: asTyped(), rows: sent, online });
  if (box !== here || !box.isConnected) return false; // another tab by now
  if (reply.ok) {
    const open = rows.map(r => r.open);
    rows = keyed(reply.rows.map((r, i) => ({ ...r, open: open[i] })));
    online = null;
    stored(box);
    draw();
    return true;
  }
  if (reply.when) { told(reply.when); refused(box, "Not saved. See the notes at the times."); return false; }
  rows.forEach((r, i) => { r.problem = reply.problems?.[i]; if (r.problem?.includes("link")) r.open = true; });
  draw();
  const wrong = rows.find(r => r.problem);
  if (wrong) elementOf(wrong).scrollIntoView({ block: "center" });
  refused(box, reply.error || (wrong ? "Not saved. Fix the meetings marked in red." : "Not saved."));
  return false;
}

export function startSchedule() {
  box = $("[data-schedule]");
  rows = keyed(JSON.parse($("[data-rows]", box).textContent));
  history = [];
  online = null;
  startSpan();
  for (const [type, answer] of Object.entries({ input: typed, change: moved, click: pressed })) box.addEventListener(type, answer);
  importing(bring);
  watch(retime, changed);
  draw();
}
