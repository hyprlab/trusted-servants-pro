# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon website's Design & branding and Menu & footer screens, and
who may sign up for an account (a dialog on the Accounts screen)."""

from flask import flash, g, redirect, render_template, request, url_for

from ..fonts import all_fonts
from ..marathons import artwork, icons, logos, themes
from ..marathons import settings as marathon_settings
from ..marathons.context import art_url
from ..marathons.times import is_zone, zone_choices
from ..models import Page, db
from .core import _get_site_setting, admin_required, bp

TEXT = {"name": 120, "tagline": 300, "home_name": 100, "og_title": 200}
STORES = {
    "logo": logos.store,
    "logo_dark": logos.store,
    "tab_icon": icons.store_tab,
    "home_icon": icons.store_home,
    "share_image": lambda upload: artwork.store(upload, max_side=1600),
}
FOOTER_TEXT = {"footer_text": 400, "contact_email": 254}
SIGNUP_TEXT = {"notify": 254, "signup_intro": 600}


@bp.route("/marathons/design")
@admin_required
def marathon_design():
    s = _get_site_setting()
    mx = marathon_settings.get(s)
    return render_template(
        "marathon_admin/design.html",
        site=s,
        mx=mx,
        fonts=all_fonts(),
        themes=themes.THEMES,
        mx_art=art_url,
        preview_name=_preview_name,
    )


def _preview_name(field):
    return f"{artwork.PREFIX}preview-{field}"


def _preview_logos():
    """A live preview gets no files and writes none. It is told which logos
    were chosen or removed, and the page puts the chosen ones in."""
    said = {name: request.form.get(f"preview_{name}") for name in logos.MADE_FOR}
    return {name: _preview_name(name) if v == "new" else "" for name, v in said.items() if v}


def _pictures():
    """The pictures chosen and removed on the form."""
    if g.get("staged_preview"):
        return _preview_logos()
    changed = {}
    try:
        for name, store in STORES.items():
            upload = request.files.get(name)
            if upload and upload.filename:
                changed[name] = store(upload)
            elif request.form.get(f"remove_{name}") == "1":
                changed[name] = ""
    except artwork.ArtworkError:
        for stored in changed.values():
            artwork.discard(stored)
        raise
    return changed


def _design_values(form):
    values = {k: form.get(k, "").strip()[:size] for k, size in TEXT.items() if k in form}
    values["name"] = values.get("name") or marathon_settings.DEFAULTS["name"]
    values.update({k: form.get(k) == "1" for k in ("og_enabled", "logo_name", "mode_switch")})
    for key in ("brand", "accent"):
        if marathon_settings.HEX_RE.match(form.get(key, "")):
            values[key] = form[key].lower()
    keys = {f["key"] for f in all_fonts()}
    values.update({k: form[k] for k in ("heading_font", "body_font") if form.get(k) in keys})
    if form.get("mode") in marathon_settings.MODES:
        values["mode"] = form["mode"]
    if form.get("logo_height", "").isdigit():
        values["logo_height"] = max(16, min(64, int(form["logo_height"])))
    return values


@bp.route("/marathons/design/save", methods=["POST"])
@admin_required
def marathon_design_save():
    s = _get_site_setting()
    now = marathon_settings.get(s)
    try:
        pictures = _pictures()
    except artwork.ArtworkError as e:
        flash(str(e), "danger")
        return redirect(url_for("main.marathon_design"))
    marathon_settings.save(s, {**_design_values(request.form), **pictures})
    db.session.commit()
    if not g.get("staged_preview"):
        for name in pictures:
            artwork.discard(now[name])
    flash("Design saved", "success")
    return redirect(url_for("main.marathon_design"))


@bp.route("/marathons/design/theme", methods=["POST"])
@admin_required
def marathon_theme_save():
    """Change the theme: with the colors and fonts it was last used with, or
    with its own."""
    s, key = _get_site_setting(), request.form.get("marathon_theme")
    if key not in themes.BY_KEY:
        flash("Choose a theme first", "danger")
        return redirect(url_for("main.marathon_design"))
    marathon_settings.use_theme(s, key, restore=request.form.get("restore_mode") != "default")
    db.session.commit()
    flash(f"The website now uses {themes.find(key).name}", "success")
    return redirect(url_for("main.marathon_design"))


@bp.route("/marathons/menu")
@admin_required
def marathon_menu():
    s = _get_site_setting()
    zone = marathon_settings.get(s)["timezone"]
    common, rest = zone_choices(zone)
    built_in = [("Marathons", "/marathons"), ("Calendar", "/calendar"), ("Fellowships", "/fellowships")]
    pages = [
        (p.title, f"/{p.slug}") for p in Page.for_site(s).filter_by(is_published=True).order_by(Page.title)
    ]
    return render_template(
        "marathon_admin/menu.html",
        site=s,
        mx=marathon_settings.get(s),
        addresses=built_in + pages,
        zones=common,
        more_zones=rest,
    )


def _links(form, name):
    """The rows of a link list, the empty ones dropped."""
    rows = zip(form.getlist(f"{name}_label"), form.getlist(f"{name}_url"), strict=False)
    out = [{"label": label.strip()[:60], "url": url.strip()[:500]} for label, url in rows]
    return [r for r in out if r["label"] and r["url"]][:12]


@bp.route("/marathons/menu/save", methods=["POST"])
@admin_required
def marathon_menu_save():
    s, form = _get_site_setting(), request.form
    values = {k: form.get(k, "").replace("\r\n", "\n").strip()[:size] for k, size in FOOTER_TEXT.items()}
    values["menu"], values["footer_links"] = _links(form, "menu"), _links(form, "footer")
    values["timezone"] = form.get("timezone") if is_zone(form.get("timezone", "")) else ""
    marathon_settings.save(s, values)
    db.session.commit()
    flash("Menu and footer saved", "success")
    return redirect(url_for("main.marathon_menu"))


@bp.route("/marathons/sign-up/save", methods=["POST"])
@admin_required
def marathon_signup_save():
    s, form = _get_site_setting(), request.form
    values = {k: form.get(k, "").replace("\r\n", "\n").strip()[:size] for k, size in SIGNUP_TEXT.items()}
    if form.get("signup") in marathon_settings.SIGNUPS:
        values["signup"] = form["signup"]
    values.update({k: form.get(k) == "1" for k in ("signup_check", "signup_tell", "require_2fa")})
    marathon_settings.save(s, values)
    db.session.commit()
    flash("Sign-up settings saved", "success")
    return redirect(url_for("main.marathon_accounts"))
