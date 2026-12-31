// SPDX-License-Identifier: AGPL-3.0-or-later
// The Markdown editor that shows the text as it will look (md_live/): which
// links may be opened, how Markdown is read, and a line of it as page elements,
// for the cells of a table. The parts share window.tspMdLive; the macro in
// _md_live.html loads them in order.
"use strict";
{
  const { Language, Table, commonmarkLanguage } = window.CodeMirror;

  // What the page that shows the text (the markdown_block filter) knows too:
  // CommonMark and tables, no strikethrough and no check boxes.
  const language = new Language(commonmarkLanguage.data, commonmarkLanguage.parser.configure([Table]), [], "markdown");

  /** The address, or nothing when it isn't one to open: `javascript:` and
      half-typed ones. */
  function safeUrl(address) {
    const url = address.replace(/^<|>$/g, "");
    if (/^[^\s@/:]+@[^\s@/:]+$/.test(url)) return `mailto:${url}`;
    return /^(https?:\/\/[^/\s]|mailto:.|tel:.|\/(?!\/))/i.test(url) ? url : "";
  }
  /** Whether a list may start right under a line of text on the page that
      shows this: with the markdown_block filter it may. */
  const tight = el => ["block", "doc"].includes(el.closest("[data-md-mode]")?.dataset.mdMode);
  const open = url => window.open(url, "_blank", "noopener");

  function element(tag, attributes, ...children) {
    const el = document.createElement(tag);
    for (const [name, value] of Object.entries(attributes)) if (value) el.setAttribute(name, value);
    el.append(...children);
    return el;
  }
  const VIDEO = /\.(mp4|webm|m4v|mov|ogv)(\?|$)/i; // as in zoom_tech_doc.py
  /** An image. With `videos`, one of a video file is a player, as on the page. */
  function picture(source, alt, videos) {
    const url = safeUrl(source);
    if (videos && VIDEO.test(url)) return element("video", { src: url, controls: "controls", preload: "metadata", class: "md-img" });
    const img = element("img", { src: url, alt, title: alt, class: "md-img" });
    const missing = element("span", { class: "md-img-missing" }, alt || source || "Image");
    if (!url) return missing;
    img.addEventListener("error", () => img.replaceWith(missing));
    return img;
  }

  const textOf = (text, node) => node ? text.slice(node.from, node.to) : "";
  // Of `[text](address)`, the text.
  const label = (text, node) => {
    const [start, end] = node.getChildren("LinkMark");
    return text.slice(start.to, end.from);
  };
  const wrap = tag => (text, node) => element(tag, {}, inside(text, node));
  const AS_ELEMENT = {
    StrongEmphasis: wrap("strong"),
    Emphasis: wrap("em"),
    InlineCode: (text, node) => element("code", {}, text.slice(node.firstChild.to, node.lastChild.from).trim()),
    Escape: (text, node) => text.slice(node.from + 1, node.to),
    HTMLTag: (text, node) => /^<br\s*\/?>$/i.test(textOf(text, node)) ? element("br", {}) : textOf(text, node),
    Image: (text, node) => picture(textOf(text, node.getChild("URL")), label(text, node)),
    Autolink: (text, node) => {
      const url = textOf(text, node.getChild("URL"));
      return element("a", { "data-href": safeUrl(url), class: "md-link" }, url);
    },
    Link: (text, node) => {
      const url = node.getChild("URL");
      if (!url) return text.slice(node.from, node.to);
      const [start, end] = node.getChildren("LinkMark");
      return element("a", { "data-href": safeUrl(textOf(text, url)), class: "md-link" }, inside(text, node, start.to, end.from));
    },
  };
  /** What is in `node` between two places, as elements. */
  function inside(text, node, from = node.from, to = node.to) {
    const out = document.createDocumentFragment();
    let at = from;
    for (let child = node.firstChild; child; child = child.nextSibling) {
      if (child.from < from || child.to > to) continue;
      out.append(text.slice(at, child.from));
      if (AS_ELEMENT[child.name]) out.append(AS_ELEMENT[child.name](text, child));
      else if (!child.name.endsWith("Mark")) out.append(text.slice(child.from, child.to));
      at = child.to;
    }
    out.append(text.slice(at, to));
    return out;
  }
  /** One line of Markdown as elements. A word before it keeps it from being
      read as a heading or a list. */
  function inline(markdown) {
    const text = `x ${markdown}`, paragraph = language.parser.parse(text).topNode.firstChild;
    return inside(text, paragraph, 2);
  }

  window.tspMdLive = { element, inline, language, open, picture, safeUrl, tight };
}
