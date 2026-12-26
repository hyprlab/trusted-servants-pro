# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon website's icons: the one in a browser tab and the one on a
phone's home screen. Without uploaded ones, a site has the built-in pair in
``static/marathons/img/``."""

from io import BytesIO

from . import artwork

TAB_SIDE = 256
HOME_SIDE = 180


def drawing(data, **size):
    """An SVG as a picture of the given ``output_width`` or ``output_height``,
    so no visitor gets the file itself. CairoSVG fetches nothing the drawing points to: neither addresses nor files."""
    import cairosvg

    from ..routes.uploads import _sanitize_svg

    try:
        return cairosvg.svg2png(bytestring=_sanitize_svg(data), **size)
    except Exception:  # noqa: BLE001 — any drawing the library can't read
        raise artwork.ArtworkError("That SVG couldn't be read. Use a PNG.") from None


def _same_ico(data):
    """An ICO written again with every size it came with: the small ones are
    often drawn by hand."""
    from PIL import Image

    im = Image.open(BytesIO(data))
    frames = [im.ico.getimage(size).convert("RGBA") for size in sorted(im.info["sizes"])]
    out = BytesIO()
    frames[-1].save(out, "ICO", sizes=[f.size for f in frames], append_images=frames[:-1])
    return artwork.keep(out.getvalue(), "ico")


def _square(im, side, back):
    """The picture as a square PNG, on ``back`` where it leaves room."""
    from PIL import Image

    im = im.convert("RGBA")
    im.thumbnail((side, side))
    edge = max(im.size)
    out = Image.new("RGBA", (edge, edge), back)
    out.alpha_composite(im, ((edge - im.width) // 2, (edge - im.height) // 2))
    data = BytesIO()
    out.save(data, "PNG", optimize=True)
    return artwork.keep(data.getvalue(), "png")


def store_tab(upload):
    data = artwork.read(upload)
    if upload.filename.lower().endswith(".svg"):
        data = drawing(data, output_width=TAB_SIDE, output_height=TAB_SIDE)
    im = artwork.opened(data, artwork.KINDS | {"ICO"})
    return _same_ico(data) if data.startswith(b"\0\0\1\0") else _square(im, TAB_SIDE, (0, 0, 0, 0))


def store_home(upload):
    """iPhones paint what is see-through black, so it's made white here."""
    return _square(artwork.opened(artwork.read(upload)), HOME_SIDE, (255, 255, 255, 255))
