/* Fields for a web address (the `link` macro of _fields.html): on leaving
   one, https:// goes in front when it is missing, and an address that can't
   be one is said to be wrong. The server checks the same (links.py). */
import { complain, settle } from "./dom.js";

const CHAR = "[^\\s!-/:-@\\[-`{-~]", LABEL = `${CHAR}(?:(?:${CHAR}|-)*${CHAR})?`;
const LAST = "(?:xn--[a-z0-9-]+|[^\\s!-@\\[-`{-~]{2,})";
const ADDRESS = new RegExp(`^(https?)://((?:${LABEL}\\.)+${LAST})((?::\\d{1,5})?(?:[/?#][^\\s\\\\]*)?)$`, "i");

function tidy(typed) {
  let value = typed.trim();
  if (!value) return "";
  if (!/^[a-z][a-z0-9+.-]*:(?!\d)/i.test(value)) value = "https://" + value.replace(/^\/+/, "");
  const found = ADDRESS.exec(value);
  return found && `${found[1].toLowerCase()}://${found[2].toLowerCase()}${found[3]}`;
}

document.addEventListener("input", e => { if (e.target.matches("input[data-link]") && tidy(e.target.value) !== null) settle(e.target); });
document.addEventListener("change", e => {
  const input = e.target;
  if (!input.matches("input[data-link]")) return;
  const value = tidy(input.value);
  settle(input);
  if (value === null) complain(input, input.dataset.link); else input.value = value;
});
