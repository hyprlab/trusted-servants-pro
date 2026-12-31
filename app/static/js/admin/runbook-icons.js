// SPDX-License-Identifier: AGPL-3.0-or-later
// The icons of the run book's accounts and services. One follows the name and
// the sign-in page while they are typed, until another is chosen
// (icon-chooser.js). A service that has none shows that of its account.
// The server says which icon goes with a name (app/icon_library/).

const BASE = "/tspro/runbook/icons/";

async function ask(what, fields) {
  const answer = await fetch(BASE + what, { method: "POST", body: new URLSearchParams(fields), credentials: "same-origin" });
  if (!answer.ok) throw new Error(`HTTP ${answer.status}`);
  return answer.json();
}
/** Put a drawing on its plate. */
function paint(plate, drawn) {
  plate.innerHTML = drawn.html; // cleaned by the server (icon_library/drawing.py)
  plate.dataset.shade = drawn.shade;
  delete plate.dataset.draw;
}

// ———— Icons the server had to download first ————

async function drawWaiting() {
  const plates = [...document.querySelectorAll(".icon-plate[data-draw]")], refs = [...new Set(plates.map(p => p.dataset.draw))].slice(0, 60);
  if (!refs.length) return;
  const drawn = await ask("draw", refs.map(ref => ["ref", ref])).catch(() => ({}));
  for (const plate of plates) if (drawn[plate.dataset.draw]) paint(plate, drawn[plate.dataset.draw]);
}
window.tspOnEachPage(drawWaiting);

// ———— The icon of an account or a service while it is edited ————

const plateOf = field => field.querySelector(".icon-plate");
const choiceOf = field => field.querySelector("input[type=hidden]");

/** Show an icon, `{ ref, drawn }`, or the plain one without it. */
function show(field, icon) {
  field.dataset.ref = icon?.ref || "";
  if (icon?.drawn) paint(plateOf(field), icon.drawn);
  else paint(plateOf(field), { html: field.querySelector("template").innerHTML, shade: "" });
  if (field.dataset.iconField === "account") field.closest("form").querySelectorAll("[data-inherits]").forEach(inherit);
}
/** A service without an icon of its own takes that of the account. */
function inherit(service) {
  const account = service.closest("form").querySelector('[data-icon-field="account"]');
  service.dataset.inherits = "";
  const html = plateOf(account).innerHTML;
  show(service, account.dataset.ref && { ref: account.dataset.ref, drawn: { html, shade: plateOf(account).dataset.shade } });
}

const asked = new WeakMap(); // the last question for each field: only its answer counts

async function follow(field) {
  const turn = {}, { form } = choiceOf(field), isService = field.dataset.iconField === "service";
  asked.set(field, turn);
  const name = isService ? field.closest(".rb-person").querySelector("[name=service_name]") : form.elements.name;
  const found = await ask("match", { name: name.value, ...(!isService && { url: form.elements.url.value }) }).catch(() => null);
  if (!found || asked.get(field) !== turn || choiceOf(field).value) return;
  if (isService && !found.drawn) { inherit(field); return; }
  delete field.dataset.inherits;
  show(field, found.drawn && found);
}
const waits = new WeakMap();
document.addEventListener("input", e => {
  if (!e.target.matches("[name=name], [name=url], [name=service_name]")) return;
  const field = (e.target.closest(".rb-person") || e.target.form)?.querySelector("[data-icon-field]");
  if (!field || choiceOf(field).value) return;
  clearTimeout(waits.get(field));
  waits.set(field, setTimeout(follow, 350, field));
});

/** Take what was chosen: an icon, "none", or "" to follow the name again. */
function choose(field, ref, drawn) {
  asked.set(field, {});
  const choice = choiceOf(field);
  choice.value = ref;
  delete field.dataset.inherits;
  if (ref) show(field, drawn && { ref, drawn });
  else follow(field);
  choice.dispatchEvent(new Event("input", { bubbles: true }));
}
document.addEventListener("click", e => {
  // A new service (runbook.js has added its row) starts with that of the account.
  if (e.target.closest('[data-row-add="rb-service"]')) document.querySelectorAll("#rb-account-form [data-inherits]").forEach(inherit);
  const field = e.target.closest(".rb-icon-btn")?.closest("[data-icon-field]");
  if (field) window.tspChooseIcon({ current: choiceOf(field).value || field.dataset.ref, onChoose: (ref, drawn) => choose(field, ref, drawn) });
});
