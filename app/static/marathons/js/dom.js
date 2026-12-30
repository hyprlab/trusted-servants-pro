/* Small helpers the Marathon website's scripts share. */
export const $ = (sel, root = document) => root.querySelector(sel);
export const all = (sel, root = document) => Array.from(root.querySelectorAll(sel));

let toastTimer;
/** Say something small at the bottom of the page for a moment: in TS Pro
    admin, the way its other screens do. */
export function say(text, bad = false) {
  if (window.tspShowToast) return window.tspShowToast(text, bad ? "error" : "");
  const box = $("[data-mx-toast]");
  box.textContent = text;
  box.classList.add("is-on");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => box.classList.remove("is-on"), bad ? 6000 : 2200);
}

export const LOST = "That didn't reach the site. Check your connection and try again. Your changes are still here.";

/** Post JSON, or a form's data, and get the site's answer. */
export async function ask(url, csrf, body) {
  const form = body instanceof FormData, headers = { "X-CSRFToken": csrf };
  if (!form) headers["Content-Type"] = "application/json";
  try {
    return await (await fetch(url, { method: "POST", headers, body: form ? body : JSON.stringify(body) })).json();
  } catch {
    return { ok: false, error: LOST };
  }
}

/** Say what is wrong with a field, under it. */
export function complain(input, text) {
  settle(input);
  const field = input.closest(".ac-field"), help = $(".ac-help", field);
  const line = Object.assign(document.createElement("p"), { className: "ac-problem", id: `${input.name}-problem`, textContent: text });
  line.setAttribute("role", "alert");
  if (help) help.before(line); else field.append(line);
  field.classList.add("has-problem");
  input.setAttribute("aria-invalid", "true");
  input.setAttribute("aria-describedby", `${line.id} ${input.getAttribute("aria-describedby") ?? ""}`.trim());
}
/** Take that back. */
export function settle(input) {
  const field = input.closest(".ac-field"), line = $(".ac-problem", field);
  if (!line) return;
  line.remove();
  field.classList.remove("has-problem");
  all("[aria-invalid]", field).forEach(x => x.removeAttribute("aria-invalid"));
  const rest = (input.getAttribute("aria-describedby") ?? "").replace(line.id, "").trim();
  if (rest) input.setAttribute("aria-describedby", rest); else input.removeAttribute("aria-describedby");
}
