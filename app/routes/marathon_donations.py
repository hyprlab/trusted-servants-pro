# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon website's Donations screen."""

from flask import flash, redirect, render_template, request, url_for

from ..builder import marathon_convert, site_convert
from ..marathons import donations, parts, times
from ..marathons import settings as marathon_settings
from ..models import db
from .core import _get_site_setting, admin_required, bp


def _in_footer(site):
    """Whether the footer has a place for the section: every layout does, one
    made in the builder may not."""
    place = parts.of(site)
    tree = site_convert.stored(place, "footer") or marathon_convert.footer_tree(
        place.frontend_footer_template
    )
    return "mx_donations" in site_convert.footer_block_types(tree)


@bp.route("/marathons/donations")
@admin_required
def marathon_donations():
    s = _get_site_setting()
    return render_template(
        "marathon_admin/donations.html",
        site=s,
        d=donations.get(s),
        plain=donations.plain,
        currencies=donations.CURRENCIES,
        months=donations.MONTHS,
        today=times.to_local(times.utcnow(), marathon_settings.default_zone(s)).date().isoformat(),
        in_footer=_in_footer(s),
    )


@bp.route("/marathons/donations/save", methods=["POST"])
@admin_required
def marathon_donations_save():
    s = _get_site_setting()
    donations.save(s, request.form)
    db.session.commit()
    wrong = donations.unfinished(request.form)
    if wrong:
        flash(f"Donations saved, without an address that isn't one: {', '.join(wrong)}", "warning")
    else:
        flash("Donations saved", "success")
    return redirect(url_for("main.marathon_donations"))
