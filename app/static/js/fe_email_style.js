// SPDX-License-Identifier: AGPL-3.0-or-later
// Website > Email style (frontend_email_style.html): the example email follows
// the style picked, the kind of email and the width of a phone or a computer,
// and shrinks to fit a narrow window.

const PHONE = 390; // as in the other previews (fe_live_preview.js)
const COMPUTER = 640; // the email's 600px and the page color beside it
const form = document.querySelector('[data-email-style]');
const stage = form.querySelector('[data-stage]');
const preview = stage.closest('.lp');
const frame = stage.querySelector('iframe');
const samples = [...form.querySelectorAll('[data-sample]')];
const devices = [...form.querySelectorAll('[data-device]')];
let sample = 'message', asked = 0;

function fit() {
  const page = frame.contentDocument?.querySelector('body > table');
  if (!page) return;
  const phone = preview.dataset.lpDevice === 'phone';
  const wide = phone ? PHONE : Math.max(COMPUTER, stage.clientWidth);
  const shown = Math.min(1, stage.clientWidth / wide);
  frame.style.width = `${wide}px`;
  frame.style.height = `${page.offsetHeight}px`;
  frame.style.transform = `scale(${shown})`;
  stage.style.height = `${Math.ceil(page.offsetHeight * shown)}px`;
}

async function show() {
  const turn = ++asked;
  const style = new FormData(form).get('email_style') || '';
  const reply = await fetch(`${frame.dataset.src}?${new URLSearchParams({ style, sample })}`);
  if (!reply.ok || turn !== asked) return;
  frame.srcdoc = await reply.text();
}

function check(buttons, button) {
  buttons.forEach((b) => b.setAttribute('aria-checked', String(b === button)));
}

function pick(button) {
  sample = button.dataset.sample;
  check(samples, button);
  show();
}

function resize(button) {
  preview.dataset.lpDevice = button.dataset.device;
  check(devices, button);
  fit();
}

frame.addEventListener('load', () => {
  fit();
  frame.contentDocument.fonts?.ready.then(fit);
});
form.addEventListener('change', show);
samples.forEach((b) => b.addEventListener('click', () => pick(b)));
devices.forEach((b) => b.addEventListener('click', () => resize(b)));
new ResizeObserver(fit).observe(stage);
show();
