# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adding and editing any group's marathon in TS Pro admin: the editor of
app/marathons/editor.py, open at a desk of its own."""

from flask import request, url_for
from sqlalchemy import func

from ..marathons import accounts, claims, editor, links
from ..marathons import settings as marathon_settings
from ..marathons.desk import ADMIN_LOOK, Desk, attach
from ..models import db
from ..models.marathons import Marathon, MarathonAccount, MarathonProgram
from .core import _get_site_setting, admin_required, bp
from .marathon_admin import render

NEW_GROUP = "new"


def _approved():
    return MarathonAccount.query.filter_by(status="approved").order_by(func.lower(MarathonAccount.group_name))


def _numbered(model, raw):
    return db.session.get(model, int(raw)) if (raw or "").isdigit() else None


class AdminDesk(Desk):
    """An admin editing the marathon of any group."""

    blueprint = "main"
    names = "marathon_desk_"
    layout = "marathon_admin/editor.html"
    look = ADMIN_LOOK
    is_admin = True
    one_page = True

    def home(self):
        return url_for("main.marathon_list")

    def find(self, marathon_id):
        return db.get_or_404(Marathon, marathon_id)

    def render(self, name, **more):
        return render(name, "marathon_admin" if name == "marathon" else "marathons/account", **more)

    def choices(self):
        return {"groups": accounts.pick_list()}

    def start_values(self):
        asked = _numbered(MarathonAccount, request.args.get("group"))
        return {
            "timezone": marathon_settings.default_zone(_get_site_setting()),
            "format": "online",
            "account_id": asked.id if asked else "" if _approved().first() else NEW_GROUP,
        }

    def account_for(self, form):
        """The group picked, or one made for a name typed in."""
        if form.get("account_id") != NEW_GROUP:
            account = _numbered(MarathonAccount, form.get("account_id"))
            return account, {} if account else {"account_id": "Choose the group that holds it."}
        name = form.get("group_name", "").strip()[:160]
        if not name:
            return None, {"group_name": "Enter the group's name."}
        website = links.tidy(form.get("group_website"))
        if website is None:
            return None, {"group_website": links.problem()}
        known = _approved().filter(func.lower(MarathonAccount.group_name) == name.lower()).first()
        program = _numbered(MarathonProgram, form.get("program_id"))
        zone = marathon_settings.default_zone(_get_site_setting())
        if known:
            known.website = known.website or website
            return known, {}
        return accounts.made_by_admin(
            name, program_id=program.id if program else None, timezone=zone, website=website
        ), {}

    def before_save(self, marathon, form):
        account = _numbered(MarathonAccount, form.get("account_id"))
        if account is not None:
            marathon.account = account
            claims.moved(marathon)


# Deleting from the list keeps its tab (marathon_admin.marathon_delete).
_ROUTES = [route for route in editor.ROUTES if route[0] is not editor.delete_marathon]
attach(bp, AdminDesk(), admin_required, "/marathons/edit", _ROUTES)
