// SPDX-License-Identifier: AGPL-3.0-or-later
// The icon chooser, from Tiles (github.com/hyprlab/tiles): one search over the
// app logos, Iconify's sets and the uploads (runbook/_icon_chooser.html).
// window.tspChooseIcon({ current, onChoose }) opens it.

const dialog = document.getElementById("icon-chooser");
const $ = name => dialog.querySelector(`[data-ic-${name}]`);
const query = $("query"), results = $("results"), blank = $("blank"), status = $("status"), tint = $("tint"), color = $("color");
const tabs = [...dialog.querySelectorAll("[data-ic-in]")];
const PLACES = {
  all: ["Search every icon", "App logos, Material, Font Awesome, your uploads and 200,000 more from Iconify."],
  logos: ["Search app logos"],
  mdi: ["Search Material", "7,000 plain symbols, in any color."],
  fa: ["Search Font Awesome", "The free solid, regular and brand sets."],
  iconify: ["Search Iconify", "Over 200,000 icons from 150 sets."],
  uploads: ["Search your uploads"],
};
const IDEAS = ["mail", "phone", "bank", "calendar", "cloud", "camera"];
const AT_ONCE = 48; // drawings asked for in one request

let place = "all", current = "", onChoose = () => {}, opener = null;
let turn = 0, timer = null; // only the latest search may draw
const drawings = new Map(); // ref -> drawing, or null when there is none

const make = (tag, props = {}, ...children) => {
  const el = Object.assign(document.createElement(tag), props);
  el.append(...children);
  return el;
};
const count = n => `${n.toLocaleString()} icon${n === 1 ? "" : "s"}`;

// ———— Drawing what is in view ————

let waiting = new Set();
async function drawWaiting() {
  const cells = [...waiting];
  waiting = new Set();
  for (let at = 0; at < cells.length; at += AT_ONCE) {
    const some = cells.slice(at, at + AT_ONCE);
    const answer = await fetch("/tspro/runbook/icons/draw", {
      method: "POST", credentials: "same-origin", body: new URLSearchParams(some.map(cell => ["ref", cell.dataset.ref])),
    }).then(r => (r.ok ? r.json() : {}), () => ({}));
    for (const cell of some) drawings.set(cell.dataset.ref, answer[cell.dataset.ref] || null);
    some.forEach(paint);
  }
}
const inView = new IntersectionObserver(entries => {
  for (const { isIntersecting, target } of entries) {
    if (!isIntersecting) continue;
    inView.unobserve(target);
    if (drawings.has(target.dataset.ref)) { paint(target); continue; }
    if (!waiting.size) setTimeout(drawWaiting, 30);
    waiting.add(target);
  }
}, { root: results, rootMargin: "200px" });

/** An icon that can't be drawn leaves; an upload stays, to be deleted. */
function paint(cell) {
  const drawn = drawings.get(cell.dataset.ref), plate = cell.querySelector(".icon-plate");
  cell.classList.remove("is-waiting");
  if (!drawn && !cell.dataset.upload) { cell.remove(); return; }
  if (!drawn) return;
  plate.innerHTML = drawn.html; // cleaned by the server (icon_library/drawing.py)
  plate.dataset.shade = drawn.shade;
  colorIn(cell);
}
const takesColor = cell => Boolean(cell.querySelector(".icon-plate > svg"));
const refOf = cell => cell.dataset.ref + (tint.checked && takesColor(cell) ? color.value : "");
function colorIn(cell) {
  if (takesColor(cell)) cell.querySelector(".icon-plate > svg").style.color = tint.checked ? color.value : "";
  cell.classList.toggle("is-current", refOf(cell) === current);
}

// ———— Searching ————

function usePlace(to) {
  place = to;
  for (const tab of tabs) {
    const on = tab.dataset.icIn === to;
    tab.setAttribute("aria-selected", on);
    tab.setAttribute("aria-current", on);
    tab.tabIndex = on ? 0 : -1;
  }
  query.placeholder = PLACES[to][0];
  search();
}
function showBlank(text, ideas = []) {
  results.replaceChildren();
  results.hidden = true;
  blank.hidden = false;
  status.textContent = "";
  const buttons = ideas.map(([label, onclick]) => make("button", { type: "button", className: "btn btn-sm", textContent: label, onclick }));
  blank.replaceChildren(make("p", { textContent: text }), make("div", { className: "ic-ideas" }, ...buttons));
}
function cellFor(icon) {
  const cell = make("div", { className: "ic-cell is-waiting", title: icon.label, tabIndex: 0 },
    make("span", { className: "icon-plate" }), make("span", { className: "ic-name", textContent: icon.label }));
  cell.setAttribute("role", "button");
  cell.dataset.ref = icon.ref;
  if (place === "all") cell.append(make("span", { className: "ic-from", textContent: icon.from }));
  if (icon.upload) {
    cell.dataset.upload = icon.upload;
    const gone = make("button", { type: "button", className: "ic-delete", textContent: "×", title: "Delete this upload" });
    gone.setAttribute("aria-label", `Delete ${icon.label}`);
    cell.append(gone);
  }
  inView.observe(cell);
  return cell;
}
function nothing(typed) {
  if (place === "uploads" && !typed) showBlank("Nothing uploaded yet. Drop PNG or SVG files here.");
  else showBlank(`Nothing matches “${typed}”.`, place === "all" ? [] : [["Look everywhere", () => usePlace("all")]]);
}
async function search() {
  clearTimeout(timer);
  const mine = ++turn, typed = query.value.trim();
  if (!typed && PLACES[place][1]) {
    showBlank(PLACES[place][1], IDEAS.map(word => [word, () => { query.value = word; search(); }]));
    return;
  }
  status.textContent = "Searching";
  const url = `${dialog.dataset.searchUrl}?${new URLSearchParams({ q: typed, in: place })}`;
  const found = await fetch(url, { credentials: "same-origin" }).then(r => (r.ok ? r.json() : null), () => null);
  if (mine !== turn) return;
  if (!found) { showBlank("The search didn't finish.", [["Try again", search]]); return; }
  if (!found.icons.length && !found.problem) { nothing(typed); return; }
  blank.hidden = true;
  results.hidden = false;
  results.scrollTop = 0;
  inView.disconnect();
  results.replaceChildren(...found.icons.map(cellFor));
  status.textContent = found.problem || (found.count > found.icons.length
    ? `${found.icons.length} of ${count(found.count)}. Type to narrow them down.` : count(found.icons.length));
}

