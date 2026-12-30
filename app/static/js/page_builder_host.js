// SPDX-License-Identifier: AGPL-3.0-or-later
/* The page builder over a page's or popup's edit screen.

   "Open builder" covers the screen with the builder (static/builder/js/,
   in a frame of its own, app/builder_routes.py). The builder hands every
   change to this screen's form (the hidden `blocks_json`) and saves with
   the yellow save bar, so drafts, publishing and History work as they
   always have; the screen stays behind it and the builder stays open
   across saves. It also opens TS Pro's own icon and animated-background
   pickers for the builder, which live on this screen.

   The site header's and footer's builder (Header and Footer screens) has
   no form to save through: its host element names a save address
   (data-save-url) and the builder's Save sends the content there. From
   inside it, the builder can open another such document (a mega menu,
   from the header's Site menu: openDocument); Exit comes back.

   window.tspBuilderHost is the builder's side of it (static/builder/js/
   host.js). */
(function () {
  'use strict';

  var cfg = document.getElementById('tsp-builder-host');
  var saveUrl = cfg ? cfg.getAttribute('data-save-url') : null;
  var hidden = document.getElementById('page-blocks-json');
  if (!cfg || (!hidden && !saveUrl)) return;
  if (saveUrl) hidden = { value: cfg.getAttribute('data-content') || '', form: null, dispatchEvent: function () {} };
  var form = hidden.form;
  // Direct saving (saveUrl): what the save bar would say.
  var direct = { dirty: false, saving: false, failed: false, saved: false };
  var url = cfg.getAttribute('data-builder-url');
  var previewUrl = cfg.getAttribute('data-preview-url') || '/';
  var kind = cfg.getAttribute('data-kind');
  // The documents opened from inside the builder came from (openDocument).
  var stack = [];
  var REOPEN_KEY = 'tsp-builder-reopen';
  var layer = null;
  var frame = null;
  var isOpen = false;
  var statusListeners = [];
  var pending = null;

  function bar() { return document.getElementById('fe-save-bar'); }
  function press(id) {
    var b = document.getElementById(id);
    if (b && !b.disabled) { b.click(); return true; }
    return false;
  }

  // ── The layer ────────────────────────────────────────────────────
  function build() {
    layer = document.createElement('div');
    layer.className = 'tsp-builder-layer';
    layer.setAttribute('role', 'dialog');
    layer.setAttribute('aria-modal', 'true');
    layer.setAttribute('aria-label', 'Page builder (alpha)');
    frame = document.createElement('iframe');
    frame.className = 'tsp-builder-frame';
    frame.title = 'Page builder (alpha)';
    frame.src = url;
    layer.appendChild(frame);
    document.body.appendChild(layer);
  }

  // what: {select: a block's id} or {panel: 'page'}, shown on opening.
  function open(what) {
    if (!layer) build();
    layer.hidden = false;
    isOpen = true;
    // The save bar saves in place (no reload) while the builder is open.
    document.body.classList.add('pb-on', 'tsp-builder-open');
    if (what) show(what);
    try { frame.focus(); } catch (_) {}
  }

  function close() {
    if (!layer) return;
    if (saveUrl && direct.dirty && !window.confirm('Leave the builder? Your unsaved changes will be lost.')) return;
    // Back to the document this one was opened from.
    if (stack.length) { load(stack.pop()); return; }
    layer.hidden = true;
    isOpen = false;
    // The screen shows what was saved (the header or footer now in use).
    if (saveUrl && direct.saved) { window.tspLeaving = true; location.reload(); return; }
    document.body.classList.remove('pb-on', 'tsp-builder-open');
    var btn = document.querySelector('[data-pb-open]');
    if (btn) btn.focus();
  }

  // ── Another document in the same frame ───────────────────────────
  function load(d) {
    url = d.url; saveUrl = d.saveUrl; previewUrl = d.previewUrl; kind = d.kind;
    hidden.value = '';
    direct.dirty = false; direct.saving = false; direct.failed = false;
    statusListeners = [];
    frame.src = url;
  }

  function openDocument(doc) {
    if (!saveUrl || !frame || !doc || !doc.builder || !doc.save) return;
    if (direct.dirty && !window.confirm('Leave the ' + (kind || 'builder') + '? Your unsaved changes will be lost.')) return;
    stack.push({ url: url, saveUrl: saveUrl, previewUrl: previewUrl, kind: kind });
    load({ url: doc.builder, saveUrl: doc.save, previewUrl: doc.preview || previewUrl, kind: doc.kind || kind });
  }

  function show(what) {
    pending = what;
    try { frame.contentWindow.postMessage({ type: 'tsp-builder-show', select: what.select, panel: what.panel }, location.origin); } catch (_) {}
  }

  // The form changed from the builder: what typing in it would set off.
  function touched() {
    try { hidden.dispatchEvent(new Event('input', { bubbles: true })); } catch (_) {}
    if (form) { try { form.dispatchEvent(new Event('input', { bubbles: true })); } catch (_) {} }
    setTimeout(function () {
      var b = bar();
      if (b && b.hidden) {
        b.hidden = false;
        var m = b.querySelector('.fe-save-bar-msg');
        if (m) m.textContent = 'Unsaved changes';
      }
      notify();
    }, 0);
  }

  // ── Status: what the save bar says ───────────────────────────────
  function status() {
    if (saveUrl) {
      return { dirty: direct.dirty, saving: direct.saving, failed: direct.failed,
               message: direct.failed ? 'Save failed' : (direct.dirty ? 'Unsaved changes' : ''),
               hasDraft: false, published: true };
    }
    var b = bar();
    var msg = b ? ((b.querySelector('.fe-save-bar-msg') || {}).textContent || '').trim() : '';
    var dirty = !!b && !b.hidden && !b.classList.contains('is-leaving');
    return {
      dirty: dirty && !/^saved$/i.test(msg),
      saving: /saving/i.test(((document.getElementById('fe-save-bar-btn') || {}).textContent || '')),
      failed: /fail/i.test(msg),
      message: msg,
      hasDraft: cfg.getAttribute('data-has-draft') === '1',
      published: cfg.getAttribute('data-published') !== '0',
    };
  }
  var lastAction = null;
  function notify() {
    var s = status();
    // A save that went through: the page now has a draft, or none.
    if (lastAction && !s.dirty && !s.saving && !s.failed) {
      cfg.setAttribute('data-has-draft', lastAction === 'draft' ? '1' : '0');
      lastAction = null;
      s = status();
    }
    statusListeners.forEach(function (fn) { try { fn(s); } catch (_) {} });
  }
  var watchBar = function () {
    if (saveUrl) return;
    var b = bar();
    if (!b) return;
    new MutationObserver(notify).observe(b, { attributes: true, attributeFilter: ['hidden', 'class'],
                                             childList: true, subtree: true, characterData: true });
  };
  watchBar();

  // ── Pickers TS Pro has on this screen ───────────────────────────
  var seq = 0;
  function whenModalCloses(modal, done) {
    var mo = new MutationObserver(function () {
      if (!modal.classList.contains('open')) { mo.disconnect(); setTimeout(done, 0); }
    });
    mo.observe(modal, { attributes: true, attributeFilter: ['class'] });
  }

  function pickIcon(current, size) {
    return new Promise(function (resolve) {
      var modal = document.getElementById('icon-picker-modal');
      if (!modal) { resolve(null); return; }
      var id = 'tsp-bicon-' + (++seq);
      var wrap = document.createElement('div');
      wrap.hidden = true;
      wrap.setAttribute('data-icon-field', '');
      wrap.innerHTML = '<input type="hidden" id="' + id + '-name"><input type="hidden" id="' + id + '-size">' +
        '<button type="button" data-open-icon-picker data-icon-target="#' + id + '-name" data-size-target="#' + id + '-size"></button>';
      document.body.appendChild(wrap);
      var nameIn = wrap.querySelector('#' + id + '-name');
      var sizeIn = wrap.querySelector('#' + id + '-size');
      nameIn.value = current || '';
      sizeIn.value = size || '';
      var result = null;
      nameIn.addEventListener('input', function () { result = { name: nameIn.value, size: sizeIn.value }; });
      sizeIn.addEventListener('input', function () { if (result) result.size = sizeIn.value; });
      wrap.querySelector('button').click();
      whenModalCloses(modal, function () { wrap.remove(); resolve(result); });
    });
  }

  function pickDynbg(cur) {
    // cur: {key, modes, animateOff, knobs}; resolves to the same shape,
    // or null when the picker is closed without saving.
    return new Promise(function (resolve) {
      var modal = document.getElementById('dynbg-picker-modal');
      if (!modal) { resolve(null); return; }
      cur = cur || {};
      var id = 'tsp-bdyn-' + (++seq);
      var modes = cur.modes && typeof cur.modes === 'object' && Object.keys(cur.modes).length ? JSON.stringify(cur.modes)
        : (typeof cur.modes === 'string' ? cur.modes : '');
      var knobs = cur.knobs && typeof cur.knobs === 'object' && Object.keys(cur.knobs).length ? JSON.stringify(cur.knobs) : '';
      var wrap = document.createElement('div');
      wrap.hidden = true;
      function input(suffix, value) {
        var i = document.createElement('input');
        i.type = 'hidden'; i.id = id + '-' + suffix; i.value = value || '';
        wrap.appendChild(i);
        return i;
      }
      var keyIn = input('input', cur.key || '');
      var modesIn = input('modes', modes);
      var animIn = input('animate-off', cur.animateOff ? '1' : '');
      var knobsIn = input('knobs', knobs);
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.id = id;
      btn.setAttribute('data-dynbg-trigger', '');
      btn.setAttribute('data-dynbg-trigger-input', '#' + id + '-input');
      btn.setAttribute('data-dynbg-trigger-modes-input', '#' + id + '-modes');
      btn.setAttribute('data-dynbg-trigger-animate-off-input', '#' + id + '-animate-off');
      btn.setAttribute('data-dynbg-trigger-knobs-input', '#' + id + '-knobs');
      btn.setAttribute('data-dynbg-current', cur.key || '');
      btn.setAttribute('data-dynbg-modes', modes);
      btn.setAttribute('data-dynbg-animate-off', cur.animateOff ? '1' : '');
      btn.setAttribute('data-dynbg-knobs', knobs);
      wrap.appendChild(btn);
      document.body.appendChild(wrap);
      var changed = false;
      [keyIn, modesIn, animIn, knobsIn].forEach(function (i) {
        i.addEventListener('change', function () { changed = true; });
      });
      btn.click();
      // Keys (Escape) go to the picker, not the builder's frame.
      setTimeout(function () {
        var f = modal.querySelector('.modal-panel button, .modal-panel [tabindex]');
        if (f) f.focus();
      }, 60);
      whenModalCloses(modal, function () {
        var out = null;
        if (changed) {
          var m = null, k = null;
          try { m = modesIn.value ? JSON.parse(modesIn.value) : null; } catch (_) { m = null; }
          try { k = knobsIn.value ? JSON.parse(knobsIn.value) : null; } catch (_) { k = null; }
          out = { key: keyIn.value || '', modes: m, animateOff: animIn.value === '1', knobs: k,
                  version: window.dynbgConfigVersion || 2 };
        }
        wrap.remove();
        resolve(out);
      });
    });
  }

  // ── Saving straight to the server (the header's and footer's builder) ──
  function saveDirect() {
    var token = (document.querySelector('meta[name="csrf-token"]') || {}).content || '';
    direct.saving = true; direct.failed = false; notify();
    fetch(saveUrl, {
      method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': token, Accept: 'application/json' },
      body: JSON.stringify({ tree: JSON.parse(hidden.value || '{}') }),
    }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      direct.saving = false; direct.dirty = false; direct.saved = true; notify();
    }).catch(function () {
      direct.saving = false; direct.failed = true; notify();
    });
  }

  // ── The builder's side ───────────────────────────────────────────
  window.tspBuilderHost = {
    get kind() { return kind; },
    get unsaved() { return status().dirty; },
    // The next load of this screen opens the builder again, if it is open now.
    reopenNext: function () {
      if (isOpen) { try { sessionStorage.setItem(REOPEN_KEY, location.pathname); } catch (_) {} }
    },
    getContent: function () { return hidden.value; },
    setContent: function (json) {
      if (hidden.value === json) return;
      if (saveUrl) { hidden.value = json; direct.dirty = true; direct.failed = false; notify(); return; }
      hidden.value = json;
      touched();
    },
    // The page's width, spacing and background, by field name
    // (frontend_page_edit/_look_fields.html).
    setPage: function (fields) {
      var box = form && form.querySelector('[data-page-look]');
      if (!box) return;
      box.querySelectorAll('[name]').forEach(function (el) {
        if (fields[el.name] !== undefined) el.value = fields[el.name];
      });
      touched();
    },
    save: function (action) {
      if (saveUrl) { saveDirect(); return; }
      lastAction = action === 'draft' && cfg.getAttribute('data-published') !== '0' ? 'draft' : 'publish';
      var sa = document.getElementById('page-save-action');
      if (action === 'draft' && press('fe-save-bar-draft-btn')) return;
      if (sa) sa.value = 'publish';
      if (!press('fe-save-bar-btn')) notify();
    },
    publishDraft: function () {
      // Publishing a draft as it stands: a plain submit as a publish; the
      // page reloads and the builder opens again.
      var sa = document.getElementById('page-save-action');
      if (!form || !sa) return;
      sa.value = 'publish';
      try { sessionStorage.setItem(REOPEN_KEY, location.pathname); } catch (_) {}
      if (typeof form.requestSubmit === 'function') form.requestSubmit(); else form.submit();
    },
    exit: close,
    preview: function () {
      if (saveUrl) { window.open(previewUrl, '_blank', 'noopener'); return; }
      press('page-preview-btn');
    },
    onStatus: function (fn) {
      statusListeners.push(fn);
      fn(status());
      if (pending) show(pending);
    },
    openDocument: openDocument,
    pickIcon: pickIcon,
    pickDynbg: pickDynbg,
    // A stored dynbg config as the picker's per-mode settings, older
    // flat configs included (the admin's own helper).
    modesFromConfig: function (cfg) {
      return window.dynbgModesFromConfig ? window.dynbgModesFromConfig(cfg || {}) : ((cfg || {}).modes || null);
    },
  };

  // ── Opening ──────────────────────────────────────────────────────
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-pb-open]');
    if (!b) return;
    e.preventDefault();
    var panel = b.getAttribute('data-pb-open');
    open(panel ? { panel: panel } : null);
  });
  if (form) form.addEventListener('submit', window.tspBuilderHost.reopenNext);
  var reopen = false;
  try {
    reopen = sessionStorage.getItem(REOPEN_KEY) === location.pathname;
    sessionStorage.removeItem(REOPEN_KEY);
  } catch (_) {}
  if (reopen || location.hash === '#builder') open();

  // ── The preview on this screen: click a block to edit it ────────
  // The preview brackets each block with <!--pb:ID--> and <!--/pb-->.
  function wirePreview(doc) {
    if (!doc || !doc.body) return;
    var walker = doc.createTreeWalker(doc.body, NodeFilter.SHOW_COMMENT);
    var openMarks = [];
    var n;
    while ((n = walker.nextNode())) {
      var v = n.nodeValue || '';
      if (v.indexOf('pb:') === 0) { openMarks.push(n); continue; }
      if (v !== '/pb' || !openMarks.length) continue;
      var start = openMarks.pop();
      var id = start.nodeValue.slice(3);
      for (var s = start.nextSibling; s && s !== n; s = s.nextSibling) {
        if (s.nodeType === 1 && !/^(SCRIPT|STYLE|LINK|TEMPLATE)$/.test(s.tagName) && !s.hasAttribute('data-pb-id')) {
          s.setAttribute('data-pb-id', id);
        }
      }
    }
    if (doc.__tspBuilderWired) return;
    doc.__tspBuilderWired = true;
    var style = doc.createElement('style');
    style.textContent = '[data-pb-id]{cursor:pointer}[data-pb-id]:hover{outline:2px solid rgba(37,99,235,.55);outline-offset:2px}';
    doc.head.appendChild(style);
    doc.addEventListener('click', function (e) {
      var el = e.target.closest && e.target.closest('[data-pb-id]');
      if (!el) return;
      e.preventDefault();
      e.stopPropagation();
      open({ select: el.getAttribute('data-pb-id') });
    }, true);
  }
  document.addEventListener('lp:load', function (e) {
    try { wirePreview(e.detail && e.detail.doc); } catch (_) {}
  }, true);
  document.querySelectorAll('[data-live-preview] iframe').forEach(function (f) {
    f.addEventListener('load', function () { try { wirePreview(f.contentDocument); } catch (_) {} });
  });
})();
