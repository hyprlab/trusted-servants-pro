/* Blog post body — visual drag-and-drop block editor.
 *
 * Self-contained module bound to the markup in `templates/blog_edit.html`.
 * State lives in a single `blocks` array (a list of {id, type, data}
 * objects). Every mutation re-renders the canvas; every render seeds
 * the form's hidden `body_blocks_json` input via the `commit()` helper,
 * so a normal form submit round-trips the latest tree without any
 * "did the editor flush?" race.
 *
 * Drag-and-drop is split across two DataTransfer payloads:
 *   • "application/x-pbe-new" — fired by palette tiles. Drop creates
 *     a fresh block at the insertion index.
 *   • "application/x-pbe-move" — fired by an existing block's drag
 *     handle. Drop reorders the block to the insertion index.
 * A single drop handler on the canvas dispatches on whichever
 * payload the event carries.
 *
 * Split by concern into post_body_editor/, loaded in this order:
 * state.js (the blocks, their ids, saving them to the form, a new
 * block's defaults), helpers.js (el, icons, segmented controls),
 * image.js (the Image block and the image library picker), blocks.js
 * (the other block forms), canvas.js (rendering, block actions, drag
 * and drop, the palette and boot). They share window.PostBodyEditorParts,
 * which this file starts only when the page has the editor.
 */
(function () {
  'use strict';

  const canvas = document.getElementById('pbe-canvas');
  const hidden = document.getElementById('pbe-blocks-json');
  const legacyBody = document.getElementById('pbe-legacy-body');
  const palette = document.querySelector('[data-pbe-palette]');
  if (!canvas || !hidden || !palette) return;

  // ── State ────────────────────────────────────────────────────────
  // `blocks` is the source of truth; every render walks it. IDs are
  // ephemeral (assigned client-side) so reorder / duplicate / delete
  // don't need to round-trip through the server. Persistence is via
  // the hidden form input which holds `{type, data}` only (the IDs
  // are stripped on serialise).
  let blocks = [];
  let idSeq = 1;
  const nextId = () => 'b' + (idSeq++);

  function loadInitial() {
    const raw = (hidden.value || '').trim();
    if (!raw) return;
    try {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed)) {
        blocks = parsed.map(b => assignIds(b));
      }
    } catch (err) {
      console.warn('post body editor: malformed JSON, starting empty', err);
    }
  }

  // Recursively stamp a fresh ephemeral id on every block + every
  // child of a Section. Storage doesn't carry ids — they're only
  // for the editor's drag-and-drop / move bookkeeping — so the loader
  // mints fresh ones on every page load.
  function assignIds(b) {
    const data = b.data || {};
    const out = { id: nextId(), type: b.type, data: data };
    if (b.type === 'section' && Array.isArray(data.blocks)) {
      out.data = Object.assign({}, data, {
        blocks: data.blocks.map(child => assignIds(child)),
      });
    }
    return out;
  }

  // Serialise a block stripped of its ephemeral id (and recursively
  // for Sections). Only `type` + `data` are persisted.
  function stripBlock(b) {
    const data = b.data || {};
    if (b.type === 'section' && Array.isArray(data.blocks)) {
      return {
        type: b.type,
        data: Object.assign({}, data, {
          blocks: data.blocks.map(stripBlock),
        }),
      };
    }
    return { type: b.type, data: data };
  }

  // Set once the first render is done, so building the editor from the
  // saved blocks doesn't count as an edit.
  let booted = false;
  function commit() {
    const payload = blocks.map(stripBlock);
    const before = hidden.value;
    hidden.value = JSON.stringify(payload);
    // Tell the page's save bar (content_editor.js): a script-set value
    // fires no input event of its own.
    if (booted && hidden.value !== before && hidden.form) {
      hidden.form.dispatchEvent(new CustomEvent('editor:changed'));
    }
    // The legacy markdown body stays in the hidden `body` field, but
    // once the editor has any blocks at all the public render reads
    // blocks first — so clear `body` to avoid stale Markdown poking
    // through if the post is ever rolled back to legacy mode.
    if (legacyBody && blocks.length > 0) {
      legacyBody.value = '';
    }
  }

  // ── Block templates ──────────────────────────────────────────────
  // Each entry shapes the default `data` for a fresh block of that
  // type. Keep in sync with `_sanitize_blog_block_data` in routes/blog_blocks.py
  // so client defaults survive the round-trip.
  const BLOCK_DEFAULTS = {
    paragraph: () => ({ md: '' }),
    heading:   () => ({ level: 2, text: '' }),
    image:     () => ({ src: '', alt: '', caption: '', align: 'center', width_pct: 100 }),
    button:    () => ({ label: 'Click here', url: '', style: 'primary', align: 'left', new_tab: false }),
    list:      () => ({ ordered: false, items: [''] }),
    quote:     () => ({ text: '', author: '' }),
    callout:   () => ({ variant: 'info', title: '', md: '' }),
    separator: () => ({}),
    video:     () => ({ url: '', caption: '' }),
    code:      () => ({ lang: '', code: '' }),
    section:   () => ({ margin_top: 3, margin_bottom: 3, blocks: [] }),
  };

  const BLOCK_LABELS = {
    paragraph: 'Paragraph', heading:   'Heading',  image: 'Image',
    button:    'Button',    list:      'List',     quote: 'Quote',
    callout:   'Callout',   separator: 'Divider',  video: 'Video',
    code:      'Code',      section:   'Section',
  };

  // Section can hold nested blocks but the schema is intentionally
  // flat after that — a Section can't contain another Section. The
  // server sanitizer enforces the same cap; this client check keeps
  // the palette from offering Section drops inside an existing
  // section so the UI matches storage.
  function canHostSections(host) {
    return host === blocks;
  }

  window.PostBodyEditorParts = {
    canvas, palette, nextId, loadInitial, assignIds, stripBlock, commit,
    BLOCK_DEFAULTS, BLOCK_LABELS, canHostSections,
    // loadInitial() replaces the list, so read it through here.
    get blocks() { return blocks; },
    set booted(v) { booted = v; },
  };
})();
