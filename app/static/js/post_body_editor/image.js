/* Blog post body editor: the Image block's form, its upload and the
   image library picker (also window.pbeOpenImageBrowser). */
(function () {
  'use strict';

  const P = window.PostBodyEditorParts;
  if (!P) return;
  const { commit, el, svgIcon, bindInput, renderSegmented, csrfToken } = P;

  function renderImage(b) {
    if (typeof b.data.shadow !== 'string') b.data.shadow = '';
    // Box-shadow recipes mirror `_blog_blocks.html` so the preview
    // matches the public render exactly.
    const SHADOW_RECIPES = {
      sm: '0 1px 2px rgba(0,0,0,.06), 0 1px 3px rgba(0,0,0,.10)',
      md: '0 4px 6px rgba(0,0,0,.08), 0 2px 4px rgba(0,0,0,.06)',
      lg: '0 10px 15px rgba(0,0,0,.10), 0 4px 6px rgba(0,0,0,.08)',
      xl: '0 20px 25px rgba(0,0,0,.15), 0 10px 10px rgba(0,0,0,.06)',
    };

    const preview = el('div', { class: 'pbe-image-preview' });
    function repaintPreview() {
      preview.innerHTML = '';
      if (b.data.src) {
        const img = el('img', { src: b.data.src, alt: b.data.alt || '' });
        img.style.boxShadow = SHADOW_RECIPES[b.data.shadow] || '';
        preview.appendChild(img);
      } else {
        preview.appendChild(el('div', { class: 'pbe-image-empty' }, ['No image yet — upload or paste a URL below.']));
      }
    }
    repaintPreview();

    const srcInput = el('input', {
      type: 'text', class: 'pbe-input',
      placeholder: 'https://example.com/photo.jpg  or  /pub/photo.jpg',
    });
    srcInput.value = b.data.src || '';
    bindInput(srcInput, v => { b.data.src = v; repaintPreview(); });

    const hiddenFile = el('input', {
      type: 'file', accept: 'image/*',
      style: 'display: none',
    });
    hiddenFile.addEventListener('change', e => {
      const file = e.target.files && e.target.files[0];
      if (!file) return;
      uploadImage(file, url => {
        b.data.src = url;
        srcInput.value = url;
        commit();
        repaintPreview();
      });
    });

    const uploadBtn = el('button', {
      type: 'button',
      class: 'btn btn-sm pbe-upload-btn',
      onclick: () => hiddenFile.click(),
      title: 'Upload an image from your computer',
    });
    uploadBtn.innerHTML = svgIcon('upload') + '<span>Upload</span>';

    const browseBtn = el('button', {
      type: 'button',
      class: 'btn btn-sm pbe-browse-btn',
      onclick: () => openImageBrowser(item => {
        // Picker now hands back the full MediaItem dict; the image
        // block only needs the public URL.
        b.data.src = item.url || ('/pub/' + (item.original_filename || ''));
        srcInput.value = b.data.src;
        commit();
        repaintPreview();
      }),
      title: 'Pick from images already uploaded to this site',
    });
    browseBtn.innerHTML = svgIcon('folder') + '<span>Browse</span>';

    const altInput = el('input', {
      type: 'text', class: 'pbe-input',
      placeholder: 'Alt text (describe the image for screen readers)',
    });
    altInput.value = b.data.alt || '';
    bindInput(altInput, v => b.data.alt = v);

    const capInput = el('input', {
      type: 'text', class: 'pbe-input',
      placeholder: 'Caption (optional)',
    });
    capInput.value = b.data.caption || '';
    bindInput(capInput, v => b.data.caption = v);

    const alignGroup = renderSegmented(['left', 'center', 'right'],
      b.data.align || 'center', v => { b.data.align = v; commit(); });

    const widthInput = el('input', {
      type: 'range', min: '20', max: '100', step: '5',
      class: 'pbe-range',
    });
    widthInput.value = String(b.data.width_pct || 100);
    const widthValue = el('span', { class: 'pbe-range-value' }, [(b.data.width_pct || 100) + '%']);
    widthInput.addEventListener('input', e => {
      const v = parseInt(e.target.value, 10) || 100;
      b.data.width_pct = v;
      widthValue.textContent = v + '%';
      commit();
    });

    // Box-shadow tier — None plus four intensities matching the
    // `_blog_blocks.html` recipes. `repaintPreview` reads
    // `b.data.shadow` on every rebuild so picking a tier just needs
    // to mutate the field and re-repaint; a fresh `<img>` after a
    // src / library pick also inherits the current shadow for free.
    const shadowGroup = renderSegmented(
      [['', 'None'], ['sm', 'Small'], ['md', 'Medium'],
       ['lg', 'Large'], ['xl', 'X-Large']],
      b.data.shadow || '',
      v => { b.data.shadow = v; commit(); repaintPreview(); }
    );

    // Top + bottom margin (rem) — defaults to 1.5 to preserve the
    // longstanding `.bb-image` CSS spacing so existing posts keep
    // their familiar rhythm until the writer dials it. Same input
    // shape + sanitiser as the Section block's margin controls,
    // so the two read as siblings.
    if (typeof b.data.margin_top    !== 'number') b.data.margin_top    = 1.5;
    if (typeof b.data.margin_bottom !== 'number') b.data.margin_bottom = 1.5;
    function imageMarginInput(key, label) {
      const inp = el('input', {
        type: 'number', class: 'pbe-input pbe-section-margin-input',
        min: '0', max: '20', step: '0.25',
        'aria-label': label,
      });
      inp.value = String(b.data[key]);
      inp.addEventListener('input', e => {
        const n = parseFloat(e.target.value);
        if (!isFinite(n)) return;
        b.data[key] = Math.max(0, Math.min(20, n));
        commit();
      });
      return el('label', { class: 'pbe-mini-label pbe-section-margin-label' }, [
        label,
        el('span', { class: 'pbe-section-margin-row' }, [
          inp,
          el('span', { class: 'pbe-section-margin-unit muted smaller' }, ['rem']),
        ]),
      ]);
    }

    return el('div', { class: 'pbe-block-body pbe-image-body' }, [
      preview,
      el('div', { class: 'pbe-row pbe-image-row' }, [
        srcInput, hiddenFile, browseBtn, uploadBtn,
      ]),
      altInput,
      capInput,
      el('div', { class: 'pbe-row pbe-image-controls' }, [
        el('label', { class: 'pbe-mini-label' }, ['Align', alignGroup]),
        el('label', { class: 'pbe-mini-label pbe-range-label' }, [
          'Width', widthInput, widthValue,
        ]),
      ]),
      el('div', { class: 'pbe-row pbe-image-controls' }, [
        el('label', { class: 'pbe-mini-label' }, ['Shadow', shadowGroup]),
        imageMarginInput('margin_top', 'Top margin'),
        imageMarginInput('margin_bottom', 'Bottom margin'),
      ]),
    ]);
  }

  function uploadImage(file, onUrl) {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('csrf_token', csrfToken());
    fetch('/tspro/files/upload', {
      method: 'POST', body: fd, credentials: 'same-origin',
    }).then(r => r.json()).then(data => {
      if (data && data.item && data.item.original_filename) {
        onUrl('/pub/' + data.item.original_filename);
      } else {
        alert('Upload failed — please try again.');
      }
    }).catch(err => {
      console.warn('upload failed', err);
      alert('Upload failed — please try again.');
    });
  }

  // ── Image library picker ─────────────────────────────────────────
  // Lazy-instantiated modal that lists every image already in the
  // site's media library via `/tspro/files/images.json`. Reuses the
  // `fe-image-picker-modal` / `be-image-picker-*` CSS classes from
  // the page builder's picker so the chrome is visually identical
  // without dragging in `block_editor.js`.
  //
  // The modal also lets the admin upload fresh images on the spot
  // (drop or click); the first newly-uploaded file is auto-selected
  // and the modal closes — same one-shot UX as the page builder.
  let _imgPicker = null;
  function ensureImagePicker() {
    if (_imgPicker) return _imgPicker;
    const modal = document.createElement('div');
    modal.className = 'modal fe-image-picker-modal pbe-image-picker';
    modal.setAttribute('aria-hidden', 'true');
    modal.innerHTML =
      '<div class="modal-backdrop" data-close></div>' +
      '<div class="modal-panel" role="dialog" aria-modal="true">' +
        '<div class="modal-head">' +
          '<h2>Image library</h2>' +
          '<input type="search" class="be-image-picker-search" ' +
            'placeholder="Search filenames…" autocomplete="off">' +
          '<button type="button" class="icon-btn" data-close ' +
            'aria-label="Close">×</button>' +
        '</div>' +
        '<div class="modal-body">' +
          '<div class="be-image-picker-uploader">' +
            '<label class="be-image-picker-drop">' +
              '<input type="file" accept="image/*" multiple>' +
              '<span class="be-image-picker-drop-label">' +
                '<b>Drop images here</b> or click to upload' +
              '</span>' +
            '</label>' +
            '<div class="be-image-picker-status muted small"></div>' +
          '</div>' +
          '<div class="be-image-picker-grid" data-grid></div>' +
          '<div class="be-image-picker-empty muted small" hidden>' +
            'No images yet. Upload one to get started.' +
          '</div>' +
        '</div>' +
      '</div>';
    document.body.appendChild(modal);

    const grid = modal.querySelector('[data-grid]');
    const empty = modal.querySelector('.be-image-picker-empty');
    const search = modal.querySelector('.be-image-picker-search');
    const status = modal.querySelector('.be-image-picker-status');
    const fileInput = modal.querySelector('input[type=file]');
    const drop = modal.querySelector('.be-image-picker-drop');

    let pendingPick = null;
    let allItems = [];

    function renderGrid(filter) {
      const q = (filter || '').toLowerCase();
      grid.innerHTML = '';
      const matches = q
        ? allItems.filter(it => (it.original_filename || '').toLowerCase().includes(q))
        : allItems;
      empty.hidden = matches.length > 0;
      matches.forEach(it => {
        const tile = document.createElement('button');
        tile.type = 'button';
        tile.className = 'be-image-picker-tile';
        tile.title = it.original_filename;
        // Inline thumb + filename. Same markup the page-builder's
        // picker emits so the shared CSS lines up tile-for-tile.
        tile.innerHTML =
          '<span class="be-image-picker-thumb">' +
            '<img src="' + (it.url || '') + '" alt="" loading="lazy">' +
          '</span>' +
          '<span class="be-image-picker-name">' +
            (it.original_filename || '').replace(/[<>"&]/g, '') +
          '</span>';
        tile.addEventListener('click', () => {
          // Hand the entire item dict back to the caller so a host
          // that needs the MediaItem id (e.g. the featured-image
          // picker) gets more than just the public URL.
          if (pendingPick) pendingPick(it);
          close();
        });
        grid.appendChild(tile);
      });
    }

    function reload() {
      status.textContent = 'Loading…';
      return fetch('/tspro/files/images.json', { credentials: 'same-origin' })
        .then(r => r.json())
        .then(data => {
          allItems = (data && data.items) || [];
          renderGrid(search.value);
          status.textContent = allItems.length + ' image' +
            (allItems.length === 1 ? '' : 's') + ' in library';
        })
        .catch(err => {
          status.textContent = 'Failed to load images';
          console.warn('image picker load failed', err);
        });
    }

    function uploadFiles(files) {
      const arr = Array.from(files || []);
      if (!arr.length) return;
      let done = 0;
      const total = arr.length;
      let firstUploaded = null;
      status.textContent = 'Uploading ' + total + ' file' + (total === 1 ? '' : 's') + '…';
      Promise.all(arr.map(file => {
        const fd = new FormData();
        fd.append('file', file);
        fd.append('csrf_token', csrfToken());
        return fetch('/tspro/files/upload', {
          method: 'POST', body: fd, credentials: 'same-origin',
        }).then(r => r.json()).then(data => {
          done++;
          if (data && data.item && !firstUploaded) firstUploaded = data.item;
          return data && data.item;
        }).catch(err => { console.warn('upload failed', err); return null; });
      })).then(() => {
        status.textContent = 'Uploaded ' + done + '/' + total;
        reload().then(() => {
          // Auto-select the first newly-uploaded file: the writer
          // dropped it INTO the picker, so they obviously meant
          // "pick this one". Saves a follow-up click on the grid.
          if (firstUploaded && pendingPick) {
            // Hand back a dict shaped like the list-grid items so
            // the callback sees the same payload either way.
            pendingPick({
              ...firstUploaded,
              url: '/pub/' + firstUploaded.original_filename,
            });
            close();
          }
        });
      });
    }

    fileInput.addEventListener('change', e => {
      uploadFiles(e.target.files);
      fileInput.value = '';
    });
    drop.addEventListener('dragover', e => {
      e.preventDefault();
      drop.classList.add('is-drop-target');
    });
    drop.addEventListener('dragleave', () => drop.classList.remove('is-drop-target'));
    drop.addEventListener('drop', e => {
      e.preventDefault();
      drop.classList.remove('is-drop-target');
      uploadFiles(e.dataTransfer.files);
    });

    let searchT = null;
    search.addEventListener('input', () => {
      clearTimeout(searchT);
      searchT = setTimeout(() => renderGrid(search.value), 100);
    });

    modal.querySelectorAll('[data-close]').forEach(elm =>
      elm.addEventListener('click', () => close()));
    // Esc closes the picker — only while it's open, so we don't
    // collide with the global "Esc closes the palette" handler.
    function onKey(e) {
      if (e.key === 'Escape' && modal.classList.contains('open')) {
        close();
      }
    }

    function open(cb) {
      pendingPick = cb || null;
      search.value = '';
      modal.classList.add('open');
      modal.setAttribute('aria-hidden', 'false');
      document.body.style.overflow = 'hidden';
      document.addEventListener('keydown', onKey);
      reload();
      setTimeout(() => search.focus(), 30);
    }
    function close() {
      pendingPick = null;
      modal.classList.remove('open');
      modal.setAttribute('aria-hidden', 'true');
      document.body.style.overflow = '';
      document.removeEventListener('keydown', onKey);
    }

    _imgPicker = { open, close };
    return _imgPicker;
  }
  function openImageBrowser(onPick) {
    ensureImagePicker().open(onPick);
  }
  // Expose the picker so adjacent template scripts (e.g. the
  // featured-image control in `blog_edit.html`) can reuse it
  // without re-implementing the modal. Callback receives the
  // full MediaItem dict: { id, stored_filename, original_filename,
  // mime_type, type, url }.
  window.pbeOpenImageBrowser = openImageBrowser;

  Object.assign(P, { renderImage });
})();
