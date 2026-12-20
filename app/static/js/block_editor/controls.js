// SPDX-License-Identifier: AGPL-3.0-or-later
/* Block editor: the field controls every settings form builds from:
   el(), the color field and its theme-color popover, the dark-mode
   helper, segmented controls, length fields, switches, icons and help
   chips. */
(function () {
  const P = window.BlockEditorParts;

  // While a settings form is built for the page builder, each control
  // created takes the data keys read since the previous one (see
  // renderBlock), so its heading can show the device being edited.
  P.elHook = null;
  function el(tag, attrs, children) {
    const n = document.createElement(tag);
    if (attrs) for (const k in attrs) {
      // null / undefined / false mean "no attribute". setAttribute
      // would write the string "null", which left every checkbox
      // built as `checked: on ? 'checked' : null` ticked.
      if (attrs[k] == null || attrs[k] === false) continue;
      if (k === 'class') n.className = attrs[k];
      else if (k === 'html') n.innerHTML = attrs[k];
      else if (k.startsWith('on')) n.addEventListener(k.slice(2), attrs[k]);
      else n.setAttribute(k, attrs[k]);
    }
    (children || []).forEach(c => {
      if (c == null) return;
      if (typeof c === 'string') n.appendChild(document.createTextNode(c));
      else n.appendChild(c);
    });
    if (P.elHook) P.elHook(n);
    return n;
  }

  // ── Dark-mode colour helper ──────────────────────────────────────
  // Derives a "good enough" dark-mode equivalent of a light hex by
  // converting to HSL and inverting lightness (keeps hue + saturation
  // intact). #1a1a1a → #e5e5e5, #4a90e2 → #4a90e2-ish (already mid-
  // lightness — small change), #ffffff → #000000. Returns '' when
  // the input isn't a valid hex.
  const _HEX_RE = /^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$/;
  const _TOKEN_RE = /^token:([a-z0-9_]+)$/i;

  // ── Design-token picker (shared across every color input) ───────
  // The page-edit template surfaces every color token from
  // `Settings → Design → Colors` as `window.tspDesignColorTokens`
  // (key → resolved hex). `attachTokenPicker(textInput, swatchInput)`
  // adds a 🎨 button next to a color input cluster; clicking it
  // opens a single shared popover listing every token. Selecting a
  // token writes `token:<key>` to the text input (the storage format
  // the public renderer translates to `var(--fe-color-<key>)` via
  // the `css_color` filter) and updates the swatch to the resolved
  // hex so the admin sees the current visual.
  function _tokenMap() { return window.tspDesignColorTokens || {}; }
  function _resolveSwatchHex(value) {
    value = (value || '').trim();
    if (!value) return null;
    const m = value.match(_TOKEN_RE);
    if (m) return _tokenMap()[m[1]] || null;
    if (_HEX_RE.test(value)) {
      return value.length === 4
        ? '#' + value[1] + value[1] + value[2] + value[2] + value[3] + value[3]
        : value.toLowerCase();
    }
    return null;
  }

  let _tokenPopover = null;
  let _tokenPopoverActive = null;  // { textInput, swatchInput, anchorEl }
  function _ensureTokenPopover() {
    if (_tokenPopover) return _tokenPopover;
    const tokens = _tokenMap();
    const popover = document.createElement('div');
    popover.className = 'fe-page-bg-token-popover be-color-token-popover';
    popover.setAttribute('role', 'dialog');
    popover.setAttribute('aria-label', 'Design token picker');
    popover.hidden = true;
    let inner = '<div class="fe-page-bg-token-popover-head">'
              + '<h4>Design tokens</h4>'
              + '<button type="button" class="icon-btn" data-token-popover-close '
              + 'aria-label="Close">×</button></div>'
              + '<p class="muted smaller">Pick a token. Updates in '
              + '<b>Settings → Design</b> propagate everywhere it\'s used.</p>'
              + '<div class="fe-page-bg-token-grid">';
    Object.keys(tokens).forEach(key => {
      const hex = tokens[key] || '';
      const label = key.replace(/^color_/, '').replace(/_/g, ' ')
                       .replace(/\b\w/g, c => c.toUpperCase());
      inner += '<button type="button" class="fe-page-bg-token-tile" '
            +  'data-token-key="' + key + '" '
            +  'title="' + label + ' · ' + hex + '">'
            +  '<span class="fe-page-bg-token-swatch" style="background: ' + hex + ';"></span>'
            +  '<span class="fe-page-bg-token-meta">'
            +  '<span class="fe-page-bg-token-label">' + label + '</span>'
            +  '<span class="fe-page-bg-token-hex muted smaller">' + hex + '</span>'
            +  '</span></button>';
    });
    inner += '</div>';
    popover.innerHTML = inner;
    document.body.appendChild(popover);
    popover.addEventListener('click', e => {
      e.stopPropagation();
      if (e.target.closest('[data-token-popover-close]')) {
        _closeTokenPopover();
        return;
      }
      const tile = e.target.closest('[data-token-key]');
      if (!tile || !_tokenPopoverActive) return;
      const key = tile.dataset.tokenKey;
      const { textInput, swatchInput } = _tokenPopoverActive;
      if (textInput) {
        textInput.value = 'token:' + key;
        textInput.dispatchEvent(new Event('input', { bubbles: true }));
      }
      if (swatchInput) {
        const hex = _tokenMap()[key] || '#ffffff';
        swatchInput.value = hex;
      }
      _closeTokenPopover();
    });
    document.addEventListener('click', e => {
      if (!_tokenPopover || _tokenPopover.hidden) return;
      if (_tokenPopover.contains(e.target)) return;
      if (_tokenPopoverActive && _tokenPopoverActive.anchorEl
          && _tokenPopoverActive.anchorEl.contains(e.target)) return;
      _closeTokenPopover();
    });
    document.addEventListener('keydown', e => {
      if (e.key === 'Escape' && _tokenPopover && !_tokenPopover.hidden) {
        _closeTokenPopover();
      }
    });
    _tokenPopover = popover;
    return popover;
  }
  function _openTokenPopover(textInput, swatchInput, anchorEl) {
    const popover = _ensureTokenPopover();
    _tokenPopoverActive = { textInput, swatchInput, anchorEl };
    popover.hidden = false;
    const r = anchorEl.getBoundingClientRect();
    popover.style.top = (r.bottom + 6) + 'px';
    const left = Math.min(r.left, window.innerWidth - popover.offsetWidth - 16);
    popover.style.left = Math.max(8, left) + 'px';
  }
  function _closeTokenPopover() {
    if (!_tokenPopover) return;
    _tokenPopover.hidden = true;
    _tokenPopoverActive = null;
  }

  function deriveDarkMode(hex) {
    if (!hex || !_HEX_RE.test(hex)) return '';
    let h = hex.slice(1);
    if (h.length === 3) h = h.split('').map(c => c + c).join('');
    let r = parseInt(h.substr(0, 2), 16) / 255;
    let g = parseInt(h.substr(2, 2), 16) / 255;
    let b = parseInt(h.substr(4, 2), 16) / 255;
    const max = Math.max(r, g, b), min = Math.min(r, g, b);
    let hue, sat, lt = (max + min) / 2;
    if (max === min) { hue = 0; sat = 0; }
    else {
      const d = max - min;
      sat = lt > 0.5 ? d / (2 - max - min) : d / (max + min);
      switch (max) {
        case r: hue = (g - b) / d + (g < b ? 6 : 0); break;
        case g: hue = (b - r) / d + 2; break;
        case b: hue = (r - g) / d + 4; break;
      }
      hue /= 6;
    }
    lt = 1 - lt;  // invert lightness
    function h2r(p, q, t) {
      if (t < 0) t += 1;
      if (t > 1) t -= 1;
      if (t < 1/6) return p + (q - p) * 6 * t;
      if (t < 1/2) return q;
      if (t < 2/3) return p + (q - p) * (2/3 - t) * 6;
      return p;
    }
    const q = lt < 0.5 ? lt * (1 + sat) : lt + sat - lt * sat;
    const p = 2 * lt - q;
    r = Math.round(h2r(p, q, hue + 1/3) * 255);
    g = Math.round(h2r(p, q, hue) * 255);
    b = Math.round(h2r(p, q, hue - 1/3) * 255);
    return '#' + [r, g, b].map(n => n.toString(16).padStart(2, '0')).join('');
  }

  const ICON_PATHS = {
    'x': '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
    'chevron-down': '<path d="m6 9 6 6 6-6"/>',
    'monitor': '<rect width="20" height="14" x="2" y="3" rx="2" ry="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/>',
    'tablet': '<rect width="16" height="20" x="4" y="2" rx="2" ry="2"/><line x1="12" y1="18" x2="12.01" y2="18"/>',
    'smartphone': '<rect width="14" height="20" x="5" y="2" rx="2" ry="2"/><path d="M12 18h.01"/>',
    'info': '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
    'grip-vertical': '<circle cx="9" cy="5" r="1" fill="currentColor" stroke="none"/><circle cx="9" cy="12" r="1" fill="currentColor" stroke="none"/><circle cx="9" cy="19" r="1" fill="currentColor" stroke="none"/><circle cx="15" cy="5" r="1" fill="currentColor" stroke="none"/><circle cx="15" cy="12" r="1" fill="currentColor" stroke="none"/><circle cx="15" cy="19" r="1" fill="currentColor" stroke="none"/>',
    'align-left': '<line x1="21" y1="6" x2="3" y2="6"/><line x1="15" y1="12" x2="3" y2="12"/><line x1="17" y1="18" x2="3" y2="18"/>',
    'align-center': '<line x1="21" y1="6" x2="3" y2="6"/><line x1="17" y1="12" x2="7" y2="12"/><line x1="19" y1="18" x2="5" y2="18"/>',
    'align-right': '<line x1="21" y1="6" x2="3" y2="6"/><line x1="21" y1="12" x2="9" y2="12"/><line x1="21" y1="18" x2="7" y2="18"/>',
    'align-justify': '<line x1="21" y1="6" x2="3" y2="6"/><line x1="21" y1="12" x2="3" y2="12"/><line x1="21" y1="18" x2="3" y2="18"/>',
    'moon': '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>',
    'palette': '<circle cx="13.5" cy="6.5" r="0.5" fill="currentColor"/><circle cx="17.5" cy="10.5" r="0.5" fill="currentColor"/><circle cx="8.5" cy="7.5" r="0.5" fill="currentColor"/><circle cx="6.5" cy="12.5" r="0.5" fill="currentColor"/><path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.926 0 1.648-.746 1.648-1.688 0-.437-.18-.835-.437-1.125-.29-.289-.438-.652-.438-1.125a1.64 1.64 0 0 1 1.668-1.668h1.996c3.051 0 5.555-2.503 5.555-5.554C21.965 6.012 17.461 2 12 2z"/>',
  };

  // ── Shared controls ──────────────────────────────────────────────
  // Segmented control in the admin's shared look (.view-toggle). Each
  // option is [value, label] or [value, label, title]; a label may be
  // an icon name prefixed with "icon:". `onPick(value)` runs on a click.
  function segmented(options, value, onPick, extraClass) {
    const seg = el('div', { class: 'view-toggle be-seg' + (extraClass ? ' ' + extraClass : ''),
                            role: 'radiogroup' });
    options.forEach(([v, lbl, title]) => {
      const isIcon = typeof lbl === 'string' && lbl.indexOf('icon:') === 0;
      const on = String(value == null ? '' : value) === String(v);
      const btn = el('button', {
        type: 'button', class: 'btn btn-sm' + (on ? ' active' : ''),
        role: 'radio', 'aria-checked': on ? 'true' : 'false',
        'data-value': v, title: title || null,
        'aria-label': isIcon ? (title || v) : null,
      }, [isIcon ? iconEl(lbl.slice(5)) : lbl]);
      seg.appendChild(btn);
    });
    seg.addEventListener('click', e => {
      const btn = e.target.closest('button[data-value]');
      if (!btn || !seg.contains(btn)) return;
      seg.querySelectorAll('button[data-value]').forEach(x => {
        const on = x === btn;
        x.classList.toggle('active', on);
        x.setAttribute('aria-checked', on ? 'true' : 'false');
      });
      onPick(btn.dataset.value);
    });
    return seg;
  }

  // A CSS length as a number and a unit, with a slider over the unit's
  // usual range. A blank number is no value: `onChange` gets "320px",
  // "50%", … or ''.
  const LENGTH_UNITS = ['%', 'px', 'rem', 'em', 'vw'];
  const LENGTH_MAX = { '%': 100, px: 1600, rem: 100, em: 100, vw: 100 };
  function lengthField(value, onChange, opts) {
    opts = opts || {};
    const m = /^(\d+(?:\.\d+)?)(px|rem|em|%|vw)?$/i.exec(String(value == null ? '' : value).trim());
    const name = opts.label || 'Width';
    const num = el('input', {
      type: 'number', min: '0', step: 'any', value: m ? m[1] : '',
      placeholder: 'Auto', title: name, 'aria-label': name + ' amount',
    });
    const sel = el('select', { class: 'be-pad-cell-unit-sel', title: name + ' unit', 'aria-label': name + ' unit' });
    const unit = m ? (m[2] || 'px').toLowerCase() : (opts.unit || '%');
    LENGTH_UNITS.forEach(u => {
      const o = el('option', { value: u }, [u]);
      if (u === unit) o.selected = true;
      sel.appendChild(o);
    });
    const slider = el('input', { type: 'range', min: '0', step: '1', 'aria-label': name });
    function syncSlider() {
      slider.max = String(LENGTH_MAX[sel.value] || 100);
      slider.value = num.value === '' ? slider.max : num.value;
    }
    syncSlider();
    const emit = () => onChange(num.value === '' ? '' : num.value + sel.value);
    num.addEventListener('input', () => { syncSlider(); emit(); });
    sel.addEventListener('change', () => { syncSlider(); emit(); });
    slider.addEventListener('input', () => { num.value = slider.value; emit(); });
    return el('div', { class: 'be-length' }, [el('span', { class: 'be-pad-cell-wrap' }, [num, sel]), slider]);
  }
  // A block's width as the field shows it: `width`, or the older
  // percentage cap when that isn't 100.
  function widthValue(d) {
    if (d.width) return d.width;
    const p = d.max_width_pct;
    return p != null && p !== '' && Number(p) !== 100 ? p + '%' : '';
  }

  const ALIGN_3 = [['left', 'icon:align-left', 'Left'], ['center', 'icon:align-center', 'Center'],
                   ['right', 'icon:align-right', 'Right']];

  // Turns every single-toggle checkbox label in `root` (a checkbox
  // followed by its text) into the admin's switch (.mode-toggle).
  // Multi-select rows (library item pickers) keep plain checkboxes.
  function switchify(root) {
    root.querySelectorAll('label.be-row, label.be-container-checkbox, label.be-checkbox-row').forEach(lbl => {
      if (lbl.classList.contains('mode-toggle')) return;
      const cb = lbl.querySelector(':scope > input[type="checkbox"]');
      if (!cb) return;
      lbl.classList.add('mode-toggle', 'be-switch');
      const track = el('span', { class: 'mode-track' }, [el('span', { class: 'mode-thumb' })]);
      cb.insertAdjacentElement('afterend', track);
    });
  }

  // Colour field: one swatch (opens the system picker), the value
  // (a hex, or a theme colour shown by name), a theme-colour button
  // and a clear button. Values are '' / '#rrggbb' / 'token:<key>'.
  // `onChange(value)` runs on every change; the returned element's
  // `setValue(v)` updates it without firing onChange.
  function _tokenLabel(key) {
    const labels = window.tspDesignColorTokenLabels || {};
    if (labels[key]) return labels[key];
    return key.replace(/^color_/, '').replace(/_/g, ' ').replace(/^\w/, c => c.toUpperCase());
  }
  function colorField(opts) {
    let cur = opts.value || '';
    const wrap = el('div', { class: 'be-color' });
    const chip = el('span', { class: 'be-color-chip', 'aria-hidden': 'true' });
    const native = el('input', { type: 'color', 'data-no-token-picker': '',
                                 'aria-label': opts.label || 'Choose a colour' });
    const swatch = el('label', { class: 'be-color-swatch', title: 'Choose a colour' }, [chip, native]);
    const text = el('input', { type: 'text', class: 'be-color-value', spellcheck: 'false',
                               autocomplete: 'off', placeholder: opts.placeholder || 'Default' });
    // The theme-colour popover writes `token:<key>` into an input and
    // fires `input`; this hidden proxy receives it.
    const proxy = el('input', { type: 'hidden' });
    const tokenBtn = el('button', { type: 'button', class: 'icon-btn be-color-btn',
                                    title: 'Use a theme colour', 'aria-label': 'Use a theme colour' },
                        [iconEl('palette')]);
    const clearBtn = el('button', { type: 'button', class: 'icon-btn be-color-btn',
                                    title: 'Clear', 'aria-label': 'Clear colour' }, [iconEl('x')]);
    function paint() {
      const hex = _resolveSwatchHex(cur);
      chip.style.background = hex || '';
      wrap.classList.toggle('is-empty', !cur);
      const m = cur.match(_TOKEN_RE);
      text.classList.toggle('is-token', !!m);
      text.classList.remove('is-invalid');
      text.readOnly = !!m;
      text.value = m ? _tokenLabel(m[1]) : cur;
      text.title = m ? ('Theme colour: ' + _tokenLabel(m[1]) + (hex ? ' (' + hex + ')' : '')
                        + '. Follows Settings → Design.') : '';
      if (hex) native.value = hex;
      clearBtn.hidden = !cur;
    }
    function commit(v) {
      cur = v || '';
      paint();
      (opts.onChange || (() => {}))(cur);
    }
    native.addEventListener('input', () => commit(native.value.toLowerCase()));
    text.addEventListener('input', () => {
      let v = (text.value || '').trim();
      if (!v) { commit(''); return; }
      if (!v.startsWith('#')) v = '#' + v;
      if (_HEX_RE.test(v)) {
        commit(v.length === 4 ? '#' + v[1] + v[1] + v[2] + v[2] + v[3] + v[3] : v.toLowerCase());
        text.value = cur;
      } else {
        text.classList.add('is-invalid');
      }
    });
    // A theme colour shown by name: a click selects it for retyping.
    text.addEventListener('click', () => {
      if (!text.readOnly) return;
      text.readOnly = false; text.classList.remove('is-token');
      text.value = ''; text.focus();
    });
    text.addEventListener('blur', () => { if (!text.value.trim()) paint(); });
    proxy.addEventListener('input', () => commit(proxy.value));
    tokenBtn.addEventListener('click', e => {
      e.preventDefault(); e.stopPropagation();
      if (_tokenPopover && !_tokenPopover.hidden && _tokenPopoverActive
          && _tokenPopoverActive.anchorEl === tokenBtn) { _closeTokenPopover(); return; }
      _openTokenPopover(proxy, null, tokenBtn);
    });
    clearBtn.addEventListener('click', () => commit(''));
    [swatch, text, tokenBtn, clearBtn, proxy].forEach(n => wrap.appendChild(n));
    wrap.setValue = v => { cur = v || ''; paint(); };
    paint();
    return wrap;
  }
  function iconEl(name) {
    const wrap = document.createElement('span');
    wrap.innerHTML = '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (ICON_PATHS[name] || '') + '</svg>';
    return wrap.firstChild;
  }
  // A field's helper prose as an info chip with the text in a popover:
  // the markup of _help_chip.html's chip(), so admin/help-tips.js opens, places and
  // closes it. `content` is a string, a node, or a list of them.
  function helpChip(label, content) {
    const wrap = document.createElement('span');
    wrap.className = 'heading-help field-help';
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'help-btn';
    btn.tabIndex = -1;
    btn.setAttribute('aria-label', label ? 'About ' + label : 'More information');
    btn.appendChild(iconEl('info'));
    const tip = document.createElement('span');
    tip.className = 'help-tooltip';
    tip.setAttribute('role', 'tooltip');
    tip.append(...[].concat(content));
    wrap.append(btn, tip);
    return wrap;
  }
  // A label's text, followed by its help chip when there is help. The
  // chip stays on the line of the label's last word when it wraps.
  function withHelp(label, help) {
    if (!help) return [label];
    const text = String(label);
    const cut = text.lastIndexOf(' ') + 1;
    const tail = document.createElement('span');
    tail.className = 'nowrap';
    tail.append(text.slice(cut), ' ', helpChip(text, help));
    return [text.slice(0, cut), tail];
  }

  Object.assign(P, {
    el, _resolveSwatchHex, deriveDarkMode, segmented, lengthField, widthValue, ALIGN_3,
    switchify, colorField, iconEl, helpChip, withHelp,
  });
})();
