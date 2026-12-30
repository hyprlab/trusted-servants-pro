// SPDX-License-Identifier: AGPL-3.0-or-later
// The run book (templates/runbook/): one side pane for each kind of entry,
// filled in from the button that opens it, and a question before anything
// that looks like a password is saved. The server asks too (routes/runbook.py).

// ———— The side panes ————

/** Put a stored value in a field, or tick the boxes it names. */
function setField(form, name, value) {
  const boxes = form.querySelectorAll(`[type=checkbox][name="${name}"]`);
  if (boxes.length) boxes.forEach(box => { box.checked = value.map(String).includes(box.value); });
  else if (form.elements[name]) form.elements[name].value = value;
}
function open(button) {
  const pane = document.getElementById(button.dataset.recordOpen), form = pane.querySelector("form");
  const title = pane.querySelector("[data-new]");
  form.reset();
  form.action = button.dataset.action;
  form.elements.row.value = button.dataset.row || "";
  form.elements.not_secret.value = "";
  title.textContent = button.dataset.heading || title.dataset.new;
  for (const [name, value] of Object.entries(JSON.parse(button.dataset.record))) setField(form, name, value);
  window.tspAdmin.openModal(pane.id);
}
document.addEventListener("click", e => {
  const button = e.target.closest("[data-record-open]");
  if (button) open(button);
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
