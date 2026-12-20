// SPDX-License-Identifier: AGPL-3.0-or-later
/* Reusable block editor.
   Usage:
     const editor = BlockEditor.mount(rootEl, {
       initial: [...sections],
       onSerialize: (json) => hiddenInput.value = json,
       allowedTypes: ['paragraph', ...],   // optional palette subset
       typographyFolded: true,             // optional: Typography closed
     });
   The host form should serialize via onSerialize in its submit handler.

   The last of the block_editor/ scripts, loaded in this order: catalog,
   controls, fields, image_browser, icon_lottie_body,
   officer_library_body, listing_body, hero_body, container_body,
   block_body, mount. Each adds to window.BlockEditorParts; this one
   holds mount() (the sections, the block cards, drag and drop, the
   revert buttons and the device bar) and window.BlockEditor.
*/
(function () {
  const P = window.BlockEditorParts;
  const { uid, BLOCK_TYPES, blankBlock, loadBlockEditorIconCatalog, findIconPathsInCatalog,
    el, segmented, switchify, iconEl } = P;

  function mount(root, opts) {
    opts = opts || {};
    const state = { sections: JSON.parse(JSON.stringify(opts.initial || [])) };
    // A lazy mount backs the structure navigator, which works from an
    // empty list; a titled placeholder section would add a heading.
    if (!opts.lazy && !state.sections.length) state.sections.push({ id: uid(), title: 'New Section', blocks: [] });

    root.classList.add('be-root');
    root.innerHTML = '';

    // Dispatch a bubbling `input` event from the editor root so any
    // ancestor save-bar / dirty-tracker that listens for native input
    // events on its enclosing form picks up state changes that don't
    // come from a real <input>/<select> (toggle clicks, programmatic
    // hidden-input writes, color clears, etc.). Native field edits
    // already bubble; this just covers the click-only paths.
    function notifyChange() {
      try { root.dispatchEvent(new Event('input', { bubbles: true })); }
      catch (_) { /* very old browsers */ }
    }

    const sectionsEl = el('div', { class: 'be-sections' });
    root.appendChild(sectionsEl);

    const addSectionBtn = el('button', {
      type: 'button', class: 'btn be-add-section',
      onclick: () => {
        state.sections.push({ id: uid(), title: 'New Section', blocks: [] });
        render();
      }
    }, ['+ Add section']);
    root.appendChild(addSectionBtn);

    // Focus: the id of the one block being edited, or null for the
    // whole tree. A focused render builds that block alone (no
    // sections, ancestors, siblings or nested children), so opening a
    // block's settings costs one block, not the page.
    let focusId = opts.focusId || null;
    function locate(id, blocks) {
      for (let bi = 0; bi < blocks.length; bi++) {
        const b = blocks[bi];
        if (b.id === id) return { list: blocks, block: b, index: bi };
        if (b.type === 'container' && b.data && Array.isArray(b.data.blocks)) {
          const hit = locate(id, b.data.blocks);
          if (hit) return hit;
        }
      }
      return null;
    }
    function locateBlock(id) {
      for (const sec of state.sections) {
        const hit = locate(id, sec.blocks || []);
        if (hit) return hit;
      }
      return null;
    }

    function render() {
      sectionsEl.innerHTML = '';
      root.classList.toggle('be-root--focus', !!focusId);
      if (focusId) {
        // A focused block that no longer exists (deleted) renders
        // nothing; the host closes the drawer on `blockremove`.
        const hit = locateBlock(focusId);
        if (hit) {
          const R = window.tspResponsive;
          if (R && R.available) sectionsEl.appendChild(fillDeviceBar(el('div', { class: 'be-device-bar' }), hit.block));
          const w = renderBlock(hit.list, hit.block, hit.index);
          w.classList.add('be-block-focused');
          sectionsEl.appendChild(w);
        }
        return;
      }
      state.sections.forEach((sec, idx) => sectionsEl.appendChild(renderSection(sec, idx)));
      // Sortable on sections
      Sortable.create(sectionsEl, {
        handle: '.be-section-drag',
        animation: 150,
        onEnd: (e) => {
          const [moved] = state.sections.splice(e.oldIndex, 1);
          state.sections.splice(e.newIndex, 0, moved);
          notifyChange();
        },
      });
    }

    // The device bar above a block's settings in the page builder:
    // which device the form edits, what that device sets itself (each
    // can go back to the larger device's value) and what the preview
    // found it couldn't vary.
    function fillDeviceBar(bar, b) {
      const R = window.tspResponsive;
      const dev = R.current();
      bar.innerHTML = '';
      bar.appendChild(segmented([
        ['desktop', 'icon:monitor', 'Desktop'], ['tablet', 'icon:tablet', 'Tablet'],
        ['phone', 'icon:smartphone', 'Phone'],
      ], dev, v => R.setDevice(v), 'be-device-seg'));
      const note = el('p', { class: 'be-device-note' });
      if (dev === 'desktop') {
        note.textContent = 'Every screen size, unless Tablet or Phone set their own.';
        const counts = R.DEVICES.map(x => [x, R.overrides(b.data, b.type, x).length]).filter(c => c[1]);
        if (counts.length) {
          note.appendChild(document.createTextNode(' ' + counts.map(c => R.NAMES[c[0]] + ' sets ' + c[1]).join(', ') + '.'));
        }
      } else {
        note.textContent = R.NAMES[dev] + ', ' + R.WIDTHS[dev] + 'px and narrower. Layout, spacing and type set here apply '
          + (dev === 'tablet' ? 'to tablets and phones' : 'to phones') + '; text, links and backgrounds are the same everywhere.';
      }
      bar.appendChild(note);
      const keys = R.overrides(b.data, b.type, dev);
      if (keys.length) {
        const from = dev === 'phone' ? 'Tablet or Desktop' : 'Desktop';
        const list = el('div', { class: 'be-device-keys' });
        keys.forEach(k => list.appendChild(el('button', {
          type: 'button', class: 'chip be-device-key', title: 'Use the ' + from + ' value',
          onclick: () => { R.reset(b.data, b.type, dev, k); render(); notifyChange(); },
        }, [R.keyName(k), iconEl('x')])));
        list.appendChild(el('button', {
          type: 'button', class: 'btn btn-sm be-device-reset',
          onclick: () => { R.reset(b.data, b.type, dev); render(); notifyChange(); },
        }, ['Reset ' + R.NAMES[dev]]));
        bar.appendChild(list);
      }
      const skips = R.skips(b.id, dev);
      if (skips.length) {
        const named = skips.filter(k => k !== '*').map(R.keyName);
        bar.appendChild(el('p', { class: 'be-device-warn' }, [named.length
          ? named.join(', ') + ' can\'t differ on ' + R.NAMES[dev] + ' for this block, so '
            + (named.length > 1 ? 'they stay' : 'it stays') + ' as on the larger screen.'
          : 'Some of these settings can\'t differ on ' + R.NAMES[dev] + ' for this block and stay as on the larger screen.']));
      }
      return bar;
    }
    // A block type's defaults: a blank block's data after its form has
    // been built once, so the values a form fills in for a missing key
    // count as defaults too.
    const defaultsCache = {};
    let buildingDefaults = false;
    function defaultsFor(type) {
      if (defaultsCache[type]) return defaultsCache[type];
      const blank = blankBlock(type);
      const prevHook = P.elHook;
      buildingDefaults = true;
      P.elHook = null;
      try { renderBlockBody(blank); } catch (_) { /* the blank data is still the default */ }
      finally { buildingDefaults = false; P.elHook = prevHook; }
      return (defaultsCache[type] = JSON.parse(JSON.stringify(blank.data || {})));
    }
    function sameValue(v, def) {
      if (v == null) return true;  // missing: the form shows the default
      if (def === undefined) return v === '' || v === false;
      if (typeof v === 'object' || typeof def === 'object') return JSON.stringify(v) === JSON.stringify(def);
      return String(v) === String(def);
    }
    // Is `key` set away from its default on `dev`? On Tablet or Phone a
    // per-device setting counts only when that device sets its own.
    function isSet(b, key, dev) {
      const R = window.tspResponsive;
      if (dev !== 'desktop' && !R.isShared(key, b.data[key])) return R.overrides(b.data, b.type, dev).indexOf(key) >= 0;
      return !sameValue(b.data[key], defaultsFor(b.type)[key]);
    }
    function revertKeys(b, keys, dev) {
      const R = window.tspResponsive;
      const defs = defaultsFor(b.type);
      keys.forEach(k => {
        if (dev !== 'desktop' && !R.isShared(k, b.data[k])) { R.reset(b.data, b.type, dev, k); return; }
        if (defs[k] === undefined) delete b.data[k];
        else b.data[k] = JSON.parse(JSON.stringify(defs[k]));
      });
      render();
      notifyChange();
    }
    // The revert button in each setting's heading, shown while that
    // setting differs from its default.
    function refreshReverts(wrap) {
      const R = window.tspResponsive;
      const st = wrap._reverts;
      if (!R || !st || !st.b.data) return;
      st.groups.forEach((keys, h) => {
        const off = Array.from(keys).filter(k => isSet(st.b, k, st.dev));
        const own = st.dev !== 'desktop' && off.some(k => !R.isShared(k, st.b.data[k]));
        R.setRevert(h, off.length > 0, () => revertKeys(st.b, off, st.dev),
          own ? 'Use the larger screen\'s value' : 'Revert to default');
      });
    }
    let revertsQueued = false;
    function queueReverts() {
      if (revertsQueued) return;
      revertsQueued = true;
      requestAnimationFrame(() => {
        revertsQueued = false;
        sectionsEl.querySelectorAll('.be-block').forEach(w => { if (w._reverts) refreshReverts(w); });
      });
    }
    root.addEventListener('input', queueReverts);
    root.addEventListener('change', queueReverts);
    root.addEventListener('click', queueReverts);

    function refreshDeviceBar() {
      const bar = focusId && sectionsEl.querySelector(':scope > .be-device-bar');
      const hit = bar && locateBlock(focusId);
      if (hit) fillDeviceBar(bar, hit.block);
    }
    document.addEventListener('tsp:device', () => { if (focusId) render(); });
    document.addEventListener('tsp:rs-skips', refreshDeviceBar);
    root.addEventListener('input', refreshDeviceBar);

    // Show one block (id) or the whole tree (null). Returns the
    // focused block's element, or null.
    function focus(id) {
      focusId = id || null;
      render();
      return focusId ? sectionsEl.querySelector('.be-block-focused') : null;
    }

    // Locate the blocks-array (`sec.blocks` or a container's
    // `data.blocks`) by the parent's id. Sections and container blocks
    // both expose a unique `id` — the data-blocks-parent attribute on
    // the rendered `.be-blocks` div carries that id, so cross-parent
    // drags can resolve source + destination via this lookup.
    function findBlocksById(id) {
      for (const sec of state.sections) {
        if (sec.id === id) return sec.blocks;
        const found = findContainerBlocks(sec.blocks, id);
        if (found) return found;
      }
      return null;
    }
    function findContainerBlocks(blocks, id) {
      for (const b of blocks) {
        if (b.type === 'container' && b.data) {
          if (b.id === id) return b.data.blocks || (b.data.blocks = []);
          const nested = findContainerBlocks(b.data.blocks || [], id);
          if (nested) return nested;
        }
      }
      return null;
    }

    function renderSection(sec, idx) {
      const wrap = el('div', { class: 'be-section', 'data-id': sec.id });
      const head = el('div', { class: 'be-section-head' }, [
        el('span', { class: 'be-section-drag', title: 'Drag to reorder' }, [iconEl('grip-vertical')]),
        // Sections are grouped with container blocks now. A section that
        // already has a title (older pages show it as a heading) keeps
        // an input so it can be edited or cleared; new ones get none.
        (sec.title ? el('input', {
          type: 'text', class: 'be-section-title', value: sec.title || '',
          placeholder: 'Section heading (clear to remove)',
          title: 'Shown as a heading on the page. Newer pages use a Heading block instead.',
          oninput: (e) => { sec.title = e.target.value; },
        }) : el('span', { class: 'be-section-untitled muted smaller' }, ['Section'])),
        el('button', {
          type: 'button', class: 'icon-btn be-remove', title: 'Delete section',
          onclick: () => {
            if (!confirm('Delete this section and its blocks?')) return;
            state.sections.splice(idx, 1); render(); notifyChange();
          }
        }, [iconEl('x')]),
      ]);
      wrap.appendChild(head);
      // Section's blocks-list + +Add bar (shared with containers via
      // the renderBlocksList helper below).
      const list = renderBlocksList(sec.blocks, sec.id);
      wrap.appendChild(list.blocksEl);
      wrap.appendChild(list.addBar);
      return wrap;
    }

    // Shared renderer for any blocks-array — used by both sections and
    // containers. `parentId` matches a section's id or a container's id,
    // and is written into data-blocks-parent so Sortable's onAdd can
    // resolve the source / destination arrays via findBlocksById.
    function renderBlocksList(blocks, parentId) {
      const blocksEl = el('div', {
        class: 'be-blocks', 'data-blocks-parent': parentId,
      });
      blocks.forEach((b, bi) => blocksEl.appendChild(renderBlock(blocks, b, bi)));

      Sortable.create(blocksEl, {
        group: 'be-blocks',
        handle: '.be-block-drag',
        animation: 150,
        onAdd: (e) => moveBlockBetween(e),
        onEnd: (e) => {
          if (e.from === e.to) {
            const [moved] = blocks.splice(e.oldIndex, 1);
            blocks.splice(e.newIndex, 0, moved);
            notifyChange();
          }
        },
      });

      const addBar = el('div', { class: 'be-add-block-bar' });
      // Optional palette restriction. When the host passes
      // `allowedTypes: ['paragraph', 'image', ...]`, only those block
      // buttons are offered (used by the Popups editor to hide the
      // homepage-section blocks that need the page editor's dedicated
      // modals). Omitted/empty → the full BLOCK_TYPES catalog.
      const _allowed = Array.isArray(opts.allowedTypes) && opts.allowedTypes.length
        ? opts.allowedTypes : null;
      BLOCK_TYPES.filter(bt => !_allowed || _allowed.indexOf(bt.type) !== -1).forEach(bt => {
        addBar.appendChild(el('button', {
          type: 'button', class: 'btn btn-sm be-add-block', title: `Add ${bt.label}`,
          onclick: () => {
            blocks.push(blankBlock(bt.type));
            render();
            notifyChange();
          },
        }, [bt.icon + ' ' + bt.label]));
      });
      return { blocksEl, addBar };
    }

    function moveBlockBetween(e) {
      // Cross-parent drag (between sections, between containers, or
      // between a section and a nested container). The data-blocks-
      // parent attribute on each `.be-blocks` div carries the id we
      // resolve into a blocks array via findBlocksById.
      const fromEl = e.from;
      const toEl = e.to;
      const fromId = fromEl && fromEl.dataset && fromEl.dataset.blocksParent;
      const toId = toEl && toEl.dataset && toEl.dataset.blocksParent;
      const fromList = fromId && findBlocksById(fromId);
      const toList = toId && findBlocksById(toId);
      if (!fromList || !toList) return;
      const [moved] = fromList.splice(e.oldIndex, 1);
      toList.splice(e.newIndex, 0, moved);
      notifyChange();
    }

    function renderBlock(parentBlocks, b, bi) {
      const wrap = el('div', { class: 'be-block be-block-' + b.type, 'data-id': b.id });
      const head = el('div', { class: 'be-block-head' }, [
        el('span', { class: 'be-block-drag', title: 'Drag to reorder' }, [iconEl('grip-vertical')]),
        el('span', { class: 'be-block-type' }, [b.type]),
        el('button', {
          type: 'button', class: 'icon-btn be-remove', title: 'Remove block',
          onclick: () => removeBlock(parentBlocks, bi),
        }, [iconEl('x')]),
      ]);
      wrap.appendChild(head);
      // On Tablet or Phone the form edits that device's view of the
      // data (static/js/responsive.js); every control is unchanged.
      const R = window.tspResponsive;
      const dev = R ? R.current() : 'desktop';
      const marking = !!(R && R.available && b.data);
      let body;
      if (R && b.data && !buildingDefaults) {
        // Each control created takes the keys read since the one
        // before it, so its heading can show the device and a revert.
        const real = b.data;
        const read = new Set();
        const controls = [];
        const prevHook = P.elHook;
        // A key read again moves to the end: the order says which keys
        // were read last before each control was made.
        b.data = R.view(real, b.type, dev, k => { read.delete(k); read.add(k); });
        // A select's options may be made before or after it; what was
        // read for an option goes to the select it ends up in.
        const options = [];
        P.elHook = n => {
          // A hidden input only carries a value for another control.
          if (!read.size || (n.tagName === 'INPUT' && n.type === 'hidden')) return;
          if (n.tagName === 'OPTION') {
            options.push({ el: n, keys: Array.from(read) });
            read.clear();
          } else if (/^(INPUT|SELECT|TEXTAREA)$/.test(n.tagName)
              || (n.tagName === 'BUTTON' && Array.prototype.some.call(n.attributes, a => a.name.startsWith('data-')))) {
            controls.push({ el: n, keys: Array.from(read) });
            read.clear();
          }
        };
        try { body = renderBlockBody(b); } finally { b.data = real; P.elHook = prevHook; }
        options.forEach(o => {
          const sel = o.el.closest('select');
          if (!sel) return;
          let c = controls.find(x => x.el === sel);
          if (!c) controls.push(c = { el: sel, keys: [] });
          o.keys.forEach(k => {
            const i = c.keys.indexOf(k);
            if (i >= 0) c.keys.splice(i, 1);
            c.keys.push(k);
          });
        });
        // A key read before several controls belongs to the one it was
        // read closest to: a control reads its own value as it is made,
        // while a preview, or a row checking the style to decide what
        // shows, reads it earlier among other keys.
        // On a tie, the control that read fewer keys (not a block of
        // defaults filled in at the top). A control with no heading
        // still takes its keys, so they aren't shown on a neighbour's.
        const best = new Map();  // key -> { h, dist, n }
        controls.forEach(c => {
          const h = R.revertHeadingOf(c.el);
          const n = c.keys.length;
          c.keys.forEach((k, i) => {
            if (R.isContent(k)) return;
            const dist = n - 1 - i;
            const was = best.get(k);
            if (!was || dist < was.dist || (dist === was.dist && n < was.n)) best.set(k, { h, dist, n });
          });
        });
        const groups = new Map();
        best.forEach((v, k) => {
          if (!v.h) return;
          if (!groups.has(v.h)) groups.set(v.h, new Set());
          groups.get(v.h).add(k);
        });
        if (marking) {
          const own = new Set(R.overrides(real, b.type, dev));
          R.mark(Array.from(groups, ([head, keys]) => {
            const ks = Array.from(keys);
            return { head, keys: ks, own: ks.some(k => own.has(k)) };
          }), dev);
        }
        wrap._reverts = { b, dev, groups };
        refreshReverts(wrap);
      } else {
        body = renderBlockBody(b);
      }
      switchify(body);
      wrap.appendChild(body);
      // Containers render their own children list + +Add bar after the
      // settings panels. The recursion happens in renderContainerBody,
      // not here — keeps the wrap shape consistent for every type.
      return wrap;
    }

    // Centralised block-removal so container deletions don't silently
    // lose their children. When the block being removed is a container
    // with non-empty `data.blocks`, the children are extracted before
    // the splice and shipped on a `blockremove` CustomEvent — the page
    // editor's structure-card listener then drops them into the
    // "Unplaced blocks" card so they survive the delete without a
    // refresh. Empty containers (and every other block type) just
    // splice straight out.
    function removeBlock(parentBlocks, bi) {
      const removed = parentBlocks[bi];
      let liftedChildren = [];
      if (removed && removed.type === 'container'
          && removed.data && Array.isArray(removed.data.blocks)
          && removed.data.blocks.length) {
        liftedChildren = removed.data.blocks.slice();
        const n = liftedChildren.length;
        const msg = `Delete this container?\n\n`
                  + `Its ${n} block${n === 1 ? '' : 's'} `
                  + `will move to "Unplaced blocks" so nothing is lost.`;
        if (!confirm(msg)) return;
      }
      parentBlocks.splice(bi, 1);
      render();
      notifyChange();
      try {
        root.dispatchEvent(new CustomEvent('blockremove', {
          bubbles: true,
          detail: {
            id: (removed && removed.id) || null,
            type: (removed && removed.type) || null,
            liftedChildren: liftedChildren,
          },
        }));
      } catch (_) {}
    }

    // The settings forms come from the other block_editor/ scripts, each
    // built once per editor with `m`: this editor's options, state and
    // the functions the forms share, in the order they need each other.
    const m = {
      opts, notifyChange, render, renderBlocksList,
      get focusId() { return focusId; },
    };
    ['fields', 'imageBrowser', 'iconLottieBody', 'officerLibraryBody', 'listingBody',
      'heroBody', 'containerBody', 'blockBody'].forEach(k => Object.assign(m, P[k](m)));
    const { renderBlockBody } = m;

    function serialize() {
      return JSON.stringify(state.sections);
    }

    // `lazy`: build nothing until focus() asks for a block or the tree.
    if (!opts.lazy) render();
    return { serialize, getState: () => state.sections, focus };
  }

  // The hero modal's button preview needs the same catalog lookup to
  // render a real icon instead of a `[name]` placeholder. Exported here
  // rather than duplicated so both share one fetch + one cache.
  window.BlockEditor = {
    mount,
    // Fresh `{id, type, data}` with the same defaults the editor uses,
    // so the structure navigator creates blocks identical to these.
    blankBlock,
    iconCatalog: loadBlockEditorIconCatalog,
    iconPaths: findIconPathsInCatalog,
  };
})();
