# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the icon chooser of the run book asks for: the icon that goes with a
name, a search, and drawings (app/icon_library/)."""

from flask import jsonify, request

from ..icon_library import drawing, names
from ..icon_library.store import Unreachable
from ..models import CustomIcon
from ..runbook import icons
from .core import bp
from .runbook import runbook_required

AT_ONCE = 60


@bp.route("/runbook/icons/match", methods=["POST"])
@runbook_required
def runbook_icon_match():
    """Posted, so what someone's accounts are called isn't in the server's log."""
    ref = icons.match(request.form.get("name", "")[:160], request.form.get("url"))
    return jsonify(ref=ref, drawn=drawing.draw([ref]).get(ref) if ref else None)


@bp.route("/runbook/icons/draw", methods=["POST"])
@runbook_required
def runbook_icon_draw():
    return jsonify(drawing.draw(request.form.getlist("ref")[:AT_ONCE]))


def _uploads(query):
    words = query.lower().split()
    rows = CustomIcon.query.order_by(CustomIcon.created_at.desc())
    return [
        {"ref": f"custom:{icon.id}", "label": icon.name, "from": names.FROM["custom"], "upload": icon.id}
        for icon in rows
        if all(word in icon.name.lower() for word in words)
    ]


@bp.route("/runbook/icons/search")
@runbook_required
def runbook_icon_search():
    """Icons for what was typed, in one place or in all of them. What this
    server knows is still found when Iconify can't be reached."""
    query, where = request.args.get("q", "").strip()[:80], request.args.get("in", "all")
    if where == "uploads":
        return jsonify(icons=_uploads(query))
    if where == "logos":
        found, count = names.logos(query)
        return jsonify(icons=found, count=count)
    found = [*_uploads(query), *names.logos(query, 24)[0]] if where == "all" and query else []
    try:
        found += names.iconify(query, where) if query else []
    except Unreachable:
        return jsonify(icons=found, problem="Iconify can't be reached now, so its icons are missing.")
    return jsonify(icons=found)
