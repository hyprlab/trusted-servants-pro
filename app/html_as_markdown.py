# SPDX-License-Identifier: AGPL-3.0-or-later
"""Simple HTML as Markdown, for the Markdown editor.

Posts brought over from WordPress are HTML. The editor
(``static/js/md_live/``) shows formatted text, so it opens those as the
Markdown that gives the same page: each paragraph, heading, list or
quote is turned into Markdown and rendered, and only counts when the
result is the same as before, but for classes and link targets. What
Markdown can't say (a figure, a picture with a size) stays the HTML it
is. Nothing here changes what is stored: the form keeps the original
until someone edits the text.
"""

import re

from bs4 import BeautifulSoup, NavigableString, Tag

_ESCAPE_RE = re.compile(r"([\\`*])|(?<!\w)(_)|(_)(?!\w)")
_ENTITY_RE = re.compile(r"&(?=#?\w+;)")
# At the start of a line these would begin a heading, a list or a quote.
_START_RE = re.compile(r"^(\s*)(\d+)?([-+#>.=:])", re.M)
_SPACE_RE = re.compile(r"[ \t\r\n\f]+")

_MARKS = {"strong": "**", "b": "**", "em": "*", "i": "*"}
# Markdown has no sign for these; the tag works in it as it is.
_KEPT = ("u", "s", "sup", "sub", "mark", "small")
_BLOCKS = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "blockquote", "hr"}
_NO_MATTER = ("class", "id", "rel", "target")


class _CannotSay(ValueError):
    """There is no Markdown for this element."""


def as_markdown(text, render):
    """``text`` with its HTML as Markdown, or ``text`` itself when that would
    change the page. ``render`` is the filter that shows it."""
    text = str(text or "").replace("\r\n", "\n")
    if "<" not in text:
        return text
    parts, inline = [], ""
    for node in BeautifulSoup(text, "html.parser").contents:
        if isinstance(node, Tag) and (node.name in _BLOCKS or node.name not in _INLINE):
            parts += [inline, _block_or_html(node, render)]
            inline = ""
        elif isinstance(node, Tag):
            try:
                inline += _inline_tag(node, inline[-1:], "")
            except _CannotSay:
                inline += str(node)
        else:
            inline += str(node)  # Markdown already
    markdown = "\n\n".join(part.strip("\n") for part in [*parts, inline] if part.strip("\n "))
    return markdown if _same(markdown, text, render) else text


def _block_or_html(node, render):
    source = str(node)
    try:
        markdown = _block(node)
        if _same(markdown, source, render):
            return markdown
    except _CannotSay:
        pass
    # An empty line would end the block.
    return source if node.name == "pre" else re.sub(r"\n\s*\n", "\n", source)


# ———— Whether two texts give the same page ————


def _same(one, other, render):
    return _plain(render(one)) == _plain(render(other))


def _plain(html):
    """The page without what doesn't show: classes, spaces, and b for strong."""
    soup = BeautifulSoup(str(html), "html.parser")
    for tag in soup.find_all(True):
        tag.name = {"b": "strong", "i": "em"}.get(tag.name, tag.name)
        for name in _NO_MATTER:
            tag.attrs.pop(name, None)
        if tag.name == "span" and not tag.attrs:
            tag.unwrap()
    soup.smooth()
    out = _SPACE_RE.sub(" ", soup.decode(formatter="minimal"))
    # A space is as wide inside bold as outside it.
    out = re.sub(r"<(strong|em)>( *)</\1>", r"\2", out)
    out = re.sub(r"([ \xa0]+)</(strong|em|a)>", r"</\2>\1", out)
    out = _SPACE_RE.sub(" ", re.sub(r"<(strong|em|a)( [^>]*)?>([ \xa0]+)", r"\3<\1\2>", out))
    out = re.sub(r"\s*(</?(?:p|h[1-6]|ul|ol|li|blockquote|hr|br|figure|div|pre)\b[^>]*>)\s*", r"\1", out)
    # Neither of these takes any room.
    return re.sub(r"<br/></p>", "</p>", out).replace("<p></p>", "").strip()


# ———— Blocks ————


