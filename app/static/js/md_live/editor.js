// SPDX-License-Identifier: AGPL-3.0-or-later
// The Markdown editor that shows the text as it will look (md_live/), on
// CodeMirror. The textarea of the form stays the field: it is hidden, and has
// what is typed here at all times; text a script puts in it shows here too. The
// buttons above are in admin/ui-helpers.js, and write in an "area": the text or
// a cell of a table.
"use strict";
{
  const CM = window.CodeMirror;
  const { Compartment, EditorSelection, EditorState, EditorView, Prec, keymap, syntaxTree } = CM;
  const live = window.tspMdLive;

  // ———— What the buttons write in ————

  const NODES = { bold: "StrongEmphasis", italic: "Emphasis", code: "InlineCode" };
  /** The bold (or italic, or code) the selection is in. */
  function around(state, name) {
    const { from, to } = state.selection.main;
    for (const side of [1, -1]) {
      for (let node = syntaxTree(state).resolveInner(from, side); node; node = node.parent) {
        if (node.name === name && node.to >= to) return node;
      }
    }
    return null;
  }
  const textArea = (view, commands) => ({
    commands,
    focus: () => view.focus(),
    /** Puts the caret there, at the top of what is on screen. */
    show(at) {
      view.dispatch({ selection: { anchor: at }, effects: EditorView.scrollIntoView(at, { y: "start", yMargin: 8 }) });
      view.focus();
    },
    get value() { return view.state.doc.toString(); },
    get selectionStart() { return view.state.selection.main.from; },
    get selectionEnd() { return view.state.selection.main.to; },
    put(from, to, insert, start, end) {
      view.dispatch({ changes: { from, to, insert }, selection: { anchor: start, head: end }, userEvent: "input", scrollIntoView: true });
      view.focus();
    },
    /** Before a button writes: takes bold off where the caret is in it, and
        with nothing selected means the word. Says whether that was all. */
    unmark(command) {
      const { state } = view, { main } = state.selection, node = NODES[command] && around(state, NODES[command]);
      if (node) {
        const start = node.firstChild.to, end = node.lastChild.from, move = at => Math.max(start, Math.min(end, at)) - (start - node.from);
        this.put(node.from, node.to, state.sliceDoc(start, end), move(main.from), move(main.to));
        return true;
      }
      const word = command in NODES && main.empty && state.wordAt(main.head);
      if (word) view.dispatch({ selection: { anchor: word.from, head: word.to } });
      return false;
    },
  });
  /** A cell takes what fits in a line. */
  function cellArea(cell) {
    const selection = document.getSelection().getRangeAt(0), before = selection.cloneRange();
    before.setStart(cell, 0);
    const selectionEnd = before.toString().length, selectionStart = selectionEnd - selection.toString().length;
    const select = (from, to) => {
      const range = document.createRange(), text = cell.firstChild || cell;
      range.setStart(text, from);
      range.setEnd(text, to);
      document.getSelection().removeAllRanges();
      document.getSelection().addRange(range);
    };
    return {
      value: cell.textContent, selectionStart, selectionEnd, commands: {},
      unmark: command => !["bold", "italic", "code", "link"].includes(command),
      put(from, to, insert, start, end) {
        select(from, to);
        document.execCommand("insertText", false, insert);
        cell.normalize();
        select(start, end);
      },
    };
  }

  // ———— The editor ————

  const button = command => ({ run: view => { window.tspMdRun(command, view.mdArea); return true; }, preventDefault: true });
  const KEYS = keymap.of([
    { key: "Mod-b", ...button("bold") }, { key: "Mod-i", ...button("italic") }, { key: "Mod-k", ...button("link") },
    { key: "Tab", run: live.lists.level(CM.indentMore), shift: live.lists.level(CM.indentLess) },
    { key: "Enter", run: CM.insertNewlineContinueMarkupCommand({ nonTightLists: false }) },
    { key: "Backspace", run: CM.deleteMarkupBackward },
  ]);

  /** Typing over several lines. Firefox itself would take the line break after
      them too. */
  const typeOver = EditorView.domEventHandlers({ beforeinput(e, view) {
    const { doc, selection: { main } } = view.state;
    if (e.inputType !== "insertText" || !e.data || doc.lineAt(main.from).number === doc.lineAt(main.to).number) return false;
    e.preventDefault();
    view.dispatch(view.state.replaceSelection(e.data), { userEvent: "input.type", scrollIntoView: true });
    return true;
  } });
  /** No more than the field takes. */
  function atMost(max) {
    if (!(max > 0)) return [];
    return EditorState.changeFilter.of(tr => {
      const fits = tr.newDoc.length <= max || tr.newDoc.length <= tr.startState.doc.length;
      if (!fits) window.tspShowToast?.(`This holds up to ${max.toLocaleString()} characters.`, "error");
      return fits;
    });
  }
  /** What the toolbar, which stays in view, covers of the text. */
  const covered = EditorView.scrollMargins.of(view => {
    const bar = view.dom.closest(".md-live").querySelector(".md-toolbar"), look = getComputedStyle(bar);
    return { top: look.position === "sticky" ? parseFloat(look.top) + bar.offsetHeight : 0, bottom: 72 };
  });

  function extensions(textarea, looks) {
    return [
      looks, atMost(textarea.maxLength), covered, typeOver,
      live.language, CM.pasteURLAsLink, EditorState.tabSize.of(4),
      Prec.high(KEYS), CM.history(), CM.search({ top: true }),
      keymap.of([...CM.searchKeymap, ...CM.historyKeymap, ...CM.defaultKeymap]),
      EditorState.phrases.of({ next: "Next", previous: "Previous", all: "Select all", replace: "Replace", "replace all": "Replace all", close: "Close" }),
      EditorView.lineWrapping, CM.placeholder(textarea.placeholder),
      EditorView.contentAttributes.of({ "aria-label": textarea.getAttribute("aria-label") || "Text", spellcheck: "true", autocorrect: "on", autocapitalize: "sentences" }),
    ];
  }

  /** Keeps the field and the text the same. A field of HTML opens as Markdown
      (html_as_markdown.py), and keeps its HTML until the text is changed. */
  function linked(textarea, opened) {
    let shown = opened, stored = textarea.value, busy = false;
    const alone = act => { busy = true; try { act(); } finally { busy = false; } };
    const written = EditorView.updateListener.of(update => {
      if (!update.docChanged || busy) return;
      const text = update.state.doc.toString();
      textarea.value = text === shown ? stored : text;
      alone(() => textarea.dispatchEvent(new Event("input", { bubbles: true })));
    });
    const follow = view => {
      const read = () => {
        if (busy) return;
        shown = stored = textarea.value;
        alone(() => view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: shown }, filter: false }));
      };
      textarea.addEventListener("input", read);
      textarea.form?.addEventListener("reset", () => setTimeout(read));
    };
    return { written, follow };
  }

  function setup(box) {
    const textarea = box.querySelector("textarea"), looks = new Compartment();
    const asText = box.querySelector("[data-md-cmd=source]"), opened = box.dataset.mdText ?? textarea.value;
    const { written, follow } = linked(textarea, opened);
    const rendered = [live.preview, live.tables.extension, live.html, live.tags(textarea, box.dataset.mdTags)];
    // The form's own field is the textarea: nothing in here counts as an edit to it.
    const host = live.element("div", { class: "md-live-text", "data-editor-ignore": "true" });
    for (const kind of ["input", "change"]) host.addEventListener(kind, e => e.stopPropagation());
    // Before the text is made: its look depends on the box it is in.
    textarea.hidden = true;
    textarea.after(host);
    const view = new EditorView({ parent: host, state: EditorState.create({
      doc: opened, selection: EditorSelection.cursor(0),
      extensions: [extensions(textarea, looks.of(rendered)), live.lists.extension(live.tight(box)), written],
    }) });
    const source = () => {
      const on = box.classList.toggle("is-source");
      asText.setAttribute("aria-pressed", String(on));
      view.dispatch({ effects: looks.reconfigure(on ? [] : rendered) });
      view.focus();
    };
    view.mdArea = textArea(view, { table: () => live.tables.insert(view), source });
    // Where the buttons write (admin/ui-helpers.js), and other scripts.
    const mdArea = { get() {
      const cell = document.activeElement.closest(".md-table th, .md-table td");
      return cell && box.contains(cell) ? cellArea(cell) : view.mdArea;
    } };
    Object.defineProperty(box, "mdArea", mdArea);
    Object.defineProperty(textarea, "mdArea", mdArea);
    follow(view);
    // The field itself is out of sight: what it is asked goes to the text.
    textarea.focus = () => view.focus();
    host.addEventListener("focusin", () => textarea.dispatchEvent(new Event("focus")));
    textarea.addEventListener("invalid", e => {
      e.preventDefault();
      window.tspShowToast?.(`${textarea.getAttribute("aria-label") || "The text"} is empty.`, "error");
      view.focus();
    });
  }

  live.setup = setup;
}
