"""What the menu's elements need from the server on the public page: which
links point at the page being shown (Breakdance's is_current_url). The
builder's canvas renders the same templates without it."""

from __future__ import annotations

from markupsafe import Markup


def _same_path(href: str, path: str) -> bool:
    if not href or href.startswith(("#", "mailto:", "tel:")) or "://" in href:
        return False
    href = href.split("#", 1)[0].split("?", 1)[0]
    norm = lambda s: s.rstrip("/") or "/"  # noqa: E731
    return bool(href) and norm(href) == norm(path)


def current_checker(ctx):
    """is_current(link) for the page being shown, or None in the builder
    (it isn't on the page it edits)."""
    from flask import has_request_context, request

    if ctx.builder or not has_request_context():
        return None
    path = request.path

    def is_current(v) -> bool:
        return _same_path(ctx.links.href(v), path)

    return is_current


def global_block(block_id, ctx) -> Markup:
    """Nothing: TS Pro has no global blocks (Hyprweb's menus could open one)."""
    return Markup("")


def render(type_: str, node: dict, p: dict, doc_id, ctx, container: bool = False, **extra) -> Markup:
    """An element through its own template, as render.render_element does,
    with extra names (and its children, for a container)."""
    from .. import render as R

    if container:
        children, items = R.render_children(node, doc_id, ctx)
    else:
        children, items = Markup(""), []
    el_id = node.get("id") or "x"
    cls = R.element_class(doc_id, el_id)
    extra.setdefault("is_current", current_checker(ctx))
    html = (
        R.template_env()
        .get_template(f"{type_}.html")
        .render(
            p=p,
            el={"id": el_id, "type": type_, "cls": cls},
            children=children,
            items=items,
            ctx={"builder": ctx.builder, "doc": doc_id},
            attrs=R.attrs_for(type_, el_id, doc_id, p, ctx.builder),
            **R._tabs(p),
            **R._helpers(ctx),
            **extra,
        )
    )
    R.style(type_, p, cls, ctx)
    return Markup(html.strip())
