// SPDX-License-Identifier: AGPL-3.0-or-later
// The Markdown editor that shows the text as it will look (md_live/): headings,
// bold, lists, links and the rest get their look, and the characters that make
// them are hidden until the caret is there.
"use strict";
{
  const { Decoration, EditorView, ViewPlugin, WidgetType, syntaxTree } = window.CodeMirror;
  const live = window.tspMdLive;

  /** An element in the place of some text. `key` tells one from another. */
  class Shown extends WidgetType {
    constructor(key, make) { super(); this.key = key; this.make = make; }
    eq(other) { return other.key === this.key; }
    toDOM(view) { return this.make(view); }
    ignoreEvent() { return false; }
  }
  const HIDDEN = Decoration.replace({});
  const BULLET = Decoration.replace({ widget: new Shown("bullet", () => live.element("span", { class: "md-marker md-bullet" }, "•")) });
  const RULE = Decoration.replace({ widget: new Shown("rule", () => live.element("span", { class: "md-rule" })) });
  const LOOK = Object.fromEntries(["strong", "em", "code", "raw", "syntax", "marker", "indent"].map(name =>
    [name, Decoration.mark({ class: `md-${name}` })]));

  /** What to show for the part of the text on screen. */
  class Look {
    constructor(view) {
      this.view = view;
      this.doc = view.state.doc;
      this.marks = [];
      this.lines = new Map(); // where a line starts: its classes, and how deep in a list it is
      const tree = syntaxTree(view.state);
      for (const { from, to } of view.visibleRanges) {
        tree.iterate({ from, to, enter: ref => RULES[ref.name]?.(this, ref.node) });
      }
      for (const [from, { classes, depth }] of this.lines) {
        const attributes = { class: [...classes].join(" ") };
        if (depth) attributes.style = `--md-depth: ${depth}`;
        this.marks.push(Decoration.line({ attributes }).range(from));
      }
      this.decorations = Decoration.set(this.marks, true);
    }
    text(node) { return this.doc.sliceString(node.from, node.to); }
    /** Whether the caret or the selection is there. */
    touched(from, to) {
      return this.view.hasFocus && this.view.state.selection.ranges.some(r => r.from <= to && r.to >= from);
    }
    lineTouched(at) { const line = this.doc.lineAt(at); return this.touched(line.from, line.to); }
    add(decoration, from, to) { if (to > from) this.marks.push(decoration.range(from, to)); }
    /** Hides it, or shows it in gray while someone is there. */
    syntax(shown, from, to) { this.add(shown ? LOOK.syntax : HIDDEN, from, to); }
    line(from, name, depth = 0) {
      const line = this.lines.get(from) || { classes: new Set(), depth: 0 };
      line.classes.add(name);
      line.depth = Math.max(line.depth, depth);
      this.lines.set(from, line);
    }
    /** Every line of a node; `each` gets the line and whether it is the first or last. */
    eachLine(node, each) {
      const last = this.doc.lineAt(node.to).number;
      for (let n = this.doc.lineAt(node.from).number, first = n; n <= last; n++) each(this.doc.line(n), n === first, n === last);
    }
  }

  // ———— Within a line ————

  /** Bold, italic and code: its look, and the characters around it. */
  const around = (name, mark) => (look, node) => {
    look.add(LOOK[name], node.from, node.to);
    const shown = look.touched(node.from, node.to);
    for (const m of node.getChildren(mark)) look.syntax(shown, m.from, m.to);
  };
  function asLink(look, node, from, to, address) {
    const shown = look.touched(node.from, node.to), href = live.safeUrl(address);
    const attributes = href ? { "data-href": href, title: address } : {};
    look.add(Decoration.mark({ class: shown ? "md-link is-open" : "md-link", attributes }), from, to);
    look.syntax(shown, node.from, from);
    look.syntax(shown, to, node.to);
  }
  function link(look, node) {
    const url = node.getChild("URL"), [start, end] = node.getChildren("LinkMark");
    // `[text]` alone is no link.
    if (url && end.from > start.to) asLink(look, node, start.to, end.from, look.text(url));
  }
  function autolink(look, node) {
    const url = node.getChild("URL");
    asLink(look, node, url.from, url.to, look.text(url));
  }
  function image(look, node) {
    const url = node.getChild("URL"), [start, end] = node.getChildren("LinkMark");
    if (!url) return;
    const source = look.text(url), alt = look.doc.sliceString(start.to, end.from);
    const widget = new Shown(`image ${source} ${alt}`, view => {
      const img = live.picture(source, alt);
      img.addEventListener("load", () => view.requestMeasure());
      return img;
    });
    if (look.touched(node.from, node.to)) {
      look.add(LOOK.syntax, node.from, node.to);
      look.marks.push(Decoration.widget({ widget, side: 1 }).range(node.to));
    } else look.add(Decoration.replace({ widget }), node.from, node.to);
  }
  function escaped(look, node) {
    look.syntax(look.touched(node.from, node.to), node.from, node.from + 1);
  }

  // ———— Whole lines ————

  const heading = level => (look, node) => {
    look.line(look.doc.lineAt(node.from).from, `md-h${level}`);
    const shown = look.lineTouched(node.from), [start, end] = node.getChildren("HeaderMark");
    // With the space between the signs and the text.
    const space = /^\s*/.exec(look.doc.sliceString(start.to, node.to))[0].length;
    look.syntax(shown, start.from, start.to + space);
    if (end) look.syntax(shown, end.from, end.to);
  };
  /** A line of text with `===` or `---` under it. */
  const underlined = level => (look, node) => {
    const mark = node.getChild("HeaderMark");
    look.eachLine(node, line => { if (line.from < mark.from) look.line(line.from, `md-h${level}`); });
    look.add(LOOK.syntax, mark.from, mark.to);
  };
  function quoted(look, node) {
    look.eachLine(node, line => look.line(line.from, "md-quote"));
  }
  function quoteMark(look, node) {
    const space = look.doc.sliceString(node.to, node.to + 1) === " " ? 1 : 0;
    look.syntax(look.lineTouched(node.from), node.from, node.to + space);
  }
  function rule(look, node) {
    if (look.lineTouched(node.from)) look.add(LOOK.syntax, node.from, node.to);
    else look.add(RULE, node.from, node.to);
  }
  function fenced(look, node) {
    const shown = look.touched(node.from, node.to);
    look.eachLine(node, (line, first, last) => {
      look.line(line.from, "md-codeblock");
      if (first) look.line(line.from, "is-first");
      if (last) look.line(line.from, "is-last");
    });
    for (const part of [...node.getChildren("CodeMark"), ...node.getChildren("CodeInfo")]) look.syntax(shown, part.from, part.to);
  }
  function indented(look, node) {
    look.eachLine(node, (line, first, last) => {
      look.line(line.from, "md-codeblock");
      look.line(line.from, first ? "is-first" : "is-middle");
      if (last) look.line(line.from, "is-last");
    });
  }

  // ———— Lists ————

  /** How many columns a line of a list is moved in. */
  const columns = space => [...space].reduce((n, c) => n + (c === "\t" ? 4 : 1), 0);
  /** Where the text of a line starts, after the `>` of a quote. */
  function indentOf(look, line, to) {
    const quote = /^(\s{0,3}>\s?)*/.exec(line.text)[0].length;
    return { from: line.from + quote, columns: columns(line.text.slice(quote, to - line.from)) };
  }
  function listMark(look, node) {
    const mark = look.text(node), line = look.doc.lineAt(node.from);
    if (mark.endsWith(")")) return; // `1)` starts no list on the page
    const space = /^\s*/.exec(look.doc.sliceString(node.to, line.to))[0].length;
    const indent = indentOf(look, line, node.from), end = node.to + Math.min(space, 1);
    // Four spaces are one level on the page, and fewer are none.
    look.line(line.from, "md-item", Math.floor(indent.columns / 4) + 1);
    look.add(LOOK.indent, indent.from, node.from);
    const bullet = !/\d/.test(mark) && !look.touched(node.from, node.to);
    look.add(bullet ? BULLET : LOOK.marker, node.from, end);
  }
  /** The further lines of an item start below its text. */
  function paragraph(look, node) {
    if (node.parent.name !== "ListItem") return;
    look.eachLine(node, (line, first) => {
      const start = line.from + /^[\s>]*/.exec(line.text)[0].length;
      if (first && node.prevSibling?.name === "ListMark") return;
      const indent = indentOf(look, line, start);
      look.line(line.from, "md-more", Math.max(1, Math.floor(indent.columns / 4)));
      look.add(LOOK.indent, indent.from, start);
    });
  }

  const raw = (look, node) => look.add(LOOK.raw, node.from, node.to);
  const RULES = {
    StrongEmphasis: around("strong", "EmphasisMark"),
    Emphasis: around("em", "EmphasisMark"),
    InlineCode: around("code", "CodeMark"),
    Link: link, Autolink: autolink, Image: image, Escape: escaped,
    Blockquote: quoted, QuoteMark: quoteMark, HorizontalRule: rule,
    FencedCode: fenced, CodeBlock: indented, ListMark: listMark, Paragraph: paragraph,
    HTMLTag: raw, HTMLBlock: raw, Comment: raw, CommentBlock: raw,
    SetextHeading1: underlined(1), SetextHeading2: underlined(2),
  };
  for (let level = 1; level <= 6; level++) RULES[`ATXHeading${level}`] = heading(level);

  const looks = ViewPlugin.fromClass(class {
    constructor(view) { this.look(view); }
    look(view) { this.decorations = new Look(view).decorations; }
    update(u) {
      const parsed = syntaxTree(u.startState) !== syntaxTree(u.state);
      if (u.docChanged || u.selectionSet || u.viewportChanged || u.focusChanged || parsed) this.look(u.view);
    }
  }, { decorations: plugin => plugin.decorations });

  // A link opens in a new tab, unless the caret is in it: then it takes Ctrl.
  const linkAt = e => {
    const a = e.target.closest?.(".md-link[data-href]");
    return a && e.button === 0 && (!a.classList.contains("is-open") || e.ctrlKey || e.metaKey) ? a : null;
  };
  const links = EditorView.domEventHandlers({
    mousedown: e => Boolean(linkAt(e)) && (e.preventDefault(), true),
    click(e) {
      const a = linkAt(e);
      if (!a) return false;
      e.preventDefault();
      live.open(a.dataset.href);
      return true;
    },
  });

  live.preview = [looks, links];
}
