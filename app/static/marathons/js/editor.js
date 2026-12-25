/* The schedule editor of a fellowship's marathon: every meeting in rows by
   day, filled by the hour, pasted from a list or added one at a time.
   Nothing is stored until Save. */
import { $, all, say } from "./dom.js";

const box = $("[data-schedule]");
let dirty = false;
const FIELDS = ["date", "start", "minutes", "title", "kind", "speaker", "host", "language", "room", "notes", "zoom_url", "zoom_id", "zoom_passcode"];
let rows = JSON.parse($("[data-rows]", box).textContent);
let history = [];
let nextKey = 1;
rows.forEach(r => { r.key = nextKey++; });

const minutesOf = r => { const [h, m] = (r.start || "0:0").split(":").map(Number); return Date.parse(r.date + "T00:00Z") / 60000 + h * 60 + m; };
const complete = r => r.date && r.start && Number(r.minutes) > 0;
function endOf(row) {
  const d = new Date((minutesOf(row) + Number(row.minutes)) * 60000).toISOString();
  return { date: d.slice(0, 10), start: d.slice(11, 16) };
}
const sorted = () => rows.sort((a, b) => (complete(a) && complete(b) ? minutesOf(a) - minutesOf(b) : 0));

function changed() {
  dirty = true;
  $("[data-dirty]", box).textContent = "Not saved yet";
}
function remember() {
  history.push(JSON.stringify(rows));
  $("[data-undo]", box).hidden = false;
}

function dayTitle(day) {
  if (!day) return "No day yet";
  return new Date(day + "T12:00:00Z").toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric", timeZone: "UTC" });
}
function gapText(before, row) {
  if (!before || !complete(before) || !complete(row)) return "";
  const gap = minutesOf(row) - minutesOf(before) - Number(before.minutes);
  if (gap === 0) return "";
  const size = Math.abs(gap) >= 60 ? `${+(Math.abs(gap) / 60).toFixed(1)} hr` : `${Math.abs(gap)} min`;
  return gap > 0 ? `${size} with no meeting` : `Overlaps the one before by ${size}`;
}

function rowElement(row, before) {
  const el = $("template[data-row]", box).content.firstElementChild.cloneNode(true);
  el.dataset.key = row.key;
  all("[data-k]", el).forEach(input => { input.value = row[input.dataset.k] ?? ""; });
  const gap = gapText(before, row);
  el.classList.toggle("is-gap", !!gap);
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
  const parts = [row.host && `Hosted by ${row.host}`, row.language, row.room, row.notes, (row.zoom_url || row.zoom_id) && "Its own Zoom room"].filter(Boolean);
  const line = $(".ac-row-sum", el);
  line.textContent = parts.join(" · ");
  line.hidden = !parts.length || !$(".ac-row-more", el).hidden;
}
function openMore(el, open) {
  $(".ac-row-more", el).hidden = !open;
  $("[data-more]", el).setAttribute("aria-expanded", String(open));
}

function draw() {
  sorted();
  const days = $("[data-days]", box);
  days.replaceChildren();
  const groups = new Map();
  rows.forEach(r => groups.set(r.date, [...(groups.get(r.date) || []), r]));
  let before = null;
  groups.forEach((list, day) => {
    const section = document.createElement("section");
    section.className = "ac-day";
    const head = document.createElement("h3");
    head.append(dayTitle(day), Object.assign(document.createElement("small"), { textContent: `${list.length} meeting${list.length === 1 ? "" : "s"}` }));
    section.append(head);
    list.forEach(r => { section.append(rowElement(r, before)); before = r; });
    days.append(section);
  });
  $("[data-start]", box).hidden = rows.length > 0;
  $(".ac-tools", box).hidden = rows.length === 0;
  $(".ac-save", box).hidden = rows.length === 0 && !dirty;
  $("[data-count]", box).textContent = rows.length ? `${rows.length} meeting${rows.length === 1 ? "" : "s"}` : "Schedule";
  all("[data-replace]", box).forEach(x => { x.hidden = rows.length === 0; });
}
const find = el => rows.find(r => r.key === Number(el.closest(".ac-row").dataset.key));
const elementOf = row => $(`.ac-row[data-key="${row.key}"]`, box);

