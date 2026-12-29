/* The fellowship account's pages: dialogs, the unsaved-changes guard, the
   online and in-person parts of a form, and artwork. The editor brings its
   parts in one by one (tabs.js), so each is set up as it comes. */
import { $, all } from "./dom.js";
import { dropZone, fits } from "./drop.js";
import "./links.js";
import { startPlaces } from "./places.js";
import { startSegments } from "./segments.js";
import { onPart } from "./tabs.js";
import { touch, unsaved } from "./unsaved.js";

// ———— Dialogs ————
document.addEventListener("click", e => {
  const opener = e.target.closest("[data-open]");
  if (opener) { $("#" + opener.dataset.open).showModal(); opener.closest("details")?.removeAttribute("open"); }
  if (e.target.closest("[data-close]") || e.target.matches("dialog")) e.target.closest("dialog").close();
});

// ———— Leaving with changes that aren't saved ————
document.addEventListener("input", e => {
  const form = e.target.form;
  if (form?.matches("form[data-guard]")) touch(form);
});
// One the editor sends itself (tabs.js) isn't saved until the site says so.
addEventListener("submit", e => { if (!e.defaultPrevented && unsaved.in === e.target) unsaved.in = null; });

// ———— Online, in person or both ————
function showParts() {
  const picked = $("[data-format] input:checked")?.value;
  all("[data-for]").forEach(part => { part.hidden = !part.dataset.for.split(" ").includes(picked); });
}
document.addEventListener("change", e => { if (e.target.closest("[data-format]")) showParts(); });

/** The field that says what was chosen: of a switch or tiles, the one that is on. */
const picked = fields => fields.find(x => !/^(radio|checkbox)$/.test(x.type) || x.checked);

// ———— A field that goes with one choice of another: data-when="name=value" ————
function showWhen(part) {
  const [name, value] = part.dataset.when.split("="), fields = all(`[name="${name}"]`);
  const show = () => { part.hidden = (picked(fields)?.value ?? "") !== value; };
  fields.forEach(field => field.addEventListener("change", show));
  show();
}

// A new marathon that starts on a day most likely ends the next one.
const start = $("[data-new] [name=start_date]"), end = $("[data-new] [name=end_date]");
start?.addEventListener("change", () => { if (!end.value) end.value = plusDays(start.value, 1); });
function plusDays(day, n) {
  const d = new Date(day + "T12:00:00Z");
  if (isNaN(d)) return "";
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

// ———— Artwork ————
function pickLogo(input) {
  const file = input.files[0], box = input.closest("[data-logo]");
  if (!file || !fits(input)) return;
  const picture = Object.assign(new Image(), { src: URL.createObjectURL(file), alt: "The logo you chose" });
  $(".ac-logo > :first-child", box).replaceWith(picture);
  $("[data-says]", box).textContent = `${file.name}. Save to keep it.`;
}
document.addEventListener("change", e => { if (e.target.matches("[data-logo] input[type=file]")) pickLogo(e.target); });
document.addEventListener("input", e => {
  if (!e.target.matches("[data-color]")) return;
  $("[data-own-color]").checked = true;
  $("[data-card] .mx-card")?.style.setProperty("--c", e.target.value);
});

function startPart(root) {
  showParts();
  startPlaces();
  all("[data-when]", root).forEach(showWhen);
  all("[data-drop]", root).forEach(drop => dropZone(drop, () => drop.requestSubmit()));
  if ($("[data-schedule]", root)) import("./editor.js").then(editor => editor.startSchedule());
}
startPart(document);
onPart(root => { startSegments(root); startPart(root); });
