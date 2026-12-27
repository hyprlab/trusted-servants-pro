# SPDX-License-Identifier: AGPL-3.0-or-later
"""The donations section of the Marathon website: what the site costs in a
year, what has been given towards it, the link to the service that takes the
donations, and where the money goes once the costs are covered.

TS Pro takes no payments and asks no service for its numbers: an admin adds
what came in. Amounts are kept in cents."""

import json
import re
from datetime import date
from decimal import Decimal, InvalidOperation

from ..models.marathons import load_settings
from . import links, settings, times

# (code, name, sign, whether the sign goes after the amount)
CURRENCIES = (
    ("USD", "US dollar", "$", False),
    ("CAD", "Canadian dollar", "CA$", False),
    ("AUD", "Australian dollar", "A$", False),
    ("NZD", "New Zealand dollar", "NZ$", False),
    ("GBP", "British pound", "£", False),
    ("EUR", "Euro", "€", False),
    ("CHF", "Swiss franc", "CHF\u00a0", False),
    ("SEK", "Swedish krona", "\u00a0kr", True),
    ("NOK", "Norwegian krone", "\u00a0kr", True),
    ("DKK", "Danish krone", "\u00a0kr", True),
    ("PLN", "Polish zloty", "\u00a0zł", True),
    ("CZK", "Czech koruna", "\u00a0Kč", True),
    ("ILS", "Israeli shekel", "₪", False),
    ("INR", "Indian rupee", "₹", False),
    ("JPY", "Japanese yen", "¥", False),
    ("SGD", "Singapore dollar", "S$", False),
    ("HKD", "Hong Kong dollar", "HK$", False),
    ("ZAR", "South African rand", "R", False),
    ("BRL", "Brazilian real", "R$", False),
    ("MXN", "Mexican peso", "MX$", False),
)
SIGNS = {code: (sign, after) for code, _name, sign, after in CURRENCIES}
MONTHS = [date(2000, m, 1).strftime("%B") for m in range(1, 13)]
DEFAULTS = {
    "on": False,
    "title": "Help keep this site running",
    "text": "This site is free to use for every fellowship. Donations cover what it costs to keep it online.",
    "url": "",
    "button": "Chip in",
    "currency": "USD",
    "year_from": 1,
    "costs": [
        {"name": "Hosting", "amount": 0, "per": "month"},
        {"name": "Email server", "amount": 0, "per": "month"},
        {"name": "Domain name", "amount": 0, "per": "year"},
    ],
    "received": [],
    "extra_title": "Proceeds donated over cost get sent to the following organizations:",
    "extra_text": "",
    "extra_to": [],
}
TEXT = {"title": 120, "text": 600, "button": 40, "extra_title": 120, "extra_text": 800}
MOST = {"costs": 20, "received": 400, "extra_to": 6}
RING = 24  # ticks


def get(site):
    """The settings, over the defaults."""
    stored = settings.get(site)["donations"]
    return {k: stored.get(k, v) for k, v in DEFAULTS.items()}


# ———— Money ————


def cents(typed):
    """An amount as it was typed ("$1,200", "12.50", "12,50") in cents."""
    text = re.sub(r"[^\d.,]", "", str(typed or ""))
    if re.search(r",\d{1,2}$", text):
        text = text.replace(".", "").replace(",", ".")
    try:
        amount = int((Decimal(text.replace(",", "") or "0") * 100).to_integral_value())
    except InvalidOperation:
        return 0
    return max(0, min(amount, 10**10))


def plain(amount):
    """An amount in a field to type in: "12.50", or "" for none."""
    return "" if not amount else f"{amount / 100:.2f}".removesuffix(".00")


def money(amount, currency):
    sign, after = SIGNS.get(currency, SIGNS["USD"])
    text = f"{amount / 100:,.0f}" if amount % 100 == 0 else f"{amount / 100:,.2f}"
    return text + sign if after else sign + text


# ———— The year ————


def _day(text):
    try:
        return date.fromisoformat(str(text or ""))
    except ValueError:
        return None


