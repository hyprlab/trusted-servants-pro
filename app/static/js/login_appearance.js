// SPDX-License-Identifier: AGPL-3.0-or-later
// Settings > Login Screen (templates/base/_settings_login_screen.html). Drives the
// background type cards, the per-type controls and the live preview.
// The preview paints what templates/_login_hero.html paints on the real
// sign-in screen; gradientCss() mirrors app/login_bg.py gradient_css().
"use strict";
{
  const form = document.getElementById('login-appearance-form');
  const preview = document.getElementById('la-preview');
  const utils = window.loginFxUtils;
  const bgLayer = preview.querySelector('[data-la-bg]');
  const dynLayer = preview.querySelector('[data-la-dyn]');
  const ink = window.tspLoginInk;
  const HEX = /^#[0-9a-fA-F]{6}$/;
  const MIN_COLORS = 2, MAX_COLORS = 5;

  const val = name => {
    const el = form.querySelector('[name="' + name + '"]:checked') || form.querySelector('[name="' + name + '"]');
    return el ? el.value : '';
  };
  const mode = () => val('login_bg_mode') || 'solid';
  const colorsOf = kind => Array.from(form.querySelectorAll('[data-la-colors="' + kind + '"] [data-la-color]')).map(i => i.value);

  // ── Cards: radio inside, `.active` on the checked one ──────────────
  function syncCards(selector) {
    form.querySelectorAll(selector).forEach(card => {
      const r = card.querySelector('input[type=radio]');
      card.classList.toggle('active', !!(r && r.checked));
    });
  }

  // ── Colour rows: swatch and hex field stay in step ─────────────────
  function wireRow(row) {
    const color = row.querySelector('[data-la-color]');
    const hex = row.querySelector('[data-la-hex]');
    if (!color || !hex) return;
    color.addEventListener('input', () => { hex.value = color.value; paint(); });
    hex.addEventListener('input', () => {
      const v = hex.value.trim();
      if (HEX.test(v)) { color.value = v.toLowerCase(); paint(); }
    });
    const rm = row.querySelector('[data-la-remove]');
    if (rm) rm.addEventListener('click', () => {
      const list = row.closest('[data-la-colors]');
      row.remove();
      relabel(list); paint();
    });
  }
  function relabel(list) {
    const rows = Array.from(list.querySelectorAll('[data-la-color-row]'));
    rows.forEach((r, i) => {
      const lab = r.querySelector('[data-la-color-label]');
      if (lab) lab.textContent = 'Color ' + (i + 1);
      const rm = r.querySelector('[data-la-remove]');
      if (rm) rm.hidden = rows.length <= MIN_COLORS;
    });
    const add = list.querySelector('[data-la-add]');
    if (add) add.hidden = rows.length >= MAX_COLORS;
  }
  function setRow(row, v) {
    row.querySelector('[data-la-color]').value = v;
    row.querySelector('[data-la-hex]').value = v;
  }
  form.querySelectorAll('[data-la-colors]').forEach(list => {
    list.querySelectorAll('[data-la-color-row]').forEach(wireRow);
    relabel(list);
    const add = list.querySelector('[data-la-add]');
    if (add) add.addEventListener('click', () => {
      const rows = list.querySelectorAll('[data-la-color-row]');
      if (rows.length >= MAX_COLORS) return;
      const row = rows[rows.length - 1].cloneNode(true);
      setRow(row, utils.randomPalette(1)[0]);
      rows[rows.length - 1].after(row);
      wireRow(row); relabel(list); paint();
    });
    const roll = list.querySelector('[data-la-roll]');
    if (roll) roll.addEventListener('click', () => {
      const rows = list.querySelectorAll('[data-la-color-row]');
      const pal = utils.randomPalette(rows.length);
      rows.forEach((r, i) => setRow(r, pal[i]));
      paint();
    });
  });
  // The solid colour row has no list around it.
  form.querySelectorAll('[data-la-color-row]').forEach(row => {
    if (!row.closest('[data-la-colors]')) wireRow(row);
  });

  // ── Gradient controls ──────────────────────────────────────────────
  const pad = form.querySelector('.la-pad');
  const posInput = form.querySelector('[data-la-pos]');
  const angleInput = form.querySelector('[name="login_grad_angle"]');
  const padLabel = form.querySelector('[data-la-pad-label]');
  function gradient() {
    return {
      type: val('login_grad_type') || 'linear',
      shape: val('login_grad_shape') || 'ellipse',
      angle: parseInt(angleInput.value, 10) || 0,
      pos: posInput.value || 'center',
      repeat: form.querySelector('[data-la-repeat]').checked,
      band: parseInt(val('login_grad_band'), 10) || 40,
      colors: colorsOf('gradient'),
    };
  }
  function gradientCss(g) {
    const colors = g.colors.slice();
    if (g.type === 'conic' && !g.repeat) colors.push(colors[0]);
    const n = colors.length;
    const stops = g.repeat
      ? colors.map((c, i) => c + ' ' + Math.round(g.band * i / (n - 1) * 100) / 100 + '%').join(', ')
      : colors.join(', ');
    const head = g.type === 'linear' ? g.angle + 'deg'
      : g.type === 'radial' ? g.shape + ' at ' + g.pos
      : 'from ' + g.angle + 'deg at ' + g.pos;
    return (g.repeat ? 'repeating-' : '') + g.type + '-gradient(' + head + ', ' + stops + ')';
  }
  function syncGradientControls() {
    const g = gradient();
    pad.dataset.mode = g.type;
    padLabel.textContent = g.type === 'linear' ? 'Direction' : 'Center';
    form.querySelectorAll('[data-la-show]').forEach(el => {
      el.hidden = el.dataset.laShow.split(' ').indexOf(g.type) < 0;
    });
    const angleLabel = form.querySelector('[data-la-angle-field] b');
    if (angleLabel) angleLabel.textContent = g.type === 'conic' ? 'Start angle' : 'Angle';
    form.querySelector('[data-la-band-field]').hidden = !g.repeat;
    pad.querySelectorAll('.la-pad-btn').forEach(b => {
      const on = g.type === 'linear'
        ? b.dataset.angle != null && parseInt(b.dataset.angle, 10) === g.angle
        : b.dataset.pos === g.pos;
      b.classList.toggle('is-active', on);
    });
  }
  pad.addEventListener('click', e => {
    const b = e.target.closest('.la-pad-btn');
    if (!b) return;
    if (pad.dataset.mode === 'linear') {
      if (b.dataset.angle == null) return;
      angleInput.value = b.dataset.angle;
      angleInput.dispatchEvent(new Event('input', { bubbles: true }));
    } else {
      posInput.value = b.dataset.pos;
      syncGradientControls(); paint();
    }
  });

  // ── Sliders show their value ───────────────────────────────────────
  form.querySelectorAll('[data-la-range]').forEach(r => {
    const out = r.parentElement.querySelector('output');
    r.addEventListener('input', () => { if (out) out.textContent = r.value + (out.dataset.unit || ''); });
  });

  // ── Dynamic background: copy the picker trigger's own thumbnail ─────
  // The trigger chip is painted by admin/dynbg-modal.js (paintTrigger) with the chosen
  // recipe and its colour vars, so the preview mirrors it.
  const dynThumb = form.querySelector('#login-dynbg-trigger [data-dynbg-trigger-thumb]');
  function paintDyn() {
    dynLayer.innerHTML = '';
    dynLayer.removeAttribute('style');
    if (!dynThumb || dynThumb.querySelector('.fe-dynbg-trigger-thumb-none')) return false;
    dynLayer.innerHTML = dynThumb.innerHTML;
    const st = dynThumb.getAttribute('style');
    if (st) dynLayer.setAttribute('style', st);
    return true;
  }
  if (dynThumb) new MutationObserver(() => { if (mode() === 'dynbg') paint(); })
    .observe(dynThumb, { childList: true, subtree: true, attributes: true });

  // ── Preview ────────────────────────────────────────────────────────
  const image = new window.TSPLoginImage(form, () => paint());
  // What each type paints, and in which theme modes that is light.
  const TYPES = {
    image: () => {
      bgLayer.style.background = val('login_bg_color') + (image.src ? ' url("' + image.src + '") center / cover' : '');
      return ink.same(image.src ? image.luminance : ink.mean([val('login_bg_color')]));
    },
    gradient: () => {
      const g = gradient();
      bgLayer.style.background = g.colors[0];
      bgLayer.style.backgroundImage = gradientCss(g);
      return ink.same(ink.mean(g.colors));
    },
    solid: () => {
      bgLayer.style.background = val('login_bg_color');
      return ink.same(ink.mean([val('login_bg_color')]));
    },
    dynbg: () => {
      if (!paintDyn()) bgLayer.style.background = 'var(--panel-2)';
      return ink.dynamic(val('login_bg_dynamic_key'), val('login_bg_dynbg_config_json__modes'));
    },
  };
  function paint() {
    const m = mode();
    bgLayer.removeAttribute('style');
    dynLayer.hidden = m !== 'dynbg';
    ink.apply(preview, TYPES[m]());
    preview.classList.toggle('on-image', m === 'image' && Boolean(image.src));
  }

  // Whether the pane can be seen, for login_transitions/picker.js. A closed
  // modal is only visibility-hidden, so offsetParent alone doesn't tell.
  const modal = document.getElementById('settings-modal');
  const inModal = !!(modal && modal.contains(preview));
  function seen() {
    if (preview.offsetParent === null) return false;
    if (!inModal) return true;
    const pane = preview.closest('.settings-pane');
    return modal.classList.contains('open') && (!pane || pane.classList.contains('active'));
  }
  function syncSeen() {
    if (form.toggleAttribute('data-la-seen', seen())) image.wake();
  }
  if (inModal) {
    new MutationObserver(syncSeen).observe(modal, { attributes: true, attributeFilter: ['class'], subtree: true });
  }

  // ── Wiring ─────────────────────────────────────────────────────────
  form.addEventListener('change', e => {
    const n = e.target.name;
    if (n === 'login_bg_mode') {
      syncCards('[data-la-type-card]');
      form.querySelectorAll('[data-la-panel]').forEach(p => { p.hidden = p.dataset.laPanel !== mode(); });
      paint();
    } else if (n === 'login_logo_adapt') {
      const a = val('login_logo_adapt');
      preview.classList.toggle('logo-adapt-light', a === 'light' || a === 'both');
      preview.classList.toggle('logo-adapt-dark', a === 'dark' || a === 'both');
    } else if (n === 'login_grad_type' || n === 'login_grad_shape' || n === 'login_grad_repeat') {
      syncGradientControls(); paint();
    }
  });
  form.addEventListener('input', e => {
    const n = e.target.name;
    if (n === 'login_grad_angle' || n === 'login_grad_band') { syncGradientControls(); paint(); }
  });

  syncGradientControls();
  paint();
  syncSeen();
}
