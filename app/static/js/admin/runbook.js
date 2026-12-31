// SPDX-License-Identifier: AGPL-3.0-or-later
// The run book (templates/runbook/): the rows of an account's page, and a
// question before anything that looks like a password is saved. The server
// asks too (routes/runbook.py).

// ———— Rows of fields: someone new who can sign in, a service ————

/** Add a row from the template a button names, to the list of that name. */
function addRow(button) {
  const kind = button.dataset.rowAdd;
  const row = document.getElementById(kind).content.firstElementChild.cloneNode(true);
  button.form.querySelector(`[data-rows="${kind}"]`).append(row);
  row.querySelector("select, input:not([type=hidden])").focus();
}
/** Take a row off. A service that exists is deleted when the page is saved. */
function removeRow(button) {
  const { form } = button, rows = button.closest("[data-rows]"), row = button.closest(".rb-person, .rb-factor");
  const id = row.querySelector("[name=service_id]")?.value;
  if (id) form.append(Object.assign(document.createElement("input"), { type: "hidden", name: "service_gone", value: id }));
  row.remove();
  form.querySelector(`[data-row-add="${rows.dataset.rows}"]`).focus();
}
document.addEventListener("click", e => {
  const add = e.target.closest("[data-row-add]"), remove = e.target.closest("[data-row-remove]");
  if (add) addRow(add);
  if (remove) removeRow(remove);
});

// A two-factor method shows the icon of its kind, and asks for what goes with it.
document.addEventListener("change", e => {
  if (!e.target.matches("[name=factor_kind]")) return;
  const row = e.target.closest(".rb-factor"), detail = row.querySelector("[name=factor_detail]");
  row.dataset.kind = e.target.value;
  detail.placeholder = e.target.selectedOptions[0].dataset.hint;
  detail.setAttribute("aria-label", detail.placeholder);
});

// ———— Choosing who can sign in from those who are known ————

// A hidden box says who can sign in: ticked, their row shows (34-run-book.css),
// and otherwise they are in the menu.
document.addEventListener("click", e => {
  const pick = e.target.closest("[data-pick]"), unpick = e.target.closest("[data-unpick]");
  const id = pick?.dataset.pick || unpick?.dataset.unpick;
  if (!id) return;
  document.getElementById(id).click();
  document.querySelector(`[data-pick="${id}"]`).hidden = Boolean(pick);
  document.querySelector(pick ? `[data-unpick="${id}"]` : ".rb-pick [data-row-menu-btn]").focus();
});

/** Leave in the menu whoever has every word that was typed. */
function findPerson(field) {
  const words = field.value.toLowerCase().split(/\s+/), menu = field.closest(".rb-pick");
  const items = [...menu.querySelectorAll(".row-menu-item:not([hidden])")];
  for (const item of items) {
    item.classList.toggle("is-out", !words.every(word => item.dataset.find.includes(word)));
  }
  const found = items.filter(item => !item.classList.contains("is-out"));
  menu.querySelector(".rb-nobody").textContent = found.length ? "" : "Nobody matches.";
  return found;
}
document.addEventListener("row-menu:open", e => {
  const field = e.target.querySelector("[data-find-person]");
  if (!field) return;
  field.value = "";
  findPerson(field);
  // Not on a touch screen, where the keyboard would cover the list.
  if (matchMedia("(hover: hover)").matches) field.focus({ preventScroll: true });
});
document.addEventListener("input", e => {
  if (e.target.matches("[data-find-person]")) findPerson(e.target);
});
document.addEventListener("keydown", e => {
  if (e.key !== "Enter" || !e.target.matches("[data-find-person]")) return;
  e.preventDefault(); // it would send the form
  if (e.target.value.trim()) findPerson(e.target)[0]?.click();
});

// ———— Adding a person TS Pro knows already ————

/** Fill in what TS Pro knows about whoever was chosen. A field they have
    nothing for keeps what was typed there. */
function fillIn({ form }, known) {
  for (const [name, value] of Object.entries(known)) {
    const field = form.elements[name];
    if (!value && field.value !== field.dataset.filled) continue;
    field.value = field.dataset.filled = value;
    field.dispatchEvent(new Event("input", { bubbles: true }));
  }
}
let member = ""; // the Intergroup member who was chosen and is no TS Pro user

/** Someone is linked to the user with their email address, chosen or typed.
    Say so where the menu was, or else which Intergroup member was chosen. */