function add(row, focus = "title") {
  remember();
  row.key = nextKey++;
  rows.push(row);
  changed();
  draw();
  const el = elementOf(row);
  el.scrollIntoView({ block: "center" });
  $(`[data-k=${focus}]`, el).focus();
}
function following(row) {
  return row ? { ...endOf(row), minutes: row.minutes } : { date: box.dataset.first, start: box.dataset.time, minutes: 60 };
}

box.addEventListener("input", e => {
  const key = e.target.dataset.k;
  if (!key) return;
  const row = find(e.target);
  row[key] = key === "minutes" ? Number(e.target.value) : e.target.value;
  delete row.problem;
  elementOf(row).classList.remove("is-wrong");
  $(".ac-problem", elementOf(row)).hidden = true;
  changed();
});
// A new time or day moves the row to its place once the field is left.
box.addEventListener("change", e => {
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
});

box.addEventListener("click", e => {
  if (e.target.closest("[data-add]")) add(following(sorted().at(-1)));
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
  if (twin) { const row = find(twin); add({ ...row, ...endOf(row), id: undefined, open: true }); }
  if (e.target.closest("[data-undo]")) {
    rows = JSON.parse(history.pop());
    $("[data-undo]", box).hidden = history.length === 0;
    changed();
    draw();
  }
  if (e.target.closest("[data-save-now]")) save();
});

async function post(url, body) {
  let reply = null;
  try {
    const response = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json", "X-CSRFToken": box.dataset.csrf }, body: JSON.stringify(body) });
    reply = await response.json();
  } catch { /* told below */ }
  return reply || { ok: false, error: "That didn't reach the site. Check your connection and try again. Your changes are still here." };
}

// Filling and pasting add rows; nothing is stored until Save.
function rowsForm(form, url) {
  form.addEventListener("submit", async e => {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(form));
    const problem = $("[data-problem]", form);
    problem.hidden = true;
    const reply = await post(url, data);
    if (!reply.ok) { problem.textContent = reply.error; problem.hidden = false; return; }
    remember();
    const made = reply.rows.map(r => ({ ...r, key: nextKey++ }));
    rows = data.replace ? made : rows.concat(made);
    changed();
    draw();
    form.closest("dialog").close();
    const lost = reply.skipped?.length || 0;
    showSkipped(reply.skipped || []);
    say(`${made.length} meetings added${lost ? `, ${lost} line${lost === 1 ? "" : "s"} skipped` : ""}`);
  });
}
function showSkipped(lines) {
  $("[data-skipped]", box)?.remove();
  if (!lines.length) return;
  const note = document.createElement("p");
  note.className = "mx-note mx-note--warn mx-lines";
  note.dataset.skipped = "";
  note.textContent = `These lines had no time we could read, so they were left out:\n${lines.join("\n")}`;
  $("[data-days]", box).before(note);
}
rowsForm($("[data-fill-form]", box), box.dataset.fill);
rowsForm($("[data-read-form]", box), box.dataset.read);

$("#fill").addEventListener("toggle", () => {
  const f = $("[data-fill-form]", box);
  if (f.elements.from_date.value) return;
  f.elements.from_date.value = box.dataset.first;
  f.elements.from_time.value = box.dataset.time;
  f.elements.to_date.value = box.dataset.last;
  f.elements.to_time.value = box.dataset.until;
});

async function save() {
  const button = $("[data-save-now]", box);
  button.disabled = true;
  sorted();
  const sent = rows.map(r => ({ id: r.id, ...Object.fromEntries(FIELDS.map(k => [k, r[k] ?? ""])) }));
  const reply = await post(box.dataset.save, { rows: sent });
  button.disabled = false;
  if (reply.ok) {
    const open = new Map(rows.map((r, i) => [i, r.open]));
    rows = reply.rows.map((r, i) => ({ ...r, key: nextKey++, open: open.get(i) }));
    dirty = false;
    $("[data-dirty]", box).textContent = "Saved";
    if (box.dataset.next && rows.length) { location.assign(box.dataset.next); return; }
    draw();
    return;
  }
  rows.forEach((r, i) => { r.problem = reply.problems?.[i]; if (r.problem?.includes("Zoom")) r.open = true; });
  draw();
  const wrong = rows.find(r => r.problem);
  if (wrong) elementOf(wrong).scrollIntoView({ block: "center" });
  $("[data-dirty]", box).textContent = reply.error || (wrong ? "Not saved. Fix the meetings marked in red." : reply.problems?.[0] || "Not saved.");
}

draw();
addEventListener("beforeunload", e => { if (dirty) e.preventDefault(); });
