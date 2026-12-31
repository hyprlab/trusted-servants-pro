// The page of a password link: first the password to save, then the field that
// takes it back. Without this script both show at once.
const box = document.querySelector("[data-new-password]");
const steps = { save: box.querySelector("[data-step=save]"), check: box.querySelector("[data-step=check]") };
const [saved, back] = [box.querySelector("[data-saved]"), box.querySelector("[data-back]")];
const [title, field] = [document.querySelector("h1"), steps.check.elements.password];

function show(name) {
  for (const [key, part] of Object.entries(steps)) part.hidden = key !== name;
  title.textContent = name === "save" ? "Save your new password" : "Check that you saved it";
}

saved.hidden = back.hidden = false;
back.addEventListener("click", () => show("save"));
saved.addEventListener("click", () => {
  show("check");
  field.focus();
});
box.querySelector("[data-show]").addEventListener("change", (e) => {
  field.type = e.target.checked ? "text" : "password";
});

// The site checks it too, but would then have to show another password.
field.addEventListener("input", () => field.setCustomValidity(""));
steps.check.addEventListener("submit", (e) => {
  if (field.value.trim() === box.dataset.newPassword) return;
  e.preventDefault();
  field.setCustomValidity("That isn't the password you were shown. Check capital letters and hyphens.");
  field.reportValidity();
});
show("save");
