// SPDX-License-Identifier: AGPL-3.0-or-later
// HTML in the Markdown editor (md_live/): a block of it shows as it looks, and
// as its code while the caret is there. The server makes it safe first, as on
// the page itself.
"use strict";
{
  const { Decoration, EditorView, StateEffect, StateField, WidgetType, ensureSyntaxTree, syntaxTree } = window.CodeMirror;
  const live = window.tspMdLive;

  const made = new Map(); // by its code
  function asPage(code, mode) {
    if (!made.has(code)) {
      const body = new FormData();
      body.append("body", code);
      body.append("mode", mode);
      made.set(code, fetch("/tspro/markdown-preview", { method: "POST", body, credentials: "same-origin" })
        .then(answer => answer.ok ? answer.json() : Promise.reject(new Error(String(answer.status))))
        .then(({ html }) => html).catch(() => { made.delete(code); return ""; }));
    }
    return made.get(code);
  }

  class HtmlShown extends WidgetType {
    constructor(code) { super(); this.code = code; }
    eq(other) { return other.code === this.code; }
    toDOM(view) {
      const dom = live.element("div", { class: "md-html" });
      asPage(this.code, view.dom.closest("[data-md-mode=doc]") ? "doc" : "").then(html => {
        dom.innerHTML = html;
        // A tag on its own, such as the start of a <div>, has nothing to show.
        if (!dom.textContent && !dom.querySelector("img, video, hr, br")) {
          dom.textContent = this.code;
          dom.classList.add("md-raw");
        }
        for (const img of dom.querySelectorAll("img")) img.addEventListener("load", () => view.requestMeasure());
        for (const a of dom.querySelectorAll("a[href]")) {
          a.dataset.href = live.safeUrl(a.getAttribute("href"));
          a.classList.add("md-link");
        }
        view.requestMeasure();
      });
      return dom;
    }
    ignoreEvent() { return false; }
  }

  const focus = StateEffect.define();
  function shown(state, focused) {
    const tree = ensureSyntaxTree(state, state.doc.length, 100) || syntaxTree(state), found = [];
    for (const { from, to } of tree.topNode.getChildren("HTMLBlock")) {
      if (focused && state.selection.ranges.some(r => r.from <= to && r.to >= from)) continue;
      found.push(Decoration.replace({ widget: new HtmlShown(state.sliceDoc(from, to)), block: true }).range(from, to));
    }
    return Decoration.set(found);
  }
  const field = StateField.define({
    create: state => ({ focused: false, blocks: shown(state, false) }),
    update({ focused, blocks }, tr) {
      const before = focused;
      for (const effect of tr.effects) if (effect.is(focus)) focused = effect.value;
      const same = before === focused && !tr.docChanged && !tr.selection && syntaxTree(tr.startState) === syntaxTree(tr.state);
      return same ? { focused, blocks } : { focused, blocks: shown(tr.state, focused) };
    },
    provide: f => EditorView.decorations.from(f, value => value.blocks),
  });

  live.html = [field, EditorView.focusChangeEffect.of((_state, focusing) => focus.of(focusing))];
}
