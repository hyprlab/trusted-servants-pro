// SPDX-License-Identifier: AGPL-3.0-or-later
// Website > Email style (frontend_email_style.html): the example email follows
// the style picked and the kind of email, and shrinks to fit a narrow window.

const WIDTH = 640; // the email's 600px and the page color beside it
const form = document.querySelector('[data-email-style]');
const stage = form.querySelector('[data-stage]');
const frame = stage.querySelector('iframe');
const samples = [...form.querySelectorAll('[data-sample]')];
let sample = 'message', asked = 0;

function fit() {
  const page = frame.contentDocument?.querySelector('body > table');
  if (!page) return;
  const wide = Math.max(WIDTH, stage.clientWidth), shown = stage.clientWidth / wide;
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

function pick(button) {
  sample = button.dataset.sample;
  samples.forEach((b) => b.setAttribute('aria-checked', String(b === button)));
  show();
}

frame.addEventListener('load', () => {
  fit();
  frame.contentDocument.fonts?.ready.then(fit);
});
form.addEventListener('change', show);
samples.forEach((b) => b.addEventListener('click', () => pick(b)));
new ResizeObserver(fit).observe(stage);
show();
