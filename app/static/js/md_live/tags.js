// SPDX-License-Identifier: AGPL-3.0-or-later
// Tags in the Markdown editor (md_live/) that become something else on the
// page or in the email, such as {event_date} or {name}. Which they are is in
// data-md-tags; what one stands for now, if anything, comes from the form's
// field: textarea.mdTagText(tag), and "md:tags" on it when that changed.
"use strict";
{
  const { Decoration, StateEffect, ViewPlugin, WidgetType } = window.CodeMirror;
  const live = window.tspMdLive;

  class TagShown extends WidgetType {
    constructor(tag, text) { super(); this.tag = tag; this.text = text; }
    eq(other) { return other.tag === this.tag && other.text === this.text; }
    toDOM() { return live.element("span", { class: "md-tag", title: this.tag }, this.text); }
    ignoreEvent() { return false; }
  }
  const NAME = Decoration.mark({ class: "md-tag" });
  const changed = StateEffect.define();

  function look(view, pattern, textarea) {
    const found = [], { ranges } = view.state.selection;
    for (const { from, to } of view.visibleRanges) {
      for (const match of view.state.sliceDoc(from, to).matchAll(pattern)) {
        const start = from + match.index, end = start + match[0].length;
        const touched = view.hasFocus && ranges.some(r => r.from <= end && r.to >= start);
        const text = !touched && textarea.mdTagText?.(match[0]);
        found.push((text ? Decoration.replace({ widget: new TagShown(match[0], text) }) : NAME).range(start, end));
      }
    }
    return Decoration.set(found);
  }

  /** The tags of an editor, or nothing when it has none. */
  live.tags = (textarea, source) => {
    if (!source) return [];
    const pattern = new RegExp(source, "gi");
    return ViewPlugin.fromClass(class {
      constructor(view) {
        this.decorations = look(view, pattern, textarea);
        this.again = () => view.dispatch({ effects: changed.of(null) });
        textarea.addEventListener("md:tags", this.again);
      }
      update(u) {
        const told = u.transactions.some(tr => tr.effects.some(effect => effect.is(changed)));
        if (told || u.docChanged || u.selectionSet || u.viewportChanged || u.focusChanged) this.decorations = look(u.view, pattern, textarea);
      }
      destroy() { textarea.removeEventListener("md:tags", this.again); }
    }, { decorations: plugin => plugin.decorations });
  };
}
