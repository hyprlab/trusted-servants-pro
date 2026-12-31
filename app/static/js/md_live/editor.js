// SPDX-License-Identifier: AGPL-3.0-or-later
// The Markdown editor that shows the text as it will look (md_live/), on
// CodeMirror. The textarea of the form stays the field: it is hidden, and has
// what is typed here at all times. The buttons above are the ones of every
// Markdown editor (admin/ui-helpers.js), which write in an "area": a textarea,
// or here the text or a cell of a table.
"use strict";
{
  const CM = window.CodeMirror;
  const { Compartment, EditorSelection, EditorState, EditorView, Prec, keymap, syntaxTree } = CM;
  const live = window.tspMdLive;

  // ———— Lists ————

  const ITEM = /^(\s*)(?:(\d+)\.|[-*+])(\s|$)/;
  const depthOf = item => Math.floor(item[1].replaceAll("\t", "    ").length / 4);
  /** The list the caret is in, all levels of it. */
  function listAt(state) {
    let list = null;
    for (let node = syntaxTree(state).resolveInner(state.selection.main.head, -1); node; node = node.parent) {
      if (/List$/.test(node.name)) list = node;
    }
    return list && { first: state.doc.lineAt(list.from).number, last: state.doc.lineAt(list.to).number };
  }
  /** Numbers each level of a list from where it starts. */
  function numbered(state, { first, last }) {
    const counts = [], changes = [];
    for (let n = first; n <= last; n++) {
      const line = state.doc.line(n), item = ITEM.exec(line.text);
      if (!item) continue;
      const depth = depthOf(item);
      counts.length = Math.min(counts.length, depth + 1);
      if (!item[2]) { counts[depth] = undefined; continue; }
      counts[depth] = counts[depth] ? counts[depth] + 1 : depth ? 1 : Number(item[2]);
      const from = line.from + item[1].length;
      if (String(counts[depth]) !== item[2]) changes.push({ from, to: from + item[2].length, insert: String(counts[depth]) });
    }
    return changes;
  }
  /** Tab in a list: a level in or out, never more than one below the item before. */
  const level = move => view => {
    const { state } = view, list = listAt(state);
    if (!list) return false; // on to the next field
    const line = state.doc.lineAt(state.selection.main.from), item = ITEM.exec(line.text);
    const above = line.number > list.first && ITEM.exec(state.doc.line(line.number - 1).text);
    if (move === CM.indentMore && (line.number === list.first || (item && above && depthOf(item) > depthOf(above)))) return true;
    move({ state, dispatch(moved) {
      // One step to undo, with the numbers that follow from it.
      const numbers = moved.state.changes(numbered(moved.state, list));
      view.dispatch({ changes: moved.changes.compose(numbers), selection: moved.newSelection.map(numbers), userEvent: "input.indent" });
    } });
    return true;
  };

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
    get value() { return view.state.doc.toString(); },
    get selectionStart() { return view.state.selection.main.from; },
    get selectionEnd() { return view.state.selection.main.to; },
    put(from, to, insert, start, end) {
      view.dispatch({ changes: { from, to, insert }, selection: { anchor: start, head: end }, userEvent: "input", scrollIntoView: true });
      view.focus();
    },
    /** Before a button writes: takes bold off where the caret is in it, and
        with nothing selected means the word. Says whether that was all. */
    before(command) {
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
      before: command => !["bold", "italic", "code", "link"].includes(command),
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
    { key: "Tab", run: level(CM.indentMore), shift: level(CM.indentLess) },
    { key: "Enter", run: CM.insertNewlineContinueMarkupCommand({ nonTightLists: false }) },
    { key: "Backspace", run: CM.deleteMarkupBackward },
  ]);

  function extensions(textarea, looks) {
    return [
      looks.of([live.preview, live.tables.extension]),
      live.language, CM.pasteURLAsLink, CM.indentUnit.of("    "), EditorState.tabSize.of(4),
      Prec.high(KEYS), CM.history(), CM.search({ top: true }),
      keymap.of([...CM.searchKeymap, ...CM.historyKeymap, ...CM.defaultKeymap]),
      EditorState.phrases.of({ next: "Next", previous: "Previous", all: "Select all", replace: "Replace", "replace all": "Replace all", close: "Close" }),
      EditorView.lineWrapping, CM.placeholder(textarea.placeholder),
      EditorView.contentAttributes.of({ "aria-label": textarea.getAttribute("aria-label") || "Text", spellcheck: "true", autocorrect: "on", autocapitalize: "sentences" }),
      EditorView.updateListener.of(update => {
        if (!update.docChanged) return;
        textarea.value = update.state.doc.toString();
        textarea.dispatchEvent(new Event("input", { bubbles: true }));
      }),
    ];
  }

  function setup(box) {
    const textarea = box.querySelector("textarea"), looks = new Compartment();
    const asText = box.querySelector("[data-md-cmd=source]");
    // The form's own field is the textarea: nothing in here counts as an edit to it.
    const host = live.element("div", { class: "md-live-text", "data-editor-ignore": "true" });
    const view = new EditorView({
      parent: host, state: EditorState.create({ doc: textarea.value, extensions: extensions(textarea, looks), selection: EditorSelection.cursor(0) }),
    });
    const source = () => {
      const on = box.classList.toggle("is-source");
      asText.setAttribute("aria-pressed", String(on));
      view.dispatch({ effects: looks.reconfigure(on ? [] : [live.preview, live.tables.extension]) });
      view.focus();
    };
    view.mdArea = textArea(view, { table: () => live.tables.insert(view), source });
    // Where the buttons write (admin/ui-helpers.js).
    Object.defineProperty(box, "mdArea", { get() {
      const cell = document.activeElement.closest(".md-table th, .md-table td");
      return cell && box.contains(cell) ? cellArea(cell) : view.mdArea;
    } });
    textarea.hidden = true;
    textarea.after(host);
  }

  document.querySelectorAll("[data-md-wysiwyg]").forEach(setup);
}
