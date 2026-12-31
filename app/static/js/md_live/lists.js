// SPDX-License-Identifier: AGPL-3.0-or-later
// Lists in the Markdown editor (md_live/): Tab moves an item a level in or
// out, and the numbers stay in order whatever is added, removed or moved.
"use strict";
{
  const { EditorState, EditorView, indentMore, indentUnit, syntaxTree } = window.CodeMirror;
  const live = window.tspMdLive;

  const ITEM = /^(\s*)(?:(\d+)\.|[-*+])(\s|$)/;
  const depthOf = item => Math.floor(item[1].replaceAll("\t", "    ").length / 4);
  const linesOf = (doc, { from, to }) => ({ first: doc.lineAt(from).number, last: doc.lineAt(to).number });
  /** The lists between two places, each with all of its levels, as lines. */
  function listsIn(state, from, to) {
    const lists = [];
    syntaxTree(state).iterate({ from, to, enter({ name, node }) {
      if (!/List$/.test(name)) return true;
      lists.push(linesOf(state.doc, node));
      return false;
    } });
    return lists;
  }
  /** Numbers each level of a list on from its first item, whose own number is
      what `start` makes of it. */
  function numbered(state, { first, last }, start) {
    const counts = [], changes = [];
    for (let n = first; n <= last; n++) {
      const line = state.doc.line(n), item = ITEM.exec(line.text);
      if (!item) continue;
      const depth = depthOf(item);
      counts.length = Math.min(counts.length, depth + 1);
      if (!item[2]) { counts[depth] = undefined; continue; }
      counts[depth] = counts[depth] ? counts[depth] + 1 : start(Number(item[2]), depth, n);
      const from = line.from + item[1].length;
      if (String(counts[depth]) !== item[2]) changes.push({ from, to: from + item[2].length, insert: String(counts[depth]) });
    }
    return changes;
  }

  // ———— Tab ————

  /** A level in or out, never more than one below the item before. */
  const level = move => view => {
    const { state } = view, { head } = state.selection.main, [list] = listsIn(state, head, head);
    if (!list) return false; // on to the next field
    const line = state.doc.lineAt(state.selection.main.from), item = ITEM.exec(line.text);
    const above = line.number > list.first && ITEM.exec(state.doc.line(line.number - 1).text);
    if (move === indentMore && (line.number === list.first || (item && above && depthOf(item) > depthOf(above)))) return true;
    move({ state, dispatch(moved) {
      // One step to undo, with the numbers that follow from it.
      const numbers = moved.state.changes(numbered(moved.state, list, (own, depth) => depth ? 1 : own));
      view.dispatch({ changes: moved.changes.compose(numbers), selection: moved.newSelection.map(numbers), userEvent: "input.indent" });
    } });
    return true;
  };

  // ———— Items that come and go ————

  const itemsIn = (doc, { first, last }) => {
    let count = 0;
    for (let n = first; n <= last; n++) if (ITEM.test(doc.line(n).text)) count++;
    return count;
  };
  /** The lines an edit touched, before and after it. */
  function touched(tr) {
    const parts = [];
    tr.changes.iterChangedRanges((fromA, toA, fromB, toB) => parts.push({
      before: linesOf(tr.startState.doc, { from: fromA, to: toA }), after: linesOf(tr.newDoc, { from: fromB, to: toB }),
    }));
    return parts;
  }
  /** Whether items came or went, or lines that kept two lists apart. */
  function movesItems(tr, parts) {
    if (tr.isUserEvent("move") || tr.newDoc.lines !== tr.startState.doc.lines) return true;
    return parts.some(({ before, after }) => itemsIn(tr.startState.doc, before) !== itemsIn(tr.newDoc, after));
  }
  /** What to call for the number a list starts with after an edit: the one it,
      or the level of it that a line was in, started with before. */
  function startOf(tr, { first, last }) {
    const old = tr.startState, { doc } = tr.state, back = tr.changes.invertedDesc, starts = new Map();
    const begins = (own, depth, n) => { starts.set(n, own); return own; };
    for (const list of listsIn(old, back.mapPos(doc.line(first).from), back.mapPos(doc.line(last).to, 1))) {
      numbered(old, list, begins);
    }
    const known = [...starts.keys()];
    return (own, depth, n) => {
      const was = old.doc.lineAt(back.mapPos(doc.line(n).from, 1)), item = ITEM.exec(was.text);
      const begin = item && known.findLast(k => k <= was.number && depthOf(ITEM.exec(old.doc.line(k).text)) === depthOf(item));
      // Split off from a list that is still there above, it goes on as it was.
      const above = begin && doc.lineAt(tr.changes.mapPos(old.doc.line(begin).from, 1)).number < n;
      return above ? own : starts.get(begin) ?? own;
    };
  }
  function renumbered(tr, { after }) {
    const { doc } = tr.state, to = doc.line(Math.min(after.last + 1, doc.lines)).to;
    return listsIn(tr.state, doc.line(after.first).from, to).flatMap(list => numbered(tr.state, list, startOf(tr, list)));
  }
  const EDITS = ["input", "delete", "move"];
  /** After an item is added, removed or moved: the numbers that follow from it,
      in the same step to undo. */
  const inOrder = EditorState.transactionFilter.of(tr => {
    if (!tr.docChanged || !EDITS.some(kind => tr.isUserEvent(kind))) return tr;
    const parts = touched(tr);
    if (!movesItems(tr, parts)) return tr;
    const changes = parts.flatMap(part => renumbered(tr, part)).filter((c, i, all) => all.findIndex(o => o.from === c.from) === i);
    // A number that is being typed is left to whoever types it.
    const typing = tr.isUserEvent("input.type") && changes.some(c => parts.some(({ after }) => tr.newDoc.lineAt(c.from).number === after.last));
    return changes.length && !typing ? [tr, { changes, sequential: true }] : tr;
  });

  /** Where the page wants an empty line above a list, the space
      that makes a line one puts it there. */
  const startList = EditorView.inputHandler.of((view, from, to, text) => {
    const { doc } = view.state, line = doc.lineAt(from);
    if (text !== " " || from !== to || line.number === 1 || !/^([-*+]|\d+\.)$/.test(doc.sliceString(line.from, from))) return false;
    const above = doc.line(line.number - 1);
    let block = syntaxTree(view.state).resolveInner(above.from, 1);
    while (block.parent?.parent) block = block.parent;
    // A dash under a line makes it a heading until there is more.
    if (above.text.trim() === "" || !/^(Paragraph|Blockquote|SetextHeading2)$/.test(block.name)) return false;
    view.dispatch({ changes: [{ from: line.from, insert: "\n" }, { from, insert: " " }], selection: { anchor: from + 2 }, userEvent: "input.type" });
    return true;
  });

  live.lists = { level, extension: tight => [indentUnit.of("    "), inOrder, tight ? [] : startList] };
}
