/* The Online part of the editor's Where tab (online_fields in _fields.html):
   the platform follows the link that is pasted, and the fields follow the
   platform. The server finds the platform the same way (platforms.py). */
import { $, all, settle } from "./dom.js";

const choices = () => all('input[name="platform"]');
const about = radio => JSON.parse(radio.dataset.about);
/** Whether the platform was clicked, for a link that doesn't say. */
const byHand = () => "byHand" in $("#f-online_url").dataset;

function show(radio) {
  const its = about(radio), input = $("#f-online_url"), field = input.closest(".ac-field");
  settle(input);
  $("label", field).textContent = its.link;
  $(".ac-help", field).textContent = its.help;
  input.placeholder = its.like;
  input.dataset.link = its.wrong;
  all("[data-with]").forEach(part => { part.hidden = !its.fields.includes(part.dataset.with); });
}
function parse(typed) {
  try { return new URL(/^https?:/i.test(typed) ? typed : `https://${typed}`); } catch { return null; }
}
function isAt(url, place) {
  const [host, path] = place.split("/");
  return (url.hostname === host || url.hostname.endsWith(`.${host}`)) &&
    (!path || url.pathname.toLowerCase().startsWith(`/${path}`));
}
/** The platform a link belongs to, or undefined while it isn't one yet. */
function found(typed) {
  const url = parse(typed.trim());
  if (!url?.hostname.includes(".")) return undefined;
  const list = choices(), known = list.find(r => about(r).hosts.some(h => isAt(url, h)));
  if (known || byHand()) return known;
  return list.find(r => about(r).path && new RegExp(about(r).path).test(url.pathname));
}

document.addEventListener("input", e => {
  if (e.target.name !== "online_url") return;
  const radio = found(e.target.value);
  if (radio && !radio.checked) { radio.checked = true; show(radio); }
});
document.addEventListener("change", e => {
  if (e.target.name === "platform") { $("#f-online_url").dataset.byHand = ""; show(e.target); return; }
  // A whole link that is none of theirs, so it isn't the one ticked either.
  if (e.target.name !== "online_url" || byHand() || !e.target.value.trim() || found(e.target.value)) return;
  const other = choices().find(r => r.value === "other"), now = choices().find(r => r.checked);
  if (now && now !== other && e.target.value !== e.target.defaultValue) { other.checked = true; show(other); }
});
