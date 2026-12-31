// SPDX-License-Identifier: AGPL-3.0-or-later
// Tables in the Markdown editor (md_live/): shown as tables, and changed in
// their cells. A cell shows its Markdown while someone is in it.
"use strict";
{
  const { Decoration, EditorState, EditorView, StateField, WidgetType, ensureSyntaxTree, isolateHistory, keymap, redo, syntaxTree, undo } = window.CodeMirror;
  const live = window.tspMdLive;
  const { align, empty, read, write } = live.tableText;

  class TableShown extends WidgetType {
    constructor(text) { super(); this.text = text; }
    eq(other) { return other.text === this.text; }
    get estimatedHeight() { return this.text.split("\n").length * 38; }
    toDOM(view) {
      const dom = live.element("div", { class: "md-table", contenteditable: "false" });
      draw(dom, this.text);
      listen(view, dom);
      return dom;
    }
    /** What someone types in a cell comes back as a new text: the table on the
        page has it already, and keeps the caret. */
    updateDOM(dom) {
      if (dom.shows !== this.text) draw(dom, this.text);
      return true;
    }
    ignoreEvent() { return true; }
  }

  function draw(dom, text) {
    const table = read(text), body = live.element("tbody", {});
    const row = (cells, y, tag) => live.element("tr", {}, ...cells.map((cell, x) => {
      const el = live.element(tag, { "data-x": String(x), "data-y": String(y), contenteditable: "true", spellcheck: "true" });
      el.style.textAlign = align(table.rules[x]);
      return show(el, cell);
    }));
    body.append(...table.rows.slice(1).map((cells, i) => row(cells, i + 1, "td")));
    const heads = live.element("thead", {}, row(table.rows[0], 0, "th"));
    const tools = live.element("div", { class: "md-table-tools" }, ...Object.entries(TOOLS).map(([name, { says }]) =>
      live.element("button", { type: "button", class: "btn btn-sm", "data-table-do": name }, says)));
    dom.replaceChildren(live.element("div", { class: "md-table-scroll" }, live.element("table", {}, heads, body)), tools);
    dom.shows = text;
    dom.table = table;
  }
  const show = (cell, markdown) => { cell.replaceChildren(live.inline(markdown)); return cell; };
  const place = cell => ({ x: Number(cell.dataset.x), y: Number(cell.dataset.y) });
  const cellAt = (dom, x, y) => dom.querySelector(`[data-x="${x}"][data-y="${y}"]`);

  // ———— From the page to the text ————

  const rangeOf = (view, dom) => { const from = view.posAtDOM(dom); return { from, to: from + dom.shows.length }; };

  /** Writes `table` over the one in the text, only what differs. What is done
      in one cell is a step of its own to undo. */
  function change(view, dom, table) {
    const before = dom.shows, after = write(table), { from } = rangeOf(view, dom);
    let start = 0, end = 0;
    const most = Math.min(before.length, after.length);
    while (start < most && before[start] === after[start]) start++;
    while (end < most - start && before.at(-1 - end) === after.at(-1 - end)) end++;
    dom.shows = after;
    view.dispatch({
      changes: { from: from + start, to: from + before.length - end, insert: after.slice(start, after.length - end) },
      userEvent: "input.type", annotations: dom.fresh ? isolateHistory.of("before") : [],
    });
    dom.fresh = false;
  }
  function typed(view, dom, cell) {
    const { x, y } = place(cell);
    dom.table.rows[y][x] = cell.textContent.replace(/[\s\u200b]+/g, " ");
    change(view, dom, dom.table);
  }

  // ———— The buttons under a table ————

  const TOOLS = {
    row: { says: "Add row", run: (t, at) => { t.rows.splice(at.y + 1, 0, t.rules.map(() => "")); return { x: 0, y: at.y + 1 }; } },
    column: { says: "Add column", run: (t, at) => {
      t.rules.splice(at.x + 1, 0, "---");
      for (const row of t.rows) row.splice(at.x + 1, 0, "");
      return { x: at.x + 1, y: 0 };
    } },
    lessRow: { says: "Delete row", run: (t, at) => { t.rows.splice(at.y, 1); return { x: at.x, y: Math.min(at.y, t.rows.length - 1) }; } },
    lessColumn: { says: "Delete column", run: (t, at) => {
      for (const row of [t.rules, ...t.rows]) row.splice(at.x, 1);
      return { x: Math.min(at.x, t.rules.length - 1), y: at.y };
    } },
    gone: { says: "Delete table" },
  };
  function use(view, dom, name, at) {
    if (name === "gone") {
      const { from, to } = rangeOf(view, dom);
      view.dispatch({ changes: { from, to }, selection: { anchor: from }, userEvent: "delete" });
      view.focus();
      return;
    }
    dom.fresh = true;
    const table = read(dom.shows), next = TOOLS[name].run(table, at);
    change(view, dom, table);
    draw(dom, dom.shows);
    enter(cellAt(dom, next.x, next.y));
  }
  /** The heads stay, and so does the last column. */
  function allow(dom, { y }) {
    dom.querySelector("[data-table-do=lessRow]").disabled = y === 0;
    dom.querySelector("[data-table-do=lessColumn]").disabled = dom.table.rules.length < 2;
  }

  // ———— The caret ————

  const caretIn = (cell, at) => {
    const range = document.createRange();
    if (cell.firstChild) range.setStart(cell.firstChild, Math.min(at, cell.textContent.length));
    else range.setStart(cell, 0);
    document.getSelection().removeAllRanges();
    document.getSelection().addRange(range);
  };
  function enter(cell, at = Infinity) {
    cell.focus();
    caretIn(cell, at);
    cell.scrollIntoView({ block: "nearest" });
  }
  /** Out of the table, to a line of its own above or below it. */
  function leave(view, dom, down) {
    const { from, to } = rangeOf(view, dom), doc = view.state.doc;
    const beside = down ? doc.sliceString(to, to + 2) : doc.sliceString(Math.max(0, from - 1), from);
    const missing = down ? "\n\n".slice(/^\n*/.exec(beside)[0].length) : beside ? "" : "\n\n";
    const insert = down ? to + 2 - missing.length : from;
    view.dispatch({ changes: { from: insert, insert: missing }, selection: { anchor: down ? to + 2 : missing ? 0 : from - 1 }, scrollIntoView: true });
    view.focus();
  }
  function step(view, dom, cell, dx, dy) {
    const { x, y } = place(cell), width = dom.table.rules.length, height = dom.table.rows.length;
    const n = y * width + x + dx, to = dx ? { x: ((n % width) + width) % width, y: Math.floor(n / width) } : { x, y: y + dy };
    if (to.y >= 0 && to.y < height) enter(cellAt(dom, to.x, to.y));
    else leave(view, dom, to.y >= height);
  }
  /** To the next cell or the one below, in a new row after the last. */
  function onward(view, dom, cell, across) {
    const { x, y } = place(cell), last = y === dom.table.rows.length - 1;
    if (last && (!across || x === dom.table.rules.length - 1)) {
      use(view, dom, "row", { x, y });
      if (!across) enter(cellAt(dom, x, y + 1));
    } else step(view, dom, cell, across ? 1 : 0, 1);
  }
  const caretAt = cell => {
    const selection = document.getSelection(), range = selection.getRangeAt(0).cloneRange();
    range.setStart(cell, 0);
    return selection.isCollapsed ? range.toString().length : -1;
  };

  /** Whether the caret is on the first (or last) line of a cell that wraps, by
      the letter after it: where a line starts, the caret counts as on the one before. */
  function onEdge(cell, down) {
    const text = cell.firstChild, letter = document.createRange(), box = cell.getBoundingClientRect();
    if (!text?.length) return true;
    const at = Math.min(document.getSelection().focusOffset, text.length - 1);
    letter.setStart(text, at);
    letter.setEnd(text, at + 1);
    const { top, bottom, height } = letter.getBoundingClientRect();
    return (down ? box.bottom - bottom : top - box.top) < height;
  }

  const KEYS = {
    Enter: (view, dom, cell, e) => e.shiftKey ? document.execCommand("insertText", false, "<br>") : onward(view, dom, cell, false),
    Tab: (view, dom, cell, e) => e.shiftKey ? step(view, dom, cell, -1, 0) : onward(view, dom, cell, true),
    ArrowUp: (view, dom, cell) => !onEdge(cell, false) || step(view, dom, cell, 0, -1),
    ArrowDown: (view, dom, cell) => !onEdge(cell, true) || step(view, dom, cell, 0, 1),
    ArrowLeft: (view, dom, cell) => caretAt(cell) !== 0 || step(view, dom, cell, -1, 0),
    ArrowRight: (view, dom, cell) => caretAt(cell) !== cell.textContent.length || step(view, dom, cell, 1, 0),
    Escape: (view, dom) => leave(view, dom, true),
  };
  /** Undo is the editor's own, for the whole text. */
  function again(view, dom, cell, e) {
    const { x, y } = place(cell), back = e.key.toLowerCase() === "z" && !e.shiftKey;
    (back ? undo : redo)(view);
    const next = dom.isConnected && (cellAt(dom, x, y) || cellAt(dom, 0, 0));
    if (next) { show(next, ""); next.textContent = dom.table.rows[place(next).y][place(next).x]; enter(next); } else view.focus();
  }
  /** With Ctrl: undo and redo, and all of the cell. Whether it was one of those. */
  function withCtrl(view, dom, cell, e) {
    const key = e.key.toLowerCase();
    if (key === "z" || key === "y") again(view, dom, cell, e);
    else if (key === "a") document.getSelection().selectAllChildren(cell);
    else return false;
    return true;
  }
  function pressed(view, dom, cell, e) {
    if (e.isComposing || e.altKey) return;
    if (e.ctrlKey || e.metaKey) {
      if (withCtrl(view, dom, cell, e)) e.preventDefault();
      return;
    }
    const selecting = e.shiftKey && e.key.startsWith("Arrow");
    if (KEYS[e.key] && !selecting && KEYS[e.key](view, dom, cell, e) !== true) e.preventDefault();
  }

  function listen(view, dom) {
    let cell = null; // the one someone is in
    const inCell = e => e.target.closest?.("th, td");
    dom.addEventListener("focusin", e => {
      cell = inCell(e) || cell;
      if (!inCell(e)) return;
      const markdown = dom.table.rows[place(cell).y][place(cell).x];
      if (cell.textContent !== markdown || cell.children.length) cell.textContent = markdown;
      dom.fresh = true;
      allow(dom, place(cell));
    });
    dom.addEventListener("focusout", e => {
      const left = inCell(e);
      if (left?.isConnected) show(left, dom.table.rows[place(left).y][place(left).x]);
    });
    dom.addEventListener("input", e => { if (inCell(e)) typed(view, dom, inCell(e)); });
    dom.addEventListener("keydown", e => { if (inCell(e)) pressed(view, dom, inCell(e), e); });
    dom.addEventListener("paste", e => {
      e.preventDefault();
      document.execCommand("insertText", false, e.clipboardData.getData("text/plain").replace(/\s*\n\s*/g, " "));
    });
    dom.addEventListener("mousedown", e => {
      if (e.target.closest("button, a[data-href]")) e.preventDefault();
    });
    dom.addEventListener("click", e => {
      const button = e.target.closest("[data-table-do]"), a = e.target.closest("a[data-href]");
      if (button && cell) use(view, dom, button.dataset.tableDo, place(cell));
      else if (a) live.open(a.dataset.href);
    });
  }

  // ———— In the text ————

  /** The tables that are one on the page too: with an empty line before them. */
  function tablesIn(state) {
    const tree = ensureSyntaxTree(state, state.doc.length, 100) || syntaxTree(state), found = [];
    for (const { from, to } of tree.topNode.getChildren("Table")) {
      const line = state.doc.lineAt(from);
      if (line.from !== from || (line.number > 1 && state.doc.line(line.number - 1).text.trim())) continue;
      found.push(Decoration.replace({ widget: new TableShown(state.doc.sliceString(from, to)), block: true }).range(from, to));
    }
    return Decoration.set(found);
  }
  const field = StateField.define({
    create: tablesIn,
    update: (tables, tr) => tr.docChanged || syntaxTree(tr.startState) !== syntaxTree(tr.state) ? tablesIn(tr.state) : tables,
    provide: f => [EditorView.decorations.from(f), EditorView.atomicRanges.of(view => view.state.field(f))],
  });
  function tableBetween(state, from, to) {
    let found = null;
    state.field(field, false)?.between(from, to, (start, end) => { found ??= { from: start, to: end }; return false; });
    return found;
  }
  const domOf = (view, table) => [...view.dom.querySelectorAll(".md-table")].find(dom => view.posAtDOM(dom) === table.from);

  /** Into a table the caret would jump over. */
  const into = (down, reach) => view => {
    const { main } = view.state.selection;
    if (!main.empty) return false;
    const next = reach(view, main, down), table = tableBetween(view.state, Math.min(main.head, next), Math.max(main.head, next));
    const dom = table && domOf(view, table);
    if (!dom) return false;
    enter(cellAt(dom, 0, down ? 0 : dom.table.rows.length - 1), down ? 0 : Infinity);
    return true;
  };
  const oneLine = (view, main, down) => view.moveVertically(main, down).head;
  const oneSign = (view, main, down) => Math.max(0, Math.min(view.state.doc.length, main.head + (down ? 1 : -1)));
  /** Text keeps an empty line between itself and a table, or it would be a row. */
  const back = (view, main) => {
    const line = view.state.doc.lineAt(main.head), above = line.number > 1 && view.state.doc.line(line.number - 1);
    return main.head === line.from && line.length && above && !above.length ? Math.max(0, main.head - 2) : oneSign(view, main, false);
  };
  const keys = keymap.of([
    { key: "ArrowDown", run: into(true, oneLine) }, { key: "ArrowUp", run: into(false, oneLine) },
    { key: "ArrowRight", run: into(true, oneSign) }, { key: "ArrowLeft", run: into(false, oneSign) },
    { key: "Delete", run: into(true, oneSign) }, { key: "Backspace", run: into(false, back) },
  ]);

  /** What is typed on the line right under a table would be a row of it. */
  const apart = EditorState.transactionFilter.of(tr => {
    if (!tr.isUserEvent("input") || !tr.startState.selection.main.empty) return tr;
    const { head } = tr.startState.selection.main, line = tr.startState.doc.lineAt(head);
    if (line.length || !tableBetween(tr.startState, head - 1, head - 1)) return tr;
    let text = "";
    tr.changes.iterChanges((from, to, _start, _end, typed) => { if (from === head && to === head) text = typed.toString(); });
    if (!text.trim() || text.startsWith("\n")) return tr;
    return { changes: { from: head, insert: `\n${text}` }, selection: { anchor: head + 1 + text.length }, userEvent: "input", scrollIntoView: true };
  });

  /** A new table on lines of its own, at the caret. */
  function insert(view) {
    const { doc, selection } = view.state, line = doc.lineAt(selection.main.head), text = write(empty());
    const from = line.length ? line.to : line.from;
    const above = line.length ? "\n\n" : line.number > 1 && doc.line(line.number - 1).length ? "\n" : "";
    const below = doc.sliceString(from, from + 2) === "\n\n" ? "" : "\n\n".slice(doc.sliceString(from, from + 1) === "\n" ? 1 : 0);
    view.dispatch({ changes: { from, insert: above + text + below }, userEvent: "input", scrollIntoView: true });
    const dom = domOf(view, { from: from + above.length });
    if (dom) enter(cellAt(dom, 0, 0));
  }

  live.tables = { extension: [field, keys, apart], insert };
}
