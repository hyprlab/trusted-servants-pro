// SPDX-License-Identifier: AGPL-3.0-or-later
/* Block editor: the image browser dialog (the media library's images,
   with an upload) and the image and Lottie file uploads. */
(function () {

  window.BlockEditorParts.imageBrowser = function (m) {
    // ── Image browser modal (lazy-created) ─────────────────────────
    // Shared across every Image block on the page — built on first
    // open via `openImageBrowser`. Fetches /tspro/files/images.json
    // and renders a thumbnail grid; tile click fires a one-shot
    // selection callback. Inline upload via /tspro/files/upload.
    function imageBrowserCsrf() {
      // Pull the page-edit form's CSRF token; falls back to a blank
      // string so an unconfigured environment still gets a clear
      // server-side 400 instead of a silent client-side crash.
      const inp = document.querySelector('input[name="csrf_token"]');
      return inp ? inp.value : '';
    }
    let _imgPicker = null;
    function ensureImageBrowserModal() {
      if (_imgPicker) return _imgPicker;
      const modal = document.createElement('div');
      modal.className = 'modal fe-image-picker-modal';
      modal.id = 'be-image-picker';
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
      modal.querySelectorAll('[data-close]').forEach(el =>
        el.addEventListener('click', () => closeImageBrowser()));
      const grid = modal.querySelector('[data-grid]');
      const empty = modal.querySelector('.be-image-picker-empty');
      const search = modal.querySelector('.be-image-picker-search');
      const status = modal.querySelector('.be-image-picker-status');
      const fileInput = modal.querySelector('input[type=file]');
      const drop = modal.querySelector('.be-image-picker-drop');

      let pendingPick = null;
      let allItems = [];

      function render(filter) {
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
          tile.innerHTML =
            '<span class="be-image-picker-thumb">' +
              '<img src="' + (it.url || '') + '" alt="" loading="lazy">' +
            '</span>' +
            '<span class="be-image-picker-name">' +
              (it.original_filename || '').replace(/[<>"&]/g, '') +
            '</span>';
          tile.addEventListener('click', () => {
            if (pendingPick) pendingPick(it.url);
            closeImageBrowser();
          });
          grid.appendChild(tile);
        });
      }

      async function reload(q) {
        status.textContent = 'Loading…';
        try {
          const r = await fetch('/tspro/files/images.json' +
            (q ? '?q=' + encodeURIComponent(q) : ''),
            { credentials: 'same-origin' });
          const data = await r.json();
          allItems = (data && data.items) || [];
          render(search.value);
          status.textContent = allItems.length + ' image' + (allItems.length === 1 ? '' : 's') + ' in library';
        } catch (err) {
          status.textContent = 'Failed to load images';
          console.warn('image picker load failed', err);
        }
      }

      function uploadFiles(files) {
        const arr = Array.from(files || []);
        if (!arr.length) return;
        const csrf = imageBrowserCsrf();
        let done = 0; const total = arr.length;
        let firstUploaded = null;
        status.textContent = `Uploading ${total} file${total === 1 ? '' : 's'}…`;
        Promise.all(arr.map(file => {
          const fd = new FormData();
          fd.append('file', file);
          fd.append('csrf_token', csrf);
          return fetch('/tspro/files/upload', {
            method: 'POST', body: fd, credentials: 'same-origin',
          }).then(r => r.json()).then(data => {
            done++;
            if (data && data.item && !firstUploaded) firstUploaded = data.item;
            return data && data.item;
          }).catch(err => { console.warn('upload failed', err); return null; });
        })).then(results => {
          status.textContent = `Uploaded ${done}/${total}`;
          // Auto-select the first uploaded file when the picker was
          // opened with a pending callback — the admin's intent was
          // "I want THIS image", so dropping a new one straight in
          // is the lowest-friction path.
          reload().then(() => {
            if (firstUploaded && pendingPick) {
              const url = '/pub/' + firstUploaded.original_filename;
              pendingPick(url);
              closeImageBrowser();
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
        searchT = setTimeout(() => render(search.value), 100);
      });

      _imgPicker = {
        modal,
        open(cb) {
          pendingPick = cb;
          search.value = '';
          modal.classList.add('open');
          modal.setAttribute('aria-hidden', 'false');
          document.body.style.overflow = 'hidden';
          reload();
          setTimeout(() => search.focus(), 30);
        },
        close() {
          pendingPick = null;
          modal.classList.remove('open');
          modal.setAttribute('aria-hidden', 'true');
          document.body.style.overflow = '';
        },
      };
      return _imgPicker;
    }
    function openImageBrowser(onPick) {
      ensureImageBrowserModal().open(onPick);
    }
    function closeImageBrowser() {
      if (_imgPicker) _imgPicker.close();
    }
    function uploadImageFile(file, onSrc) {
      // Inline upload from the image block's "Upload new" button —
      // skips the picker grid; uploads, then immediately sets the
      // block's src to the new file's public URL.
      if (!file) return;
      const fd = new FormData();
      fd.append('file', file);
      fd.append('csrf_token', imageBrowserCsrf());
      fetch('/tspro/files/upload', {
        method: 'POST', body: fd, credentials: 'same-origin',
      }).then(r => r.json()).then(data => {
        if (data && data.item && data.item.original_filename) {
          onSrc('/pub/' + data.item.original_filename);
        }
      }).catch(err => console.warn('upload failed', err));
    }

    function uploadLottieFile(file, onSrc) {
      // Inline upload — same /tspro/files/upload endpoint the image
      // block uses (no MIME filter on the server). On success we resolve
      // the public URL and hand it to the block via the onSrc callback.
      if (!file) return;
      const fd = new FormData();
      fd.append('file', file);
      fd.append('csrf_token', imageBrowserCsrf());
      fetch('/tspro/files/upload', {
        method: 'POST', body: fd, credentials: 'same-origin',
      }).then(r => r.json()).then(data => {
        if (data && data.item && data.item.original_filename) {
          onSrc('/pub/' + data.item.original_filename);
        }
      }).catch(err => console.warn('lottie upload failed', err));
    }

    return { imageBrowserCsrf, openImageBrowser, uploadImageFile, uploadLottieFile };
  };
})();