def year(first_month, today):
    """The first day of the year donations are counted in, the first of the
    next, and what to call it."""
    began = date(today.year - (today.month < first_month), first_month, 1)
    ends = date(began.year + 1, first_month, 1)
    if first_month == 1:
        return began, ends, str(began.year)
    last = MONTHS[first_month - 2]
    return began, ends, f"{MONTHS[first_month - 1]} {began.year} to {last} {ends.year}"


def yearly(cost):
    return cost["amount"] * (12 if cost["per"] == "month" else 1)


# ———— What the section shows ————


def _progress(raised, goal):
    share = min(1, raised / goal) if goal else 0
    at = RING + 2 if share == 1 else max(1.4, int(share * RING)) if raised else 0
    return {"share": round(share * 100), "at": at, "met": bool(goal) and raised >= goal}


def _costs(d):
    rows = []
    for cost in d["costs"]:
        if cost["amount"]:
            monthly = f"{money(cost['amount'], d['currency'])} a month" if cost["per"] == "month" else ""
            rows.append(
                {"name": cost["name"], "monthly": monthly, "year": money(yearly(cost), d["currency"])}
            )
    return rows


def summary(site):
    """Everything the section says, or None while it is off. Without a link it
    has no button, and without costs no goal."""
    d = get(site)
    goal = sum(yearly(c) for c in d["costs"])
    if not d["on"]:
        return None
    today = times.to_local(times.utcnow(), settings.default_zone(site)).date()
    began, ends, called = year(d["year_from"], today)
    given = [(day, r["amount"]) for r in d["received"] if (day := _day(r["on"])) and began <= day < ends]
    raised = sum(amount for _day_, amount in given)
    latest = max((day for day, _amount in given), default=None)
    say = lambda amount: money(amount, d["currency"])  # noqa: E731
    return {
        **d,
        "costs": _costs(d),
        "goal": say(goal) if goal else "",
        "raised": say(raised),
        "left": say(max(0, goal - raised)),
        "over": say(raised - goal) if raised > goal else "",
        "year": called,
        "latest": f"{latest:%B} {latest.day}" if latest else "",
        **_progress(raised, goal),
    }


# ———— The Donations screen ————


def _rows(form, name, *fields):
    """The rows of a list on the form, each a dict of its fields."""
    columns = [form.getlist(f"{name}_{field}") for field in fields]
    rows = [dict(zip(fields, (v.strip() for v in row), strict=True)) for row in zip(*columns, strict=False)]
    return rows[: MOST[name]]


def _month(form):
    typed = form.get("year_from", "")
    return int(typed) if typed.isdigit() and 1 <= int(typed) <= 12 else 1


def from_form(form):
    """The settings on the form, with web addresses finished ("https://")."""
    values = {k: form.get(k, "").replace("\r\n", "\n").strip()[:size] for k, size in TEXT.items()}
    costs = [r for r in _rows(form, "costs", "name", "amount", "per") if r["name"]]
    received = [
        r for r in _rows(form, "received", "on", "amount", "note") if _day(r["on"]) and cents(r["amount"])
    ]
    extra_to = [r for r in _rows(form, "extra_to", "name", "url") if r["name"]]
    return {
        **values,
        "on": form.get("on") == "1",
        "url": links.tidy(form.get("url")) or "",
        "button": values["button"] or DEFAULTS["button"],
        "currency": form.get("currency") if form.get("currency") in SIGNS else "USD",
        "year_from": _month(form),
        "costs": [
            {
                "name": r["name"][:80],
                "amount": cents(r["amount"]),
                "per": "month" if r["per"] == "month" else "year",
            }
            for r in costs
        ],
        "received": sorted(
            ({"on": r["on"], "amount": cents(r["amount"]), "note": r["note"][:120]} for r in received),
            key=lambda r: r["on"],
            reverse=True,
        ),
        "extra_to": [{"name": r["name"][:120], "url": links.tidy(r["url"]) or ""} for r in extra_to],
    }


def unfinished(form):
    """The web addresses on the form that can't be one."""
    typed = [form.get("url", ""), *form.getlist("extra_to_url")]
    return [address.strip() for address in typed if links.tidy(address) is None]


def save(site, form):
    stored = load_settings(site.marathon_settings_json)
    stored["donations"] = from_form(form)
    site.marathon_settings_json = json.dumps(stored)
