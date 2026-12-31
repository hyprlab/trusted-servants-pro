# SPDX-License-Identifier: AGPL-3.0-or-later
"""Settings > Email Alerts: who gets which email, and the groups the
recipients are chosen from (app/alerts.py)."""

from flask import abort, flash, redirect, render_template, request, url_for

from .. import alerts
from ..models import AlertGroup, User, db
from .core import _get_site_setting, admin_required, bp

# What a new group can start as, while there is none of that name.
STARTERS = ("Public information", "Technical")


def _back():
    return redirect(
        url_for("main.email_alerts", **({"embed": "1"} if request.form.get("embed") == "1" else {}))
    )


@bp.route("/settings/email-alerts")
@admin_required
def email_alerts():
    site, groups = _get_site_setting(), alerts.groups()
    shown = [alerts.preview(alert, site, groups) for alert in alerts.every(site)]
    names = {g.name.lower() for g in groups}
    return render_template(
        "email_alerts.html",
        site=site,
        shown=shown,
        groups=groups,
        gets={
            token: [s["alert"].label for s in shown if token in s["goes_to"]]
            for token in [alerts.ADMINS, *map(alerts.group_token, groups)]
        },
        group_token=alerts.group_token,
        admins=alerts.addresses(alerts.ADMINS),
        starters=[name for name in STARTERS if name.lower() not in names],
        people=User.query.filter_by(disabled=False).order_by(db.func.lower(User.display_name)).all(),
    )


@bp.route("/settings/email-alerts", methods=["POST"])
@admin_required
def email_alerts_save():
    """Store the alerts the form had: another may have come since it opened."""
    site, posted = _get_site_setting(), set(request.form.getlist("alert"))
    for alert in alerts.every(site):
        if alert.key not in posted:
            continue
        alert.turn(site, request.form.get(f"on-{alert.key}") == "1")
        if alert.field:
            alert.choose(site, alerts.read(request.form, f"to-{alert.key}"))
    if not site.storage_alert_enabled:
        site.storage_alert_sent = None  # turned on again, it reports a disk that is still full
    db.session.commit()
    flash("Email alerts saved", "success")
    return _back()


@bp.route("/settings/email-alerts/groups", methods=["POST"])
@bp.route("/settings/email-alerts/groups/<int:group_id>", methods=["POST"])
@admin_required
def alert_group_save(group_id=None):
    group = db.session.get(AlertGroup, group_id) or abort(404) if group_id else AlertGroup()
    name = " ".join(request.form.get("name", "").split())[:60]
    if not name:
        flash("Give the group a name.", "danger")
        return _back()
    group.name = name
    ids = [int(i) for i in request.form.getlist("user") if i.isdigit()]
    group.users = User.query.filter(User.id.in_(ids)).all()
    group.addresses = alerts.read_addresses(request.form.get("addresses", "")) or None
    db.session.add(group)
    db.session.commit()
    flash(f"{name} saved", "success")
    return _back()


@bp.route("/settings/email-alerts/groups/<int:group_id>/delete", methods=["POST"])
@admin_required
def alert_group_delete(group_id):
    group = db.session.get(AlertGroup, group_id) or abort(404)
    alerts.forget(_get_site_setting(), group)
    db.session.delete(group)
    db.session.commit()
    flash(f"{group.name} deleted", "success")
    return _back()
