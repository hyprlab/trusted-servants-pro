# SPDX-License-Identifier: AGPL-3.0-or-later
"""The branded notification email the public forms send, and the logo and
field helpers it is built from.
"""

import os
from datetime import UTC

from flask import current_app, g, render_template, url_for


def _branded_field(label, value, ftype=None):
    """One plain labelled row for the branded email. Returns None when the
    value is empty so callers can build rows with a list comprehension and
    drop blanks. ``ftype`` ('email'/'phone'/'url') makes the value a link."""
    if value is None:
        return None
    v = str(value).strip()
    if not v:
        return None
    return {"label": label, "value": v, "type": ftype}


def _render_branded_email(
    site,
    *,
    title,
    submitted=None,
    intro=None,
    sections=None,
    fields=None,
    files=None,
    cta_url=None,
    cta_label=None,
    buttons=None,
    meta_text=None,
    meta_url=None,
    meta_url_label=None,
    style=None,
):
    """Render the shared branded notification email (``email/branded.html``)
    and return the HTML string, or None on any failure so a render error can
    never block the underlying notification. Accepts either pre-built
    ``sections`` (list of {heading, rows}) or a flat ``fields`` list (wrapped
    into a single unheaded section). Rows with a falsy value are dropped.
    ``style`` shows it in another look than the one chosen (app/email_styles.py)."""
    if sections is None:
        rows = [f for f in (fields or []) if f]
        sections = [{"heading": None, "rows": rows}] if rows else []
    else:
        sections = [
            {"heading": s.get("heading"), "rows": [r for r in (s.get("rows") or []) if r]} for s in sections
        ]
        sections = [s for s in sections if s["rows"]]
    try:
        look = _email_look(site, style)
        logo_url, logo_file = _email_site_logo(site, look)
        return render_template(
            "email/branded.html",
            look=look,
            font_sheets=[_email_asset_url(site, endpoint, **v) for endpoint, v in look["font_sheets"]],
            font_faces=[(name, _email_asset_url(site, to, **v)) for name, to, v in look["font_faces"]],
            site_name=_email_site_name(site),
            site_logo_url=logo_url,
            name_beside_logo=_email_name_beside_logo(site),
            logo_ground=_email_logo_ground(site, logo_file, look),
            tspro_logo_url=_email_tspro_logo_url(site),
            site_home_url=(
                (getattr(site, "site_url", None) or "").strip().rstrip("/") + "/"
                if (getattr(site, "site_url", None) or "").strip()
                else None
            ),
            title=title,
            submitted=submitted,
            intro=intro,
            sections=sections,
            files=files or [],
            buttons=buttons or [],
            cta_url=cta_url,
            cta_label=cta_label,
            meta_text=meta_text,
            meta_url=meta_url,
            meta_url_label=meta_url_label,
        )
    except Exception:  # noqa: BLE001 — HTML is a nicety; never block the send
        return None


def _email_look(site, style):
    """The look to send with; a theme that can't be worked out never holds an
    email back."""
    from .. import email_styles

    try:
        return email_styles.look(site, style)
    except Exception:  # noqa: BLE001
        current_app.logger.exception("email style failed; using the standard one")
        return email_styles.STANDARD_LOOK


def _email_submission_local(site, dt):
    """Site-local 'Jun 15, 2026 · 9:51 AM EDT' string for an email, from a
    naive-UTC stored datetime. Falls back to a UTC stamp on any error."""
    if not dt:
        return ""

    try:
        from ..timezone import site_timezone

        return dt.replace(tzinfo=UTC).astimezone(site_timezone(site)).strftime("%b %-d, %Y · %-I:%M %p %Z")
    except Exception:
        return dt.strftime("%b %d, %Y · %H:%M UTC")


def _email_asset_url(site, endpoint, **values):
    """Absolute URL for an image referenced in an HTML email.

    Prefers the admin-configured canonical ``site_url`` over the request
    host so logos always resolve to the public domain — even for
    background or admin-triggered sends whose request host may be an
    internal/Docker hostname a recipient's mail client can't reach.
    Falls back to Flask's request-context external URL when ``site_url``
    isn't set. The cache-bust ``?v=`` token (if any) is preserved."""
    base = (getattr(site, "site_url", None) or "").strip().rstrip("/")
    if g.get("email_preview"):  # shown on this server, whatever its address
        return url_for(endpoint, **values)
    if base:
        return base + url_for(endpoint, **values)
    return url_for(endpoint, _external=True, **values)


def _email_tspro_logo_url(site):
    """Absolute URL to the bundled Trusted Servants Pro email logo."""
    return _email_asset_url(site, "static", filename="img/logo_tspro_email.png")


