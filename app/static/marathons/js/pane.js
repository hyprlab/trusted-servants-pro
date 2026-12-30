/* The account pages' dialogs. A dialog.ac-dialog is a side pane: it stands
   beside the page, which moves over for it (html.has-pane, account.css) and
   stays usable. In TS Pro admin it takes the place of the admin's own panes
   (static/js/admin/side-pane.js). In a window up to 1080px wide it covers
   the page. A question, .ac-ask, is a small pop-up. */
import { $ } from "./dom.js";

const roomy = matchMedia("(min-width: 1081px)");
let pane = null; // the one open beside the page
let opener = null;
let giveBack = () => document.documentElement.classList.remove("has-pane");

function makeRoom() {
  const host = window.tspAdmin?.makeRoom;
  if (host) giveBack = host(() => pane?.close());
  else document.documentElement.classList.add("has-pane");
}
function open(dialog, from) {
  if (dialog.open) return;
  if (dialog.matches(".ac-ask") || !roomy.matches) { dialog.showModal(); return; }
  pane?.close();
  pane = dialog;
  opener = from;
  makeRoom();
  dialog.show();
}
// "close" bubbles nowhere, so it is caught on its way down.
document.addEventListener("close", e => {
  if (e.target !== pane) return;
  pane = null;
  giveBack();
  opener?.focus({ preventScroll: true });
}, true);
document.addEventListener("click", e => {
  const from = e.target.closest("[data-open]");
  if (from) {
    const menu = from.closest("details");
    menu?.removeAttribute("open");
    open($("#" + from.dataset.open), menu?.querySelector("summary") ?? from);
  }
  if (e.target.closest("[data-close]") || e.target.matches("dialog:modal")) e.target.closest("dialog")?.close();
});
// The browser closes what is modal itself.
document.addEventListener("keydown", e => {
  if (e.key === "Escape" && !e.defaultPrevented && !$("dialog:modal")) pane?.close();
});
