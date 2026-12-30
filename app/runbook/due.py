# SPDX-License-Identifier: AGPL-3.0-or-later
"""What in the run book needs attention: renewals that are due soon,
procedures nobody has checked for a while, and what someone who has left still
has: passwords and a TS Pro account."""

import calendar
from datetime import timedelta

from flask import url_for

from ..models import RunbookAccount, RunbookPage, RunbookPerson, RunbookRenewal, User, db
from ..timezone import now_in

OLD_PASSWORD_DAYS = 365


def today(site):
    return now_in(site).date()


def add_months(day, months):
    """The same day some months later, or the last of a shorter month."""
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    return day.replace(year=year, month=month + 1, day=min(day.day, calendar.monthrange(year, month + 1)[1]))


def in_days(day, now):
    """How far away a day is, in words."""
    days = (day - now).days
    if days in (0, 1, -1):
        return {0: "today", 1: "tomorrow", -1: "yesterday"}[days]
    return f"in {days} days" if days > 0 else f"{-days} days ago"


# ———— Renewals ————


def is_due(renewal, now):
    """Whether it is time to think of it: from ``remind_days`` before."""
    return not renewal.is_done and now >= renewal.due_on - timedelta(days=renewal.remind_days)


def due_renewals(now):
    waiting = RunbookRenewal.query.filter_by(is_done=False).order_by(RunbookRenewal.due_on)
    return [r for r in waiting if is_due(r, now)]


def renew(renewal, now):
    """It was renewed: on to the next date, or done when there is none."""
    renewal.renewed_on = now
    if not renewal.every_months:
        renewal.is_done = True
        return
    first, times = renewal.due_on, 1
    # At least one step on, and past today when some were missed. Counted
    # from the first date, so the 31st isn't lost to a short month.
    while (due := add_months(first, renewal.every_months * times)) <= now:
        times += 1
    renewal.due_on = due


# ———— Procedures and accounts ————


def is_stale(page, now):
    if not page.check_months:
        return False
    return page.checked_on is None or add_months(page.checked_on, page.check_months) <= now


def left(account):
    """Who has left and still knows the password."""
    return [p for p in account.people if p.has_left]


def reach(account):
    """How many people the group can still ask for it."""
    return sum(not p.has_left for p in account.people)


def still_users():
    """Who has left and can still sign in to TS Pro, each with that account.
    It is theirs when it has their email address."""
    same = db.func.lower(User.email) == db.func.lower(RunbookPerson.email)
    pairs = db.session.query(RunbookPerson, User).join(User, same).order_by(RunbookPerson.name)
    return pairs.filter(
        RunbookPerson.has_left.is_(True), RunbookPerson.keeps_user.is_(False), User.disabled.is_(False)
    ).all()


def is_old(account, now):
    return account.changed_on is not None and (now - account.changed_on).days > OLD_PASSWORD_DAYS


# ———— All of it ————


def _item(kind, row, icon, title, body, url, when):
    """``when`` is part of the key: dismissed once, it comes back the next time."""
    return {
        "key": f"runbook_{kind}:{row.id}:{when}",
        "kind": kind,
        "id": row.id,
        "icon": icon,
        "title": title,
        "body": body,
        "url": url,
    }


def renewal_url(r):
    """Where it is edited: its account's page."""
    return url_for("main.runbook_account", account_id=r.account_id, _anchor=f"renewal-{r.id}")


def _renewal(r, now):
    verb = "was due" if r.due_on < now else "is due"
    said = f"{r.name} {verb} {in_days(r.due_on, now)}"
    detail = " · ".join(filter(None, [f"{r.due_on:%b} {r.due_on.day}, {r.due_on.year}", r.cost]))
    return _item("renewal", r, "calendar-clock", said, detail, renewal_url(r), r.due_on)


def _account(account):
    gone = left(account)
    names = ", ".join(p.name for p in gone)
    said = f"Change the password of {account.name}"
    detail = f"{names} {'has left and still knows' if len(gone) == 1 else 'have left and still know'} it."
    url = url_for("main.runbook_person", person_id=gone[0].id)
    return _item("account", account, "key", said, detail, url, names[:60])


def _user(person, user):
    said = f"Disable the TS Pro account of {person.name}"
    detail = f"They have left and can still sign in{', as an admin' if user.is_admin() else ''}."
    url = url_for("main.runbook_person", person_id=person.id)
    return _item("user", person, "user", said, detail, url, user.id)


def _page(page):
    said = f"Check that “{page.title}” is still right"
    when = page.checked_on
    detail = f"Last checked {when:%b} {when.day}, {when.year}" if when else "Never checked"
    return _item("page", page, "clipboard", said, detail, url_for("main.runbook_page", page_id=page.id), when)


def to_do(site):
    """Everything that needs attention, the most pressing first."""
    now = today(site)
    return [
        *(_renewal(r, now) for r in due_renewals(now)),
        *(_account(a) for a in RunbookAccount.query.order_by(RunbookAccount.name) if left(a)),
        *(_user(*pair) for pair in still_users()),
        *(_page(p) for p in RunbookPage.query.order_by(RunbookPage.title) if is_stale(p, now)),
    ]
