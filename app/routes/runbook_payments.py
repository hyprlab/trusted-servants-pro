# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the services in the run book are paid with: the list, and a page for
each card or payment app account with the services billed to it."""

from flask import abort, request, url_for

from ..models import RunbookPayment, RunbookService, db
from ..runbook import forms
from .core import bp
from .runbook import in_order, matching, render, runbook_required
from .runbook_records import add_page, by_name, payments, save_page

COLUMNS = {
    "name": lambda p: p.name.lower(),
    "holder": lambda p: p.holder.lower(),
    "expires": lambda p: p.due_on,
    "services": lambda p: p.pays_for.lower(),
}


@bp.route("/runbook/payments")
@runbook_required
def runbook_payments():
    q = request.args.get("q", "").strip()
    fields = ("name", "label", "holder", "handle", "address", "notes", "pays_for")
    rows, sort = in_order(matching(payments(), q, *fields), COLUMNS, "name")
    return render("payments", "payments", rows=rows, q=q, sort=sort)


@bp.route("/runbook/payments/new")
@bp.route("/runbook/payments/<int:payment_id>")
@runbook_required
def runbook_payment(payment_id=None):
    payment = db.session.get(RunbookPayment, payment_id) or abort(404) if payment_id else None
    services = [s for s in by_name(RunbookService) if not s.is_done or payment and s.payment is payment]
    return render("payment", "payments", payment=payment, services=services, kinds=RunbookPayment)


@bp.route("/runbook/payments/new", methods=["POST"])
@runbook_required
def runbook_payment_add():
    return add_page(RunbookPayment(), "payments", url_for("main.runbook_payment"), forms.payment)


@bp.route("/runbook/payments/<int:payment_id>", methods=["POST"])
@runbook_required
def runbook_payment_save(payment_id):
    payment = db.session.get(RunbookPayment, payment_id) or abort(404)
    return save_page(payment, url_for("main.runbook_payment", payment_id=payment.id), forms.payment)
