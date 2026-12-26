# SPDX-License-Identifier: AGPL-3.0-or-later
"""Exporting and importing the public websites as a zip (app/bundle/)."""

from flask import flash, redirect, request, url_for

from ..bundle import archive
from .core import _safe_referrer, admin_required, bp


@bp.route("/settings/frontend-export")
@admin_required
def data_frontend_export():
    return archive.send(name="tsp-website")


def _imported():
    """Apply the file on the form; returns what is wrong, or None."""
    f = request.files.get("archive")
    if not f or not f.filename:
        return "Choose a website bundle (.zip) to import"
    if request.form.get("confirm") != "REPLACE":
        return "Type REPLACE in the confirmation box to overwrite the website"
    with archive.spare_file() as path:
        f.save(path)
        ok, result = archive.apply(path)
    return None if ok else result


@bp.route("/settings/frontend-import", methods=["POST"])
@admin_required
def data_frontend_import():
    wrong = _imported()
    if wrong:
        flash(wrong, "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    flash("Website imported: its settings, menu, pages, fonts, icons and files are in place", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_dashboard"))
