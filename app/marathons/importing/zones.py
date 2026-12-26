# SPDX-License-Identifier: AGPL-3.0-or-later
"""The time zone a list is in, which needn't be the marathon's."""

import re

from .. import times

# By the short name a list gives, daylight time or not.
ZONES = {
    "A": "America/Halifax",
    "E": "America/New_York",
    "C": "America/Chicago",
    "M": "America/Denver",
    "P": "America/Los_Angeles",
    "AK": "America/Anchorage",
    "H": "Pacific/Honolulu",
    "GMT": "UTC",
}
_SHORT = r"(?-i:[ECMPA][SD]?T|AK[SD]?T|HS?T|GMT|UTC)\b|eastern|central|mountain|pacific|atlantic"
_ALL_TIMES = re.compile(rf"\b(?:all|listed|shown)\b[^\n]{{0,30}}\btimes?\b[^\n]{{0,30}}?\b({_SHORT})", re.I)
_IN_NAME = re.compile(rf"\b({_SHORT})", re.I)


def key(name):
    """ "EST", "ET" and "Eastern" are all "E"."""
    name = name.upper()
    if name.startswith(("GMT", "UTC")):
        return "GMT"
    return "AK" if name.startswith("AK") else name[:1]


def of_text(text):
    """The zone of "All times are Pacific", or ""."""
    m = _ALL_TIMES.search(text)
    return key(m[1]) if m else ""


def of_name(name):
    """The zone of a column called "Start (PT)", or ""."""
    m = _IN_NAME.search(name)
    return key(m[1]) if m else ""


def like(tz_name, start):
    """The zone whose clocks read the same as ``tz_name``'s at ``start``."""
    utc = times.to_utc(start, tz_name)
    return next(
        (k for k, name in ZONES.items() if times.to_local(utc, name).replace(tzinfo=None) == start), ""
    )


def carry(at, zone, tz_name):
    """A naive time in ``zone`` on the marathon's clock."""
    return times.to_local(times.to_utc(at, ZONES[zone]), tz_name).replace(tzinfo=None)