def _block(node):
    if node.name == "hr":
        return "---"
    if node.name in ("ul", "ol"):
        return _list(node)
    if node.name == "blockquote":
        inner = "\n\n".join(_block(child) for child in _elements(node))
        return "\n".join(f"> {line}".rstrip() for line in inner.split("\n"))
    if node.name not in _BLOCKS:
        raise _CannotSay
    text = _line(node)
    if node.name == "p":
        return text
    if "\n" in text:
        raise _CannotSay
    return f"{'#' * int(node.name[1])} {text}"


def _elements(node):
    """The elements in one that holds nothing else."""
    for child in node.children:
        if isinstance(child, Tag):
            yield child
        elif child.strip():
            raise _CannotSay


def _list(node):
    lines = []
    for number, item in enumerate(_elements(node), int(node.get("start") or 1)):
        if item.name != "li":
            raise _CannotSay
        inner = [c for c in item.children if isinstance(c, Tag) and c.name in ("ul", "ol")]
        text = _line(item, skip=inner).replace("\n", "\n    ")
        lines.append(f"{f'{number}.' if node.name == 'ol' else '-'} {text}")
        lines += [f"    {line}" for sub in inner for line in _list(sub).split("\n")]
    return "\n".join(lines)


# ———— Text ————


def _line(node, skip=()):
    text = _inline([c for c in node.children if not any(c is s for s in skip)])
    text = "\n".join(line.strip(" ") for line in text.split("\n")).strip(" \n")
    # An empty line would end the paragraph.
    text = re.sub(r"\n{2,}", lambda m: "<br>" * (len(m.group()) - 1) + "\n", text)
    return _START_RE.sub(_start, text)


def _start(m):
    space, number, sign = m.groups()
    if bool(number) != (sign == "."):
        return m.group(0)
    return f"{space}{number or ''}\\{sign}" if sign not in "=:" else f"{space}&#{ord(sign)};"


def _inline(nodes):
    nodes = list(nodes)
    out = ""
    for i, node in enumerate(nodes):
        if isinstance(node, Tag):
            after = nodes[i + 1].get_text() if i + 1 < len(nodes) else ""
            out += _inline_tag(node, out[-1:], after[:1])
        elif type(node) is NavigableString:
            text = _ESCAPE_RE.sub(r"\\\g<0>", _SPACE_RE.sub(" ", node))
            out += _ENTITY_RE.sub("&amp;", text).replace("<", "&lt;")
    return out


def _br(node, before, after):
    return "\n"


def _marked(node, before, after):
    """Bold or italic, its spaces outside the signs. Where a sign would touch a
    letter on one side and punctuation on the other, it stays a tag."""
    inner = _inline(node.children)
    text = inner.strip()
    if not text:
        return inner
    lead, _, tail = inner.partition(text)
    glued = (not lead and before.isalnum() and not text[0].isalnum()) or (
        not tail and after.isalnum() and not text[-1].isalnum()
    )
    mark = _MARKS[node.name]
    if glued or "\n" in text:
        return f"{lead}<{node.name}>{text}</{node.name}>{tail}"
    return f"{lead}{mark}{text}{mark}{tail}"


def _kept(node, before, after):
    return f"<{node.name}>{_inline(node.children)}</{node.name}>"


def _code(node, before, after):
    text = node.get_text()
    if "`" in text or not text.strip():
        raise _CannotSay
    return f"`{text}`"


def _address(url):
    url = str(url or "").strip()
    if not url or re.search(r"[<>\n]", url):
        raise _CannotSay
    return f"<{url}>" if re.search(r"[\s()]", url) else url


def _link(node, before, after):
    text = _inline(node.children)
    if not node.get("href"):
        return text
    if "\n" in text or not text.strip():
        raise _CannotSay
    return f"[{text}]({_address(node['href'])})"


def _image(node, before, after):
    alt = _SPACE_RE.sub(" ", node.get("alt") or "").replace("[", "(").replace("]", ")")
    return f"![{alt}]({_address(node.get('src'))})"


def _span(node, before, after):
    return _inline(node.children)


_INLINE = {
    "br": _br,
    "code": _code,
    "a": _link,
    "img": _image,
    "span": _span,
    **dict.fromkeys(_MARKS, _marked),
    **dict.fromkeys(_KEPT, _kept),
}


def _inline_tag(node, before, after):
    if node.name not in _INLINE:
        raise _CannotSay
    return _INLINE[node.name](node, before, after)
