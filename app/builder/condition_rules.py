# SPDX-License-Identifier: AGPL-3.0-or-later
"""The display conditions TS Pro can check, in Breakdance's shape.

A rule is ``{"ruleSlug", "operand", "value"}`` (plus ``"name"`` for a URL
parameter or a cookie). These are Hyprweb's rules that need nothing but the
request and the clock: who is signed in, the browser, the date and time.
Times are the site's own (Settings > Timezone).
"""

from __future__ import annotations

import re
from datetime import datetime

from flask import has_request_context, request

IS, IS_NOT = "is", "is not"
ONE_OF, NONE_OF = "is one of", "is none of"
BEFORE, AFTER = "is before", "is after"
CONTAINS, NOT_CONTAIN = "contains", "does not contain"
EMPTY, NOT_EMPTY = "is empty", "is not empty"

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
BROWSERS = [
    ("Google Chrome", "Chrome"),
    ("Mozilla Firefox", "Firefox"),
    ("Safari", "Safari"),
    ("Microsoft Edge", "Edge"),
    ("Samsung Browser", "SamsungBrowser"),
    ("Opera", "Opera"),
]
SYSTEMS = [
    ("Windows", "Windows"),
    ("Mac OS", "OS X"),
    ("Linux", "Linux"),
    ("iOS (iPhone)", "iOS"),
    ("Android", "Android"),
    ("Chrome OS", "Chrome OS"),
]
ROLES = [("Admin", "admin"), ("Editor", "editor"), ("Viewer", "viewer")]


def _vals(label, items):
    return [{"label": label, "items": [{"text": t, "value": v} for t, v in items]}]


def catalog() -> list[dict]:
    text_ops = [IS, IS_NOT, CONTAINS, NOT_CONTAIN, EMPTY, NOT_EMPTY]
    return [
        {
            "slug": "user-logged-in-status",
            "label": "User Logged In Status",
            "category": "User",
            "operands": [IS],
            "valueInputType": "dropdown",
            "values": _vals("Status", [("logged in", "logged in"), ("logged out", "logged out")]),
        },
        {
            "slug": "user-role",
            "label": "User Role",
            "category": "User",
            "operands": [ONE_OF, NONE_OF],
            "values": _vals("Roles", ROLES),
        },
        {
            "slug": "url-parameter",
            "label": "URL Parameter",
            "category": "Other",
            "operands": text_ops,
            "named": "Parameter",
        },
        {
            "slug": "cookie",
            "label": "Cookie",
            "category": "Other",
            "operands": text_ops,
            "named": "Cookie Name",
        },
        {
            "slug": "browser-name",
            "label": "Browser",
            "category": "Other",
            "operands": [ONE_OF, NONE_OF],
            "values": _vals("Browser", BROWSERS),
        },
        {
            "slug": "operating-system-name",
            "label": "Operating System",
            "category": "Other",
            "operands": [ONE_OF, NONE_OF],
            "values": _vals("Operating System / Device", SYSTEMS),
        },
        {
            "slug": "day-of-week",
            "label": "Day Of Week",
            "category": "Date & Time",
            "operands": [ONE_OF, NONE_OF],
            "values": _vals("Day", [(d, d) for d in DAYS]),
        },
        {
            "slug": "current-time",
            "label": "Current Time",
            "category": "Date & Time",
            "operands": [BEFORE, AFTER],
            "valueInputType": "timepicker",
        },
        {
            "slug": "current-date",
            "label": "Current Date",
            "category": "Date & Time",
            "operands": [BEFORE, AFTER, IS, IS_NOT],
            "valueInputType": "datepicker",
        },
        {
            "slug": "current-month",
            "label": "Current Month",
            "category": "Date & Time",
            "operands": [ONE_OF, NONE_OF],
            "allowMultiselect": True,
            "values": _vals("Month", [(m, str(i + 1)) for i, m in enumerate(MONTHS)]),
        },
        {
            "slug": "referer_url",
            "label": "Referrer URL",
            "category": "Referrer",
            "operands": [IS, IS_NOT, CONTAINS, NOT_CONTAIN],
        },
    ]


# ———— Values ————


def _clean(v):
    if isinstance(v, list):
        return [
            x if isinstance(x, str) else str(x.get("value", "")) if isinstance(x, dict) else str(x) for x in v
        ]
    if isinstance(v, dict) and "value" in v:
        return v["value"]
    return v


def _as_list(v) -> list[str]:
    v = _clean(v)
    if v is None or v == "":
        return []
    return [str(x) for x in v] if isinstance(v, list) else [str(v)]


def _in(operand, found):
    if operand in (IS, ONE_OF):
        return found
    if operand in (IS_NOT, NONE_OF):
        return not found
    return False


