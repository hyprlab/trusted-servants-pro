/* Blog post body editor: every block's form but the Image block's,
   and RENDERERS, which picks the form for a block type. */
(function () {
  'use strict';

  const P = window.PostBodyEditorParts;
  if (!P) return;
  const { commit, el, svgIcon, bindInput, renderSegmented, autosize, renderImage } = P;

  // ── Per-block editor bodies ──────────────────────────────────────
  // Each function returns the *contents* of a block (everything
  // between the chrome and the toolbar). They mutate `b.data` in
  // place and call `commit()` after each input event so save-on-blur
  // isn't needed — the form's hidden field always reflects the live
  // state.

  function renderParagraph(b) {
    return el('div', { class: 'pbe-block-body' }, [
      (() => {
        const ta = el('textarea', {
          class: 'pbe-input pbe-textarea pbe-paragraph-input',
          rows: 4,
          placeholder: 'Write your text here. **Bold**, *italic*, [link](https://example.com), and other Markdown work inline.',
        });
        ta.value = b.data.md || '';
        autosize(ta);
        bindInput(ta, v => b.data.md = v);
        return ta;
      })(),
    ]);
  }

  function renderHeading(b) {
    const sel = el('select', { class: 'pbe-input pbe-select pbe-heading-level' });
    [2, 3, 4].forEach(n => {
      const opt = el('option', { value: n }, ['Heading ' + n]);
      if ((b.data.level || 2) === n) opt.selected = true;
      sel.appendChild(opt);
    });
    sel.addEventListener('change', e => {
      b.data.level = parseInt(e.target.value, 10) || 2;
      commit();
      // Live-restyle the placeholder so the writer sees H2 vs H3 size
      // immediately rather than waiting on a re-render.
      const input = sel.parentElement.querySelector('.pbe-heading-input');
      if (input) input.dataset.level = b.data.level;
    });

    const input = el('input', {
      type: 'text',
      class: 'pbe-input pbe-heading-input',
      placeholder: 'Section heading…',
      dataset: { level: String(b.data.level || 2) },
    });
    input.value = b.data.text || '';
    bindInput(input, v => b.data.text = v);

    return el('div', { class: 'pbe-block-body pbe-heading-body' }, [sel, input]);
  }

  function renderButton(b) {
    const label = el('input', {
      type: 'text', class: 'pbe-input',
      placeholder: 'Button label (e.g. "Read the full guide")',
    });
    label.value = b.data.label || '';
    bindInput(label, v => b.data.label = v);

    const url = el('input', {
      type: 'text', class: 'pbe-input',
      placeholder: 'https://example.com  or  /relative/path',
    });
    url.value = b.data.url || '';
    bindInput(url, v => b.data.url = v);

    const styleGroup = renderSegmented(
      [['primary', 'Primary'], ['secondary', 'Secondary']],
      b.data.style || 'primary',
      v => { b.data.style = v; commit(); }
    );
    const alignGroup = renderSegmented(['left', 'center', 'right'],
      b.data.align || 'left', v => { b.data.align = v; commit(); });

    const newTab = el('label', { class: 'pbe-check' }, [
      (() => {
        const cb = el('input', { type: 'checkbox' });
        cb.checked = !!b.data.new_tab;
        cb.addEventListener('change', e => { b.data.new_tab = e.target.checked; commit(); });
        return cb;
      })(),
      el('span', {}, ['Open in new tab']),
    ]);

    return el('div', { class: 'pbe-block-body pbe-button-body' }, [
      label, url,
      el('div', { class: 'pbe-row pbe-button-controls' }, [
        el('label', { class: 'pbe-mini-label' }, ['Style', styleGroup]),
        el('label', { class: 'pbe-mini-label' }, ['Align', alignGroup]),
        newTab,
      ]),
    ]);
  }

  function renderList(b) {
    if (!Array.isArray(b.data.items)) b.data.items = [''];

    const orderedToggle = renderSegmented(
      [['false', 'Bulleted'], ['true', 'Numbered']],
      b.data.ordered ? 'true' : 'false',
      v => { b.data.ordered = (v === 'true'); commit(); rerenderItems(); }
    );

    const itemsList = el('ul', { class: 'pbe-list-items' });
    function rerenderItems() {
      itemsList.className = 'pbe-list-items' + (b.data.ordered ? ' is-ordered' : '');
      itemsList.innerHTML = '';
      b.data.items.forEach((item, idx) => {
        const input = el('input', {
          type: 'text', class: 'pbe-input pbe-list-item-input',
          placeholder: 'List item — Markdown OK',
        });
        input.value = item || '';
        input.addEventListener('input', e => { b.data.items[idx] = e.target.value; commit(); });
        // Enter at end of last item creates a fresh row; Backspace
        // on an empty item removes it (and focuses the previous).
        input.addEventListener('keydown', e => {
          if (e.key === 'Enter') {
            e.preventDefault();
            b.data.items.splice(idx + 1, 0, '');
            commit(); rerenderItems();
            const inputs = itemsList.querySelectorAll('.pbe-list-item-input');
            if (inputs[idx + 1]) inputs[idx + 1].focus();
          } else if (e.key === 'Backspace' && !input.value && b.data.items.length > 1) {
            e.preventDefault();
            b.data.items.splice(idx, 1);
            commit(); rerenderItems();
            const inputs = itemsList.querySelectorAll('.pbe-list-item-input');
            const focusIdx = Math.max(0, idx - 1);
            if (inputs[focusIdx]) {
              inputs[focusIdx].focus();
              const v = inputs[focusIdx].value;
              inputs[focusIdx].setSelectionRange(v.length, v.length);
            }
          }
        });
        const remove = el('button', {
          type: 'button', class: 'pbe-list-item-remove',
          title: 'Remove item', 'aria-label': 'Remove list item',
          onclick: () => {
            if (b.data.items.length <= 1) {
              b.data.items[0] = '';
              input.value = '';
            } else {
              b.data.items.splice(idx, 1);
            }
            commit(); rerenderItems();
          },
        });
        remove.innerHTML = svgIcon('x');
        itemsList.appendChild(el('li', { class: 'pbe-list-item' }, [input, remove]));
      });
    }
    rerenderItems();

    const addBtn = el('button', {
      type: 'button', class: 'btn btn-sm pbe-list-add',
      onclick: () => { b.data.items.push(''); commit(); rerenderItems(); },
    });
    addBtn.innerHTML = svgIcon('plus') + '<span>Add item</span>';

    return el('div', { class: 'pbe-block-body pbe-list-body' }, [
      el('div', { class: 'pbe-row' }, [
        el('label', { class: 'pbe-mini-label' }, ['Style', orderedToggle]),
      ]),
      itemsList,
      addBtn,
    ]);
  }

  function renderQuote(b) {
    const text = el('textarea', {
      class: 'pbe-input pbe-textarea',
      rows: 3,
      placeholder: 'The quoted text…',
    });
    text.value = b.data.text || '';
    autosize(text);
    bindInput(text, v => b.data.text = v);

    const author = el('input', {
      type: 'text', class: 'pbe-input',
      placeholder: 'Attribution — name or source (optional)',
    });
    author.value = b.data.author || '';
    bindInput(author, v => b.data.author = v);

    return el('div', { class: 'pbe-block-body pbe-quote-body' }, [text, author]);
  }

  function renderCallout(b) {
    const variantGroup = renderSegmented(
      [['info', 'Info'], ['success', 'Success'], ['warn', 'Warn'], ['danger', 'Danger']],
      b.data.variant || 'info',
      v => {
        b.data.variant = v; commit();
        // Re-color the host wrapper so the writer sees the variant
        // they're choosing without waiting on a full re-render.
        const wrap = variantGroup.closest('.pbe-block');
        if (wrap) {
          wrap.dataset.calloutVariant = v;
        }
      }
    );

    const title = el('input', {
      type: 'text', class: 'pbe-input',
      placeholder: 'Title (optional)',
    });
    title.value = b.data.title || '';
    bindInput(title, v => b.data.title = v);

    const body = el('textarea', {
      class: 'pbe-input pbe-textarea',
      rows: 3,
      placeholder: 'Note body — Markdown supported.',
    });
    body.value = b.data.md || '';
    autosize(body);
    bindInput(body, v => b.data.md = v);

    return el('div', { class: 'pbe-block-body pbe-callout-body' }, [
      el('div', { class: 'pbe-row' }, [
        el('label', { class: 'pbe-mini-label' }, ['Variant', variantGroup]),
      ]),
      title, body,
    ]);
  }

  function renderSeparator(b) {
    return el('div', { class: 'pbe-block-body pbe-separator-body' }, [
      el('div', { class: 'pbe-sep-preview' }, [el('hr')]),
      el('p', { class: 'pbe-mini-help muted' }, [
        'A simple horizontal rule. Drag to reorder; no settings.',
      ]),
    ]);
  }

  function renderVideo(b) {
    const url = el('input', {
      type: 'text', class: 'pbe-input',
      placeholder: 'YouTube / Vimeo URL or a self-hosted MP4 link',
    });
    url.value = b.data.url || '';
    bindInput(url, v => { b.data.url = v; repaintPreview(); });

    const caption = el('input', {
      type: 'text', class: 'pbe-input',
      placeholder: 'Caption (optional)',
    });
    caption.value = b.data.caption || '';
    bindInput(caption, v => b.data.caption = v);

    const preview = el('div', { class: 'pbe-video-preview' });
    function repaintPreview() {
      preview.innerHTML = '';
      const u = (b.data.url || '').trim();
      if (!u) {
        preview.appendChild(el('div', { class: 'pbe-image-empty' }, ['Paste a video URL above to preview.']));
        return;
      }
      const embed = videoEmbed(u);
      if (embed.kind === 'iframe') {
        preview.appendChild(el('iframe', {
          src: embed.url, allow: 'accelerometer; encrypted-media; picture-in-picture',
          allowfullscreen: '', loading: 'lazy',
        }));
      } else {
        const v = el('video', { controls: '', preload: 'metadata' }, []);
        v.appendChild(el('source', { src: u }));
        preview.appendChild(v);
      }
    }
    repaintPreview();

    return el('div', { class: 'pbe-block-body pbe-video-body' }, [
      preview, url, caption,
    ]);
  }

  function videoEmbed(u) {
    if (u.includes('youtube.com/watch')) {
      const id = u.split('v=')[1].split('&')[0];
      return { kind: 'iframe', url: 'https://www.youtube-nocookie.com/embed/' + id };
    }
    if (u.includes('youtu.be/')) {
      const id = u.split('youtu.be/')[1].split('?')[0];
      return { kind: 'iframe', url: 'https://www.youtube-nocookie.com/embed/' + id };
    }
    if (u.includes('vimeo.com/')) {
      const id = u.split('vimeo.com/')[1].split('?')[0].split('/')[0];
      return { kind: 'iframe', url: 'https://player.vimeo.com/video/' + id };
    }
    return { kind: 'video', url: u };
  }

  function renderCode(b) {
    const lang = el('input', {
      type: 'text', class: 'pbe-input pbe-code-lang',
      placeholder: 'Language (e.g. python, js, sql) — optional',
    });
    lang.value = b.data.lang || '';
    bindInput(lang, v => b.data.lang = v);

    const code = el('textarea', {
      class: 'pbe-input pbe-textarea pbe-code-input',
      rows: 6, spellcheck: 'false',
      placeholder: '// paste your code here',
    });
    code.value = b.data.code || '';
    autosize(code);
    bindInput(code, v => b.data.code = v);

    return el('div', { class: 'pbe-block-body pbe-code-body' }, [lang, code]);
  }

  function renderSection(b) {
    // Margin controls — top + bottom, in rem. Stored as numbers so
    // the sanitiser can clamp; the renderer slaps "rem" on it.
    if (typeof b.data.margin_top    !== 'number') b.data.margin_top    = 3;
    if (typeof b.data.margin_bottom !== 'number') b.data.margin_bottom = 3;

    function marginInput(key, label) {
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

    const controls = el('div', { class: 'pbe-section-controls' }, [
      marginInput('margin_top', 'Top margin'),
      marginInput('margin_bottom', 'Bottom margin'),
    ]);

    const inner = P.renderSectionCanvas(b, b.data.blocks);

    return el('div', { class: 'pbe-block-body pbe-section-body' }, [
      controls,
      inner,
    ]);
  }

  const RENDERERS = {
    paragraph: renderParagraph,
    heading:   renderHeading,
    image:     renderImage,
    button:    renderButton,
    list:      renderList,
    quote:     renderQuote,
    callout:   renderCallout,
    separator: renderSeparator,
    video:     renderVideo,
    code:      renderCode,
    section:   renderSection,
  };

  Object.assign(P, { renderParagraph, RENDERERS });
})();
