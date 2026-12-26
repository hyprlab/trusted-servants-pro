// SPDX-License-Identifier: AGPL-3.0-or-later
// The branding screens of both websites (frontend_branding.html,
// marathon_admin/design.html): the previews beside the fields follow what is
// typed and the pictures chosen, before anything is saved. The parts are in
// _branding_parts.html.

const form = document.querySelector('.br-form');
const $ = (sel) => form.querySelector(sel);
const each = (sel, fn) => form.querySelectorAll(sel).forEach(fn);
const text = (sel, value) => each(sel, (el) => { el.textContent = value; });
const typed = (sel) => $(sel).value.trim();

function sync() {
  const name = typed('[data-br-name]') || 'Site name', desc = typed('[data-br-desc]');
  text('[data-br-tabname], [data-serp-title], [data-serp-name]', name);
  text('[data-br-card-title]', typed('[data-br-og-title]') || name);
  text('[data-br-ati-label]', typed('[data-br-ati-name]') || name);
  text('[data-serp-desc]', desc || 'No description yet.');
  text('[data-br-card-desc]', desc);
  const on = $('[data-br-og]').checked;
  $('[data-br-card]').classList.toggle('is-off', !on);
  $('[data-br-card-off]').hidden = on;
}

// What a file field comes to: 'none' to remove the picture, the address of a
// newly chosen one, or nothing when it stays as saved.
function chosen(row) {
  const file = row.querySelector('[data-br-input]').files[0], clear = row.querySelector('[data-br-clear]');
  if (clear && clear.checked) return 'none';
  return file ? URL.createObjectURL(file) : '';
}

// Removing a picture brings back the one the site has without it
// (data-br-plain), or hides the preview.
function put(img, src) {
  img.dataset.saved ??= img.getAttribute('src');
  const next = src === 'none' ? img.dataset.brPlain : src || img.dataset.saved;
  img.hidden = !next;
  if (next) img.src = next;
}

// The previews a file field shows in.
const SHOWS = { tab: '[data-br-fav], [data-serp-icon]', home: '[data-br-ati]', card: '[data-br-og-img]' };

function followFile(row) {
  const input = row.querySelector('[data-br-input]'), clear = row.querySelector('[data-br-clear]');
  const sel = SHOWS[row.dataset.brFile];
  row.addEventListener('change', (e) => {
    // A newly chosen picture takes the old one's place: nothing to remove.
    if (e.target === input && clear) clear.checked = false;
    if (!sel) return;
    const src = chosen(row);
    each(sel, (img) => put(img, src));
  });
}

// The header preview is the real page: it is told whether a logo is chosen
// or removed, and the chosen one is put into it as it loads.
function followLogo(row) {
  const mark = $(`[data-br-preview-logo="${row.querySelector('[data-br-input]').name}"]`);
  let url = '';
  row.addEventListener('change', () => {
    if (url) URL.revokeObjectURL(url);
    const src = chosen(row);
    url = src === 'none' ? '' : src;
    mark.value = src && (url ? 'new' : 'none');
  });
  document.addEventListener('lp:load', (e) => {
    if (!url) return;
    e.detail.doc.querySelectorAll('img').forEach((img) => {
      if ((img.getAttribute('src') || '').split('?')[0] === mark.dataset.path) img.src = url;
    });
  });
}

each('[data-br-file]', followFile);
each('[data-br-file="logo"]', followLogo);
form.addEventListener('input', sync);
form.addEventListener('change', sync);
sync();