function showLinked(form) {
  const linked = form.querySelector(".rb-linked");
  if (!linked) return;
  const email = form.elements.email.value.trim().toLowerCase();
  const user = email && [...form.querySelectorAll("[data-user]")].find(item => JSON.parse(item.dataset.fill).email.toLowerCase() === email);
  const names = { user: user ? user.dataset.user : "", member: user ? "" : member };
  linked.hidden = !(names.user || names.member);
  form.querySelector(".rb-pick").hidden = !linked.hidden;
  for (const label of linked.querySelectorAll("[data-linked]")) {
    label.hidden = !names[label.dataset.linked];
    label.querySelector("span").textContent = names[label.dataset.linked];
  }
}
function link(item) {
  const known = JSON.parse(item.dataset.fill);
  member = item.dataset.user ? "" : known.name;
  fillIn(item, known);
  showLinked(item.form);
  item.form.querySelector("[data-unfill]").focus();
}
function unlink(button) {
  const { email } = button.form.elements;
  // The address of a user is the link, even when it was typed.
  if (!button.form.querySelector("[data-linked=user]").hidden) email.dataset.filled = email.value;
  member = "";
  fillIn(button, { name: "", role: "", email: "", phone: "" });
  showLinked(button.form);
  button.form.querySelector(".rb-pick [data-row-menu-btn]").focus();
}
document.addEventListener("click", e => {
  const item = e.target.closest("[data-fill]"), remove = e.target.closest("[data-unfill]");
  if (item) link(item);
  if (remove) unlink(remove);
});
document.addEventListener("input", e => {
  if (e.target.name === "email" && e.target.form) showLinked(e.target.form);
});
window.tspOnEachPage(() => {
  member = "";
  document.querySelectorAll("#rb-person-form").forEach(showLinked);
});

// ———— What a card has, and what a payment app has ————

document.addEventListener("change", e => {
  if (!e.target.matches("[data-pay-kind]")) return;
  const kind = e.target.selectedOptions[0].parentElement.label, sets = [...e.target.form.querySelectorAll("[data-pay]")];
  const shown = sets.find(set => set.dataset.pay === kind), hidden = sets.find(set => set !== shown);
  if (!shown.disabled) return;
  shown.querySelector("[name=holder]").value = hidden.querySelector("[name=holder]").value;
  for (const set of sets) set.hidden = set.disabled = set !== shown;
});

/** The date on a card as MM/YY while it is typed: the slash goes in after the
    month, and a month of one digit gets its zero. */
function asOnCard(typed) {
  const [, month, slash, year] = typed.match(/^(\d{0,2})\s*([/-]?)\D*(\d{0,4})/);
  if (month > 12) return `0${month[0]}/${month[1]}${year}`; // 13 to 19: January, then the year
  if (month.length === 2) return `${month}/${year}`;
  return month > 1 || (month > 0 && slash) ? `0${month}/${year}` : month;
}
document.addEventListener("input", e => {
  const field = e.target;
  // Not while something is taken out or changed in the middle.
  if (!field.matches("[data-card-date]") || e.inputType?.startsWith("delete") || field.selectionEnd < field.value.length) return;
  field.value = asOnCard(field.value);
});

// ———— Passwords ————

async function looksSecret(form) {
  const answer = await fetch(form.dataset.secretCheck, { method: "POST", body: new FormData(form), credentials: "same-origin" });
  if (!answer.ok) throw new Error("The text couldn't be checked for passwords. Try again.");
  return (await answer.json()).found;
}
/** Whether the form may be saved: it holds no password, or someone says so. */
async function maySave(form) {
  form.elements.not_secret.value = "";
  const found = await looksSecret(form);
  if (!found.length) return true;
  const sure = await window.tspConfirm({
    title: "Is this a password or a card number?",
    message: `“${found[0].slice(0, 80)}”${found.length > 1 ? ` and ${found.length - 1} more` : ""}. Every admin can read the run book, and so can anyone with a backup of it. Keep those in your password manager, and write here where they are. Of a card, the last four digits are enough.`,
    confirmLabel: "No, save it",
    tone: "neutral",
  });
  if (sure) form.elements.not_secret.value = "1";
  return sure;
}
function guard(form) {
  if (form.__guarded) return;
  form.__guarded = true;
  // The yellow bar saves a procedure that exists (content_editor.js).
  form.__editorBeforeSave = async () => {
    if (!await maySave(form)) throw new Error("Not saved. Take the password or card number out first.");
  };
  form.addEventListener("editor:saved", () => { form.elements.not_secret.value = ""; });
  form.addEventListener("submit", async e => {
    if (form.dataset.checked) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    try {
      if (!await maySave(form)) return;
    } catch (problem) {
      window.tspShowToast?.(problem.message, "error");
      return;
    }
    form.dataset.checked = "1";
    form.requestSubmit(e.submitter?.form === form ? e.submitter : undefined);
  }, true);
}
// Again on a page the side list brings in (page-swap.js).
window.tspOnEachPage(() => document.querySelectorAll("form[data-secret-check]").forEach(guard));
