/* Settings > Email Alerts (email_alerts.html). In Settings the sidebar's yellow
   bar saves the list; on its own the page keeps its button. */
const form = document.querySelector(".alerts-form"), pane = window.tspSettingsPane;

async function save() {
  const reply = await fetch(form.action, {
    method: "POST", body: new FormData(form), credentials: "same-origin", headers: { "X-Requested-With": "fetch" },
  });
  if (!reply.ok) throw new Error("HTTP " + reply.status);
  // What the groups get, and who gets an email with nobody chosen, may have changed.
  setTimeout(() => location.reload(), 400);
}
if (pane?.attached) {
  const changed = () => pane.dirty("alerts", true, save);
  form.querySelector("button[type=submit]").hidden = true;
  form.addEventListener("input", changed);
  form.addEventListener("submit", e => { e.preventDefault(); changed(); });
}
// A group that is suggested opens with its name filled in.
document.addEventListener("click", e => {
  const opener = e.target.closest("[data-group-name]");
  if (opener) document.querySelector("#alert-group-new [name=name]").value = opener.dataset.groupName;
});