def _email_logo_file(filename):
    """The path of a RASTER version of ``filename`` to serve in an email —
    the file itself when it's already a raster, else its same-stem ``.png``
    twin. Email clients can't render SVG, so an SVG logo needs the twin; if it's missing we rasterize it on the spot
    (older uploads predate the auto-twin on upload, and the per-route
    on-demand generator never runs unless its URL is actually emitted —
    which is exactly the decision this gate makes). Returns "" (→ the
    email falls back to text) only when there's no raster and none can be
    produced."""
    import os as _os

    if not filename:
        return ""
    folder = current_app.config["UPLOAD_FOLDER"]
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext in ("png", "jpg", "jpeg", "gif", "webp"):
        path = _os.path.join(folder, filename)
        return path if _os.path.isfile(path) else ""
    if ext != "svg":
        return ""
    stem = filename.rsplit(".", 1)[0] if "." in filename else filename
    png_path = _os.path.join(folder, stem + ".png")
    if _os.path.isfile(png_path):
        return png_path
    svg_path = _os.path.join(folder, filename)
    if not _os.path.isfile(svg_path):
        return ""
    from ..svg_raster import svg_file_to_png

    svg_file_to_png(svg_path, png_path, output_width=640)
    return png_path if _os.path.isfile(png_path) else ""


def _email_logo_ground(site, path, look):
    """The color to put behind the logo, or "". A logo made for a white page
    can vanish on the dark top of a themed email. A Marathon website with a
    logo for light and one for dark backgrounds has the right one there."""
    from PIL import Image

    from .. import email_styles

    if not path or not _email_may_lose_logo(site, look):
        return ""
    try:
        with Image.open(path) as picture:
            picture = picture.convert("RGBA")
            picture.thumbnail((48, 48))
            seen = [f"#{r:02x}{g:02x}{b:02x}" for r, g, b, a in picture.getdata() if a > 127]
    except OSError:
        return ""
    return email_styles.plate(seen, look["head"] or look["card"])


def _email_may_lose_logo(site, look):
    if not site.is_marathon:
        return look["themed"]
    from ..marathons import settings as marathon_settings

    now = marathon_settings.get(site)
    return not (now["logo"] and now["logo_dark"])


def _email_site_name(site):
    if site and site.is_marathon:
        from ..marathons import settings as marathon_settings

        return marathon_settings.get(site)["name"]
    return (getattr(site, "frontend_title", None) if site else None) or "Notification"


def _email_name_beside_logo(site):
    if not (site and site.is_marathon):
        return False
    from ..marathons import settings as marathon_settings

    return marathon_settings.get(site)["logo_name"]


def _email_marathon_logo(site, look):
    """The version of the Marathon website's logo that reads on the top of the
    email. ``v`` changes with the picture, past what mail apps have kept."""
    from ..marathons import logos
    from ..marathons import settings as marathon_settings

    found = logos.on_color(marathon_settings.get(site), look["head"] or look["card"])
    path = logos.path_of(found["stored"]) if found else ""
    if not os.path.isfile(path):
        return "", ""
    v = f"{found['stored'].removeprefix('marathon-')[:8]}-{logos.EMAIL_BOX[1]}"
    return _email_asset_url(site, "marathons.email_logo", made_for=found["made_for"], v=v), path


def _email_site_logo(site, look):
    """``(absolute URL, path)`` of a RASTER site logo for emails, or two empty
    strings (which makes the email fall back to the site name as text).

    Prefers a PNG version of the **header** logo (Website → Header),
    falling back to the footer logo. Email clients can't render SVG, so an
    SVG logo resolves to the same-stem ``.png`` twin made on upload (and
    rasterized on demand by the ``*_logo.png`` routes if it's missing)."""
    if not site:
        return "", ""
    if site.is_marathon:
        return _email_marathon_logo(site, look)
    for filename, endpoint in (
        (site.frontend_logo_filename, "public.site_frontend_logo_png"),
        (site.footer_logo_filename, "public.site_footer_logo_png"),
    ):
        path = _email_logo_file(filename)
        if path:
            return _email_asset_url(site, endpoint), path
    return "", ""


def _email_submission_fields(blocks, payload):
    """Per-field render data for the submission email: label + type, plus a
    value (text fields) or an options list carrying each option's checked
    state (checkbox / radio) so the email can draw real check / radio
    boxes."""
    out = []
    for block in blocks:
        if not isinstance(block, dict):
            continue
        name = block.get("name")
        if not name or name not in payload:
            continue
        btype = block.get("type") or "text"
        entry = {"label": block.get("label") or name, "type": btype}
        val = payload.get(name)
        if btype == "checkboxes":
            # Only the options the submitter actually ticked (each shown
            # with a check mark) — unticked options are left off.
            checked = val if isinstance(val, (list, tuple)) else ([val] if val else [])
            entry["multi"] = True
            entry["options"] = [{"text": o} for o in (block.get("options") or []) if o in checked]
        elif btype == "radio":
            entry["multi"] = False
            entry["options"] = [{"text": val}] if val else []
        else:
            if isinstance(val, (list, tuple)):
                val = ", ".join(str(x) for x in val)
            entry["value"] = "" if val is None else str(val)
        out.append(entry)
    return out
