/* The fellowship account's pages: dialogs, the unsaved-changes guard, the
   online and in-person parts of a form, and artwork. */
import { $, all } from "./dom.js";

// ———— Dialogs ————
document.addEventListener("click", e => {
  const opener = e.target.closest("[data-open]");
  if (opener) { $("#" + opener.dataset.open).showModal(); opener.closest("details")?.removeAttribute("open"); }
  if (e.target.closest("[data-close]") || e.target.matches("dialog")) e.target.closest("dialog").close();
});

// ———— Leaving with changes that aren't saved ————
let dirty = false;
all("form[data-guard]").forEach(form => {
  form.addEventListener("input", () => {
    dirty = true;
    const says = $("[data-dirty]", form);
    if (says) says.textContent = "Not saved yet";
  });
  form.addEventListener("submit", () => { dirty = false; });
});
addEventListener("beforeunload", e => { if (dirty) e.preventDefault(); });

// ———— Online, in person or both ————
function showParts() {
  const picked = $("[data-format] input:checked")?.value;
  all("[data-for]").forEach(part => { part.hidden = !part.dataset.for.split(" ").includes(picked); });
}
$("[data-format]")?.addEventListener("change", showParts);
showParts();

// ———— A field that goes with one choice of another: data-when="name=value" ————
all("[data-when]").forEach(part => {
  const [name, value] = part.dataset.when.split("="), field = $(`[name="${name}"]`);
  const show = () => { part.hidden = field.value !== value; };
  field.addEventListener("change", show);
  show();
});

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
const logo = $("[data-logo] input[type=file]");
logo?.addEventListener("change", () => {
  const file = logo.files[0], box = $("[data-logo]");
  if (!file) return;
  const picture = Object.assign(new Image(), { src: URL.createObjectURL(file), alt: "The logo you chose" });
  $(".ac-logo > :first-child", box).replaceWith(picture);
  $("[data-says]", box).textContent = `${file.name}. Save to keep it.`;
});
all("[data-drop]").forEach(drop => {
  const input = $("input[type=file]", drop);
  const send = () => { if (input.files.length) { $("[data-says]", drop).textContent = "Uploading"; drop.submit(); } };
  input.addEventListener("change", send);
  for (const type of ["dragenter", "dragover"]) drop.addEventListener(type, e => { e.preventDefault(); drop.classList.add("is-over"); });
  for (const type of ["dragleave", "drop"]) drop.addEventListener(type, () => drop.classList.remove("is-over"));
  drop.addEventListener("drop", e => { e.preventDefault(); input.files = e.dataTransfer.files; send(); });
});
const color = $("[data-color]");
color?.addEventListener("input", () => {
  $("[data-own-color]").checked = true;
  $("[data-card] .mx-card")?.style.setProperty("--c", color.value);
});
