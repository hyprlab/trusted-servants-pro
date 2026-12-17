/* Blog post body editor: the element and icon helpers and the shared
   widgets (input binding, segmented control, textarea autosize) the
   block forms build from. */
(function () {
  'use strict';

  const P = window.PostBodyEditorParts;
  if (!P) return;
  const { commit } = P;


  // ── Element helpers ──────────────────────────────────────────────
  // `el()` is a tiny hyperscript so the per-block render functions
  // read top-down without a wall of `document.createElement` noise.
  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    if (attrs) {
      for (const k in attrs) {
        const v = attrs[k];
        if (v == null || v === false) continue;
        if (k === 'class') node.className = v;
        else if (k === 'html') node.innerHTML = v;
        else if (k.startsWith('on') && typeof v === 'function') {
          node.addEventListener(k.slice(2).toLowerCase(), v);
        } else if (k === 'dataset' && typeof v === 'object') {
          for (const dk in v) node.dataset[dk] = v[dk];
        } else {
          node.setAttribute(k, v === true ? '' : v);
        }
      }
    }
    if (children == null) return node;
    const arr = Array.isArray(children) ? children : [children];
    for (const c of arr) {
      if (c == null || c === false) continue;
      node.appendChild(typeof c === 'string' ? document.createTextNode(c) : c);
    }
    return node;
  }

  // CSRF for the upload endpoint — pulled out of the post form's
  // hidden input so we don't have to refetch it per upload.
  function csrfToken() {
    const inp = document.querySelector('#blog-edit-form input[name="csrf_token"]');
    return inp ? inp.value : '';
  }

  // Vendored lucide icon strings (compact subset matching the icons
  // already loaded by base.html). Each value is the SVG path content
  // wrapped by `svgIcon()`. Avoids round-tripping through Jinja each
  // time the user adds a block.
  const ICON_PATHS = {
    'grip-vertical':
      '<circle cx="9" cy="12" r="1"/><circle cx="9" cy="5" r="1"/><circle cx="9" cy="19" r="1"/>' +
      '<circle cx="15" cy="12" r="1"/><circle cx="15" cy="5" r="1"/><circle cx="15" cy="19" r="1"/>',
    'trash-2':
      '<path d="M3 6h18"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/>' +
      '<path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" x2="10" y1="11" y2="17"/><line x1="14" x2="14" y1="11" y2="17"/>',
    'copy':
      '<rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>',
    'chevron-up':   '<polyline points="18 15 12 9 6 15"/>',
    'chevron-down': '<polyline points="6 9 12 15 18 9"/>',
    'upload':       '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" x2="12" y1="3" y2="15"/>',
    'folder':       '<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/>',
    'plus':         '<path d="M12 5v14"/><path d="M5 12h14"/>',
    'x':            '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
  };
  function svgIcon(name) {
    const paths = ICON_PATHS[name] || '';
    return `<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`;
  }

  function bindInput(input, onValue) {
    input.addEventListener('input', e => { onValue(e.target.value); commit(); });
  }

  // ── Shared widgets ───────────────────────────────────────────────

  // Segmented control. `options` accepts either ["a","b","c"] or
  // [["a","Label A"], ["b","Label B"]] so the value/label split is
  // explicit for things like style/variant pickers where the value
  // doesn't match the user-facing label.
  function renderSegmented(options, current, onChoose) {
    const wrap = el('div', { class: 'pbe-segmented', role: 'radiogroup' });
    options.forEach(opt => {
      const value = Array.isArray(opt) ? opt[0] : opt;
      const label = Array.isArray(opt) ? opt[1] : (opt.charAt(0).toUpperCase() + opt.slice(1));
      const btn = el('button', {
        type: 'button',
        class: 'pbe-segmented-btn' + (String(current) === String(value) ? ' is-active' : ''),
        'data-value': value, role: 'radio',
        'aria-checked': String(current) === String(value) ? 'true' : 'false',
        onclick: () => {
          wrap.querySelectorAll('.pbe-segmented-btn').forEach(b => {
            const active = b.dataset.value === value;
            b.classList.toggle('is-active', active);
            b.setAttribute('aria-checked', active ? 'true' : 'false');
          });
          onChoose(value);
        },
      }, [label]);
      wrap.appendChild(btn);
    });
    return wrap;
  }

  // Auto-grow a textarea as the user types. Set once on init, then
  // every input event resizes the host. Keeps the editor visually
  // tight — short paragraphs don't waste vertical real estate.
  function autosize(textarea) {
    function fit() {
      textarea.style.height = 'auto';
      textarea.style.height = Math.max(textarea.scrollHeight, 60) + 'px';
    }
    textarea.addEventListener('input', fit);
    // Defer one tick so the textarea has its computed style by the
    // time we measure scrollHeight (otherwise the first paint sets
    // an artificially small height on freshly-added blocks).
    setTimeout(fit, 0);
  }

  Object.assign(P, { el, csrfToken, svgIcon, bindInput, renderSegmented, autosize });
})();
