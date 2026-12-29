/* The start, end, slot length and breaks above the schedule editor, as minutes on the
   marathon's own clock, and the open slots they leave between its meetings. */
import { $, all, complain, settle } from "./dom.js";

const DAY = 1440, SHORTEST = 10, MOST_DAYS = 45, MOST_SLOTS = 1000;
const RHYTHMS = [[15, "Every 15 min"], [30, "Every 30 min"], [60, "Every hour"]]; // as drafting.SLOT_EVERY
let box, wait;
const field = name => $(`[name=${name}]`, box);

/** Minutes since 1970 of a day and a time of day, or NaN. */
export const minuteOf = (date, time) => Date.parse(`${date}T${time}Z`) / 60000;
export function clockOf(minute) {
  const text = new Date(minute * 60000).toISOString();
  return { date: text.slice(0, 10), start: text.slice(11, 16) };
}
const typed = name => minuteOf(field(`${name}_date`).value, field(`${name}_time`).value);

export const span = {};
/** Take the times of the page's schedule. */
export function startSpan() {
  clearTimeout(wait);
  box = $("[data-span]");
  Object.assign(span, { from: typed("start"), to: typed("end"), slot: Number(field("slot_minutes").value) || 60, every: Number(field("slot_every").value) });
}

/** Meetings shorter than an hour can start by the clock, with a break after
    each, and not only as the last one ends. */
function offerRhythms() {
  const select = field("slot_every"), fitting = RHYTHMS.filter(([every]) => every > span.slot);
  if (!fitting.some(([every]) => every === span.every)) span.every = 0;
  const breaks = fitting.map(([every, name]) => new Option(`${name}, ${every - span.slot} min break`, every));
  select.replaceChildren(new Option("As the last one ends", 0), ...breaks);
  select.value = span.every;
  select.closest("[data-every]").hidden = !fitting.length;
}

export function show() {
  for (const [name, minute] of [["start", span.from], ["end", span.to]]) {
    const { date, start } = clockOf(minute);
    if (field(`${name}_date`).value !== date) field(`${name}_date`).value = date;
    if (field(`${name}_time`).value !== start) field(`${name}_time`).value = start;
  }
  if (Number(field("slot_minutes").value) !== span.slot) field("slot_minutes").value = span.slot;
  offerRhythms();
}
export const asTyped = () => Object.fromEntries(all("[name]:not([type=radio], [type=checkbox]), :checked[name]", box).map(x => [x.name, x.value]));
export const holds = minute => minute > span.from - MOST_DAYS * DAY && minute < span.from + MOST_DAYS * DAY;

function wrongWith(now) {
  if (now.to <= now.from) return "It has to end after it starts.";
  return now.to - now.from > MOST_DAYS * DAY ? `A marathon can last up to ${MOST_DAYS} days.` : "";
}
/** What was typed since, once it is whole: `{from, to, slot, every, days}`, with
    `days` the start moved by. A new day takes the end along. */
function read() {
  const now = { from: typed("start"), to: typed("end"), slot: Number(field("slot_minutes").value), every: Number(field("slot_every").value) };
  // A year is typed digit by digit, so an early one isn't there yet.
  if (!(now.from > 0 && now.to > 0 && now.slot >= SHORTEST)) return null;
  if (Object.entries(now).every(([key, value]) => span[key] === value)) { settle(field("end_date")); return null; }
  now.days = Math.floor(now.from / DAY) - Math.floor(span.from / DAY);
  if (now.to === span.to) now.to += now.days * DAY;
  const wrong = wrongWith(now);
  if (wrong) { complain(field("end_date"), wrong); return null; }
  settle(field("end_date"));
  return now;
}
export function watch(moved, touched) {
  const go = () => { clearTimeout(wait); const now = read(); if (now) moved(now); };
  box.addEventListener("input", e => { if (e.target.name !== "timezone" && e.target.name !== "end_date") settle(e.target); touched(); clearTimeout(wait); wait = setTimeout(go, 700); });
  box.addEventListener("focusout", go);
  field("slot_every").addEventListener("change", go);
}
export function told(problems) {
  Object.entries(problems).forEach(([name, text]) => complain(field(name), text));
  $(".has-problem", box)?.scrollIntoView({ block: "center" });
}

/** When a meeting can start from this minute on. */
export const nextStart = minute => (span.every ? span.from + Math.ceil((minute - span.from) / span.every) * span.every : minute);
/** The open slots between meetings given as `[start, end]` in order. */
export function slots(taken) {
  const out = [], least = Math.min(SHORTEST, span.slot);
  let from = span.from;
  for (const [start, end] of [...taken, [span.to, span.to]]) {
    from = nextStart(from);
    while (start - from >= least && out.length < MOST_SLOTS) {
      const minutes = Math.min(span.slot, start - from);
      out.push({ ...clockOf(from), minutes, key: `slot-${from}`, slot: true });
      from = nextStart(from + minutes);
    }
    from = Math.max(from, end);
  }
  return out;
}
