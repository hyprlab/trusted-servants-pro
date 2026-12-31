# SPDX-License-Identifier: AGPL-3.0-or-later
"""Who gets the emails TS Pro sends about itself: a form that was filled in,
a request for access, a backup that failed.

An alert keeps its recipients as text, separated by commas: ``admins`` for
every admin, ``group:3`` for a group from Settings > Email Alerts, or an email
address. Texts from before there were groups are addresses alone. The website
says which alerts it has (websites/base.py)."""

import re
from dataclasses import dataclass

from flask import flash

from .models import AlertGroup, CustomForm, User

ADMINS = "admins"
ADDRESS = re.compile(r"[^\s@,;<>\"]+@[^\s@,;<>\"]+")
# Recipients an alert can fall back on: the column, and what the screens call them.
ACCESS = ("access_request_to", "the people who get access requests")
SUBMISSIONS = ("submission_to", "the people who get announcements and events")
BESIDE_FORM = ("contact_page_email", "the contact shown beside the form")


@dataclass(frozen=True)
class Alert:
    key: str
    label: str
    about: str
    icon: str = "mail"
    field: str = ""  # the column with its recipients
    then: tuple = ()  # what to try when nobody is chosen: (column, in words)
    last: str = ""  # and who gets it after that
    switch: str = ""  # its on/off column; SiteSetting.alerts_off without one
    same_as: str = ""  # goes where another alert goes
    form: object = None  # the CustomForm that has the field

    def read(self, site, name):
        return getattr(self.form or site, name, None)

    def write(self, site, name, value):
        setattr(self.form or site, name, value)

    def chosen(self, site):
        return self.read(site, self.field) or ""

    def choose(self, site, raw):
        self.write(site, self.field, raw or None)

    def is_on(self, site):
        return bool(self.read(site, self.switch)) if self.switch else self.key not in _off(site)

    def turn(self, site, on):
        if self.switch:
            self.write(site, self.switch, on)
        else:
            off = _off(site) - {self.key} | (set() if on else {self.key})
            site.alerts_off = ",".join(sorted(off)) or None


def _off(site):
    return {key for key in (site.alerts_off or "").split(",") if key}


# ———— The alerts ————

SYSTEM = (
    Alert(
        "backups",
        "Backup failed",
        "When a scheduled backup stops working. Once, until it has worked again.",
        "database",
        field="backup_alert_to",
        last=ADMINS,
    ),
    Alert(
        "storage",
        "Storage is nearly full",
        "At 85% of the data volume or the server's disk, and again only after it has dropped below 80%.",
        "hard-drive",
        field="storage_alert_to",
        last=ADMINS,
        switch="storage_alert_enabled",
    ),
)
RENEWALS = Alert(
    "renewals",
    "Renewals coming up",
    "When a service in the run book renews or a card expires soon, and again on the day.",
    "calendar-clock",
    field="runbook_alert_to",
    last=ADMINS,
)
WEBSITE = (
    Alert(
        "access",
        "Access requests",
        "When someone asks for an account on the login screen.",
        "user-plus",
        field="access_request_to",
    ),
    Alert(
        "contact",
        "Contact form",
        "Messages from the website's contact form.",
        field="contact_form_to",
        then=(BESIDE_FORM, ACCESS),
    ),
    Alert(
        "submission",
        "Announcements and events",
        "When a visitor submits an announcement or an event to review.",
        "megaphone",
        field="submission_to",
        then=(ACCESS,),
    ),
    Alert(
        "story",
        "Stories",
        "When a visitor submits a story to review.",
        "book-open",
        field="story_form_to",
        then=(SUBMISSIONS, ACCESS),
    ),
    Alert(
        "recovery",
        "Recovery contacts",
        "New entries and update requests to review.",
        "phone",
        field="recovery_contacts_to",
        then=(ACCESS,),
        switch="recovery_contacts_email_alerts",
    ),
    Alert(
        "recovery_removal",
        "Recovery contacts removed",
        "When someone takes their own entry off the list, or reports a request as not theirs.",
        "trash",
        switch="recovery_contacts_removal_alerts",
        same_as="recovery",
    ),
)