def _text(operand, got, want):
    return {
        IS: got == want,
        IS_NOT: got != want,
        CONTAINS: want in got,
        NOT_CONTAIN: want not in got,
        EMPTY: got == "",
        NOT_EMPTY: got != "",
    }.get(operand, False)


def _now() -> datetime:
    from ..models import SiteSetting
    from ..timezone import now_local_naive

    return now_local_naive(SiteSetting.query.first())


def _date(v):
    s = str(v or "").strip()
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", ""))
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d %H:%M", "%m/%d/%Y", "%d.%m.%Y", "%B %d, %Y"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def _ua() -> str:
    return request.headers.get("User-Agent", "") if has_request_context() else ""


def browser_name(ua: str) -> str:
    for needle, name in (
        ("Edg", "Edge"),
        ("OPR/", "Opera"),
        ("SamsungBrowser", "SamsungBrowser"),
        ("Firefox/", "Firefox"),
        ("FxiOS/", "Firefox"),
        ("Chrome/", "Chrome"),
        ("CriOS/", "Chrome"),
        ("Safari/", "Safari"),
    ):
        if needle in ua:
            return name
    return ""


def os_name(ua: str) -> str:
    if re.search(r"iPhone|iPad|iPod", ua):
        return "iOS"
    for needle, name in (
        ("Android", "Android"),
        ("CrOS", "Chrome OS"),
        ("Windows", "Windows"),
        ("Macintosh", "OS X"),
        ("Linux", "Linux"),
    ):
        if needle in ua:
            return name
    return ""


# ———— Rules ————


def _signed_in():
    from flask_login import current_user

    return bool(has_request_context() and current_user.is_authenticated)


def _logged_in(op, value, rule):
    v = str(_clean(value))
    return _signed_in() if v == "logged in" else (not _signed_in()) if v == "logged out" else False


def _role(op, value, rule):
    from flask_login import current_user

    role = getattr(current_user, "role", None) if _signed_in() else None
    return _in(op, role in _as_list(value))


def _named(source):
    def fn(op, value, rule):
        name = str(rule.get("name") or "").strip()
        if not (has_request_context() and name):
            return False
        got = (request.args if source == "args" else request.cookies).get(name) or ""
        return _text(op, got, str(_clean(value) or ""))

    return fn


def _time(op, value, rule):
    m = re.match(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([ap]m)?$", str(_clean(value) or "").strip(), re.I)
    if not m:
        return False
    hour = int(m.group(1))
    if m.group(4):
        hour = hour % 12 + (12 if m.group(4).lower() == "pm" else 0)
    now = _now()
    at = now.replace(hour=hour % 24, minute=int(m.group(2)), second=int(m.group(3) or 0), microsecond=0)
    return now <= at if op == BEFORE else now >= at if op == AFTER else False


def _current_date(op, value, rule):
    now, v = _now(), _clean(value)
    if op in (BEFORE, AFTER):
        at = _date(v)
        return at is not None and (now < at if op == BEFORE else now > at)
    dates = [str(x).strip()[:10] for x in (v if isinstance(v, list) else [v]) if x]
    today = now.strftime("%Y-%m-%d")
    if len(dates) == 2:
        a, b = sorted(dates)
        inside = a <= today <= b
    else:
        inside = bool(dates) and today == dates[0]
    return _in(op, inside)


def _referrer(op, value, rule):
    ref = request.referrer or "" if has_request_context() else ""
    return bool(ref) and _text(op, ref, str(_clean(value) or ""))


RULES = {
    "user-logged-in-status": _logged_in,
    "user-role": _role,
    "url-parameter": _named("args"),
    "cookie": _named("cookies"),
    "browser-name": lambda op, v, r: bool(_as_list(v)) and _in(op, browser_name(_ua()) in _as_list(v)),
    "operating-system-name": lambda op, v, r: bool(_as_list(v)) and _in(op, os_name(_ua()) in _as_list(v)),
    "day-of-week": lambda op, v, r: _in(op, DAYS[_now().weekday()] in _as_list(v)),
    "current-time": _time,
    "current-date": _current_date,
    "current-month": lambda op, v, r: _in(op, str(_now().month) in _as_list(v)),
    "referer_url": _referrer,
}


def holds(rule) -> bool:
    if not isinstance(rule, dict):
        return False
    fn = RULES.get(rule.get("ruleSlug"))
    operand, value = rule.get("operand") or "", rule.get("value")
    if fn is None or (value in (None, "", []) and operand not in (EMPTY, NOT_EMPTY)):
        return False
    try:
        return bool(fn(operand, value, rule))
    except Exception:  # noqa: BLE001 - a broken rule hides the element, never errors the page
        return False
