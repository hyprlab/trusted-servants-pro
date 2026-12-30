// SPDX-License-Identifier: AGPL-3.0-or-later
// The run book (templates/runbook/): one side pane for each kind of entry,
// filled in from the button that opens it, and a question before anything
// that looks like a password is saved. The server asks too (routes/runbook.py).

// ———— The side panes ————

/** Tick the boxes of the records with these ids. */
function tick(form, name, ids) {
  for (const box of form.querySelectorAll(`[type=checkbox][name="${name}"]`)) box.checked = ids.includes(Number(box.value));
}
function open(button) {
  const pane = document.getElementById(button.dataset.recordOpen), form = pane.querySelector("form");
  const title = pane.querySelector("[data-new]");
  form.reset();
  form.action = button.dataset.action;
  form.elements.row.value = button.dataset.row || "";
  form.elements.not_secret.value = "";
  title.textContent = button.dataset.heading || title.dataset.new;
  const { people = [], ...fields } = JSON.parse(button.dataset.record);
  for (const [name, value] of Object.entries(fields)) {
    if (Array.isArray(value)) tick(form, name, value);
    else form.elements[name].value = value;
  }
  showPeople(form, people);
  window.tspAdmin.openModal(pane.id);
}
document.addEventListener("click", e => {
  const button = e.target.closest("[data-record-open]");
  if (button) open(button);
});

// ———— Who can sign in: a row of fields for each person ————

function addPerson(list, person = {}) {
  const row = document.getElementById("rb-person").content.firstElementChild.cloneNode(true);
  for (const name of ["id", "name", "email", "phone"]) row.querySelector(`[name=person_${name}]`).value = person[name] ?? "";
  row.querySelector("[data-has-left]").hidden = !person.has_left;
  list.append(row);
  return row;
}
/** The people of an entry, or an empty row to start with. */
function showPeople(form, people) {
  const list = form.querySelector("[data-people]");
  if (!list) return;
  list.replaceChildren();
  for (const person of people.length ? people : [{}]) addPerson(list, person);
}
document.addEventListener("click", e => {
  const add = e.target.closest("[data-person-add]"), remove = e.target.closest("[data-person-remove]");
  if (add) addPerson(add.form.querySelector("[data-people]")).querySelector("[name=person_name]").focus();
  if (remove) {
    const form = remove.form;
    remove.closest(".rb-person").remove();
    form.querySelector("[data-person-add]").focus();
  }
});
// Someone who is under another account already: the rest is known too.
document.addEventListener("input", e => {
  if (e.target.name !== "person_name") return;
  const known = [...e.target.list.options].find(o => o.value === e.target.value);
  if (!known) return;
  for (const name of ["email", "phone"]) {
    const field = e.target.closest(".rb-person").querySelector(`[name=person_${name}]`);
    field.value ||= known.dataset[name];
  }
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
    title: "Is this a password?",
    message: `“${found[0].slice(0, 80)}”${found.length > 1 ? ` and ${found.length - 1} more` : ""}. Every admin can read the run book, and so can anyone with a backup of it. Keep passwords in your password manager, and write here where they are.`,
    confirmLabel: "No, save it",
    tone: "neutral",
  });
  if (sure) form.elements.not_secret.value = "1";
  return sure;
}
for (const form of document.querySelectorAll("form[data-secret-check]")) {
  // The yellow bar saves a procedure that exists (content_editor.js).
  form.__editorBeforeSave = async () => {
    if (!await maySave(form)) throw new Error("Not saved. Take the password out first.");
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
