# SPDX-License-Identifier: AGPL-3.0-or-later
"""Times. The database holds naive UTC; every page shows a named clock.

Online marathons are shown on the visitor's clock (the ``mx_tz`` cookie their
browser sets, static/marathons/js/head.js); one held only in person is always
shown on the clock of the place it is held."""

from datetime import UTC, datetime, time, timedelta
from functools import lru_cache
from urllib.parse import unquote
from zoneinfo import ZoneInfo

from flask import has_request_context, request

from . import settings

TZ_COOKIE = "mx_tz"
FOREVER = datetime(2100, 1, 1)  # when a marathon that is held every day ends

# Offered first in the time zone lists.
COMMON_ZONES = [
    ("America/New_York", "Eastern"),
    ("America/Chicago", "Central"),
    ("America/Denver", "Mountain"),
    ("America/Phoenix", "Arizona"),
    ("America/Los_Angeles", "Pacific"),
    ("America/Anchorage", "Alaska"),
    ("Pacific/Honolulu", "Hawaii"),
    ("America/Halifax", "Atlantic"),
    ("Europe/London", "London"),
    ("Europe/Paris", "Central Europe"),
    ("Australia/Sydney", "Sydney"),
]
_COMMON = dict(COMMON_ZONES)


@lru_cache(maxsize=256)
def _zone_or_none(name):
    try:
        return ZoneInfo(name)
    except (KeyError, ValueError, OSError):
        return None


def is_zone(name):
    return bool(name) and _zone_or_none(name) is not None


def zone(name):
    return _zone_or_none(name or "") or UTC


def utcnow():
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


def to_utc(local, tz_name):
    """A naive clock time in ``tz_name`` as naive UTC."""
    return local.replace(tzinfo=zone(tz_name)).astimezone(UTC).replace(tzinfo=None)


def to_local(utc, tz_name):
    """Naive UTC as an aware time on ``tz_name``'s clock."""
    return utc.replace(tzinfo=UTC).astimezone(zone(tz_name))


def day_bounds(day, tz_name):
    """The naive UTC start and end of a calendar day on a clock."""
    start = datetime.combine(day, time())
    return to_utc(start, tz_name), to_utc(start + timedelta(days=1), tz_name)


def visitor_zone(site):
    if has_request_context():
        name = unquote(request.cookies.get(TZ_COOKIE, ""))
        if is_zone(name):
            return name
    return settings.default_zone(site)


def display_zone(marathon, visitor):
    """The clock a marathon is shown on for a visitor in ``visitor``."""
    return marathon.timezone if marathon.format == "in_person" else visitor


def zone_label(tz_name, at=None):
    """A short name for a clock: "Eastern (EST)", "Tokyo (JST)"."""
    aware = to_local(at or utcnow(), tz_name)
    abbr = aware.strftime("%Z")
    name = _COMMON.get(tz_name) or tz_name.rsplit("/", 1)[-1].replace("_", " ")
    return name if not abbr or abbr == name or abbr[0] in "+-" else f"{name} ({abbr})"


def zone_name(tz_name):
    """The short name of one of the common zones: "Eastern"."""
    return _COMMON.get(tz_name, tz_name)


def zone_choices(current=""):
    """``[(value, label), ...]``: the common zones, then every other."""
    from ..timezone import available_timezone_names

    common = [(v, f"{label} time") for v, label in COMMON_ZONES]
    rest = [(n, n.replace("_", " ")) for n in available_timezone_names() if "/" in n and n not in _COMMON]
    if current and current not in _COMMON and current not in dict(rest) and is_zone(current):
        rest.insert(0, (current, current))
    return common, rest


# ———— Wording ————


def clock(aware):
    return aware.strftime("%-I:%M %p")


def short_clock(aware):
    return aware.strftime("%-I %p" if aware.minute == 0 else "%-I:%M %p")


def day_name(aware, today=None):
    """ "Today", "Tomorrow" or "Thu, Dec 24"."""
    day = aware.date() if isinstance(aware, datetime) else aware
    if today and day == today:
        return "Today"
    if today and day == today + timedelta(days=1):
        return "Tomorrow"
    return day.strftime("%a, %b %-d")


def date_range(start, end):
    """The days between two aware times: "Dec 24", "Dec 24 to 26, 2026"."""
    last = end - timedelta(minutes=1)
    if start.date() == last.date():
        return start.strftime("%a, %b %-d, %Y")
    if (start.year, start.month) == (last.year, last.month):
        return f"{start.strftime('%b %-d')} to {last.strftime('%-d, %Y')}"
    if start.year == last.year:
        return f"{start.strftime('%b %-d')} to {last.strftime('%b %-d, %Y')}"
    return f"{start.strftime('%b %-d, %Y')} to {last.strftime('%b %-d, %Y')}"


def about(delta):
    """A time still to go, roughly: "22 hr", "45 min"."""
    minutes = max(0, -(-int(delta.total_seconds()) // 60))
    return f"{minutes} min" if minutes < 90 else f"{int(minutes / 60 + 0.5)} hr"


def duration(delta):
    minutes = max(0, int(delta.total_seconds() // 60))
    hours, rest = divmod(minutes, 60)
    if not hours:
        return f"{rest} min"
    return f"{hours} hr" + (f" {rest} min" if rest else "")