def for_form(form):
    about = "Sent each time the form is filled in. The answers are in its inbox either way."
    return Alert(f"form-{form.id}", form.title, about, "file-text", field="recipients_csv", form=form)


def of_website():
    """The alerts of the Fellowship website and its forms."""
    return [*WEBSITE, *map(for_form, CustomForm.query.order_by(CustomForm.title))]


def every(site):
    """The alerts of this install: its website's, then the system's."""
    from . import websites

    return [*websites.of(site).alerts(), *SYSTEM, *([RENEWALS] if site.runbook_enabled else [])]


def find(site, key):
    return next(alert for alert in every(site) if alert.key == key)


# ———— Whom a text means ————


def _tokens(raw):
    return [t.strip() for t in str(raw or "").replace(";", ",").split(",") if t.strip()]


def group_token(group):
    return f"group:{group.id}"


def addresses(raw):
    """The email addresses in a recipients text, each once."""
    found = {}
    for token in _tokens(raw):
        for email in _expand(token):
            found.setdefault(email.lower(), email)
    return list(found.values())


def _expand(token):
    if token == ADMINS:
        return [u.email for u in User.query.filter_by(role="admin", disabled=False) if u.email]
    if token.startswith("group:"):
        group = AlertGroup.query.filter_by(id=token[6:]).first()
        return group.emails() if group else []
    return [token]


def _choices(site, alert):
    """Every text that may say who gets an alert, the first that has an
    address winning: ``(who it is, in words, text)``."""
    source = find(site, alert.same_as) if alert.same_as else alert
    yield "", source.chosen(site)
    for column, who in source.then:
        yield who, source.read(site, column)
    yield "every admin", source.last


def _in_force(site, alert):
    """The text that says who gets an alert: none while it is off."""
    if not alert.is_on(site):
        return ""
    return next((raw for _who, raw in _choices(site, alert) if addresses(raw)), "")


def to(site, alert):
    """The addresses an alert goes to."""
    return addresses(_in_force(site, alert))


def recipients(site, key):
    return to(site, find(site, key))


def otherwise(site, alert):
    """Who gets it with nobody chosen: ``(in words, addresses)``."""
    for who, raw in list(_choices(site, alert))[1:]:
        if found := addresses(raw):
            return who, found
    return "", []


# ———— From a form ————


def _sift(values, known):
    """The tokens of ``values`` that are an address or in ``known``. What is
    neither is left out, and the person is told."""
    kept = {}
    for token in (token for value in values for token in _tokens(value)):
        if token in known or ADDRESS.fullmatch(token):
            kept.setdefault(token.lower(), token)
        else:
            flash(f"“{token}” isn't an email address, so it was left out.", "warning")
    return ",".join(kept.values())


def read(form, name):
    """The recipients text of the fields that _recipients.html draws."""
    return _sift(form.getlist(name), {ADMINS, *map(group_token, groups())})


def read_addresses(text):
    """Addresses typed one to a line, or with commas between them."""
    return _sift([text.replace("\n", ",")], ())


def forget(site, group):
    """Take a group that is being deleted out of every alert."""
    for alert in every(site):
        tokens = _tokens(alert.chosen(site)) if alert.field else []
        if group_token(group) in tokens:
            alert.choose(site, ",".join(t for t in tokens if t != group_token(group)))


# ———— For the screens ————


def groups():
    return AlertGroup.query.order_by(AlertGroup.name).all()


def preview(alert, site, choices=None):
    """What a screen shows of an alert (_recipients.html). ``choices`` are the
    groups, for a caller that has them."""
    choices = groups() if choices is None else choices
    tokens = _tokens(alert.chosen(site) or alert.last) if alert.field else []
    who, fallback = otherwise(site, alert)
    return {
        "alert": alert,
        "groups": [
            {"token": token, "name": name, "picked": token in tokens}
            for token, name in [(ADMINS, "Admins"), *((group_token(g), g.name) for g in choices)]
        ],
        "others": ", ".join(t for t in tokens if ADDRESS.fullmatch(t)),
        "who": who,
        "fallback": fallback,
        "is_on": alert.is_on(site),
        "goes_to": _tokens(_in_force(site, alert)),
    }