// ———— Choosing ————

function close() {
  window.tspAdmin.closeModal(dialog);
  opener?.focus();
}
function pick(cell) {
  const drawn = drawings.get(cell.dataset.ref);
  if (!drawn) return;
  const inColor = takesColor(cell) ? { ...drawn, html: cell.querySelector(".icon-plate").innerHTML } : drawn;
  onChoose(refOf(cell), inColor);
  close();
}
results.addEventListener("click", e => {
  const cell = e.target.closest(".ic-cell");
  if (e.target.closest(".ic-delete")) remove(cell);
  else if (cell) pick(cell);
});
results.addEventListener("keydown", e => {
  if (!e.target.matches(".ic-cell")) return;
  if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(e.target); return; }
  const all = [...results.children], across = all.filter(cell => cell.offsetTop === all[0].offsetTop).length;
  const step = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: across, ArrowUp: -across }[e.key];
  if (!step) return;
  e.preventDefault();
  (all[Math.min(all.indexOf(e.target) + step, all.length - 1)] || query).focus();
});
dialog.addEventListener("click", e => {
  const plain = e.target.closest("[data-ic-pick]"), tab = e.target.closest("[data-ic-in]");
  if (plain) { onChoose(plain.dataset.icPick); close(); }
  if (tab) usePlace(tab.dataset.icIn);
});
dialog.querySelector(".ic-rail").addEventListener("keydown", e => {
  const step = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key];
  if (!step) return;
  e.preventDefault();
  const next = tabs[(tabs.findIndex(tab => tab.dataset.icIn === place) + step + tabs.length) % tabs.length];
  usePlace(next.dataset.icIn);
  next.focus();
});
query.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(search, 250); });
query.addEventListener("keydown", e => {
  if (e.key === "Enter") { e.preventDefault(); search(); }
  if (e.key === "ArrowDown" && results.firstElementChild) { e.preventDefault(); results.firstElementChild.focus(); }
});
const recolor = () => { color.disabled = !tint.checked; for (const cell of results.children) colorIn(cell); };
tint.addEventListener("change", recolor);
color.addEventListener("input", recolor);

// ———— Uploads ————

async function upload(files) {
  const wanted = [...files].filter(file => /\.(png|svg)$/i.test(file.name));
  const say = window.tspShowToast;
  if (!wanted.length) { say("Icons can be PNG or SVG files.", "error"); return; }
  for (const file of wanted) {
    const body = new FormData();
    body.append("icon", file);
    const answer = await fetch(dialog.dataset.uploadUrl, { method: "POST", body, credentials: "same-origin" }).then(r => r.json(), () => ({}));
    if (!answer.ok) say(`${file.name}: ${answer.error || "The upload failed"}`, "error");
  }
  query.value = "";
  usePlace("uploads");
}
async function remove(cell) {
  const sure = await window.tspConfirm({
    title: `Delete ${cell.title}?`, message: "Whatever uses this icon loses it, the website included.", confirmLabel: "Delete", tone: "danger",
  });
  if (!sure) return;
  const url = dialog.dataset.deleteUrl.replace("/0/", `/${cell.dataset.upload}/`);
  const answer = await fetch(url, { method: "POST", credentials: "same-origin" }).catch(() => null);
  if (answer?.ok) search();
  else window.tspShowToast("The icon couldn't be deleted.", "error");
}
$("upload").addEventListener("change", e => { upload(e.target.files); e.target.value = ""; });
const main = dialog.querySelector(".ic-main"), drop = $("drop");
const hasFiles = e => [...(e.dataTransfer?.types || [])].includes("Files");
main.addEventListener("dragover", e => { if (hasFiles(e)) { e.preventDefault(); drop.hidden = false; } });
main.addEventListener("dragleave", e => { if (!main.contains(e.relatedTarget)) drop.hidden = true; });
main.addEventListener("drop", e => {
  if (!hasFiles(e)) return;
  e.preventDefault();
  drop.hidden = true;
  upload(e.dataTransfer.files);
});

window.tspChooseIcon = options => {
  opener = document.activeElement;
  ({ current, onChoose } = options);
  const [base, shade] = current.split("#");
  tint.checked = Boolean(shade);
  if (shade) color.value = `#${shade}`;
  color.disabled = !shade;
  // The one it has and others like it, unless it is an upload.
  query.value = /^(custom:|none$|$)/.test(base) ? "" : base.split(":")[1].replaceAll("-", " ");
  window.tspAdmin.openModal(dialog.id);
  usePlace("all");
  query.focus();
  query.select();
};
