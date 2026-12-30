# SPDX-License-Identifier: AGPL-3.0-or-later
"""When a weekly meeting is on, in minutes: from when its room opens to its
end, also across midnight and from Sunday into Monday."""

DAY = 24 * 60
WEEK = 7 * DAY
LONGEST_WAIT = 3 * 60  # a room opens at most this long before midnight for a meeting after it


def to_minutes(text):
    """ "HH:MM" as minutes since midnight, or None."""
    try:
        hours, minutes = (text or "").split(":", 1)
        return int(hours) * 60 + int(minutes)
    except ValueError:
        return None


def opens_and_ends(schedule):
    """When a schedule's room opens and the meeting ends, in minutes since
    midnight of its own day, or None without a start time. A meeting that
    starts soon after midnight can open the evening before: below 0."""
    start = to_minutes(schedule.start_time)
    if start is None:
        return None
    opens = to_minutes(schedule.opens_time)
    if opens is None:
        opens = start
    elif start < opens - DAY + LONGEST_WAIT:
        opens -= DAY
    return opens, start + int(schedule.duration_minutes or 60)


def overlap(a, b):
    """Whether two times, each (day of the week, from, to), share a minute.
    The week goes round, so a Sunday night can run into a Monday."""
    (a0, a1), (b0, b1) = ((day * DAY + start, day * DAY + end) for day, start, end in (a, b))
    return any(a0 < b1 + turn and b0 + turn < a1 for turn in (-WEEK, 0, WEEK))
