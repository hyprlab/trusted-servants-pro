"""Display strings for an event's date and time.

Every page that shows when an event runs takes its text from
``event_when`` so an event spanning several days reads as a range
("Friday, February 12 – Sunday, February 14, 2027") everywhere, instead
of the start date with an end time that looks like the same day.

An event that only runs past midnight (a 9 PM to 1 AM dance) is still a
single-day event: it ends the next calendar day but lasts under
``OVERNIGHT``, so it keeps the one-date, time-range form.
"""
from datetime import timedelta

OVERNIGHT = timedelta(hours=12)


def _time(d):
    return d.strftime("%-I:%M %p")


class EventWhen:
    """Formatted pieces for one event. ``start`` is required; ``end``
    may be None."""

    def __init__(self, start, end=None):
        self.start = start
        self.end = end if end and end > start else None
        e = self.end
        self.multi_day = bool(
            e and e.date() > start.date() and e - start >= OVERNIGHT)

    # Long date line: "Friday, February 12, 2027", or for several days
    # "Friday, February 12 – Sunday, February 14, 2027" (both years
    # when they differ).
    @property
    def date_long(self):
        s, e = self.start, self.end
        if not self.multi_day:
            return s.strftime("%A, %B %-d, %Y")
        if s.year == e.year:
            return "{} – {}".format(s.strftime("%A, %B %-d"),
                                    e.strftime("%A, %B %-d, %Y"))
        return "{} – {}".format(s.strftime("%A, %B %-d, %Y"),
                                e.strftime("%A, %B %-d, %Y"))

    # Time line under a long date: "4:00 PM – 6:00 PM", or for several
    # days "Friday 4:00 PM – Sunday 12:00 PM".
    @property
    def time(self):
        s, e = self.start, self.end
        if not e:
            return _time(s)
        if not self.multi_day:
            return "{} – {}".format(_time(s), _time(e))
        return "{} {} – {} {}".format(s.strftime("%A"), _time(s),
                                      e.strftime("%A"), _time(e))

    # Medium date line: "Friday, Feb 12", or "Fri, Feb 12 – Sun, Feb 14".
    @property
    def date_medium(self):
        s, e = self.start, self.end
        if not self.multi_day:
            return s.strftime("%A, %b %-d")
        return "{} – {}".format(s.strftime("%a, %b %-d"),
                                e.strftime("%a, %b %-d"))

    # One-line form for list cards: "Friday, Feb 12 · 4:00 PM – 6:00 PM",
    # or "Fri, Feb 12, 4:00 PM – Sun, Feb 14, 12:00 PM".
    @property
    def short(self):
        s, e = self.start, self.end
        if not self.multi_day:
            return "{} · {}".format(s.strftime("%A, %b %-d"), self.time)
        return "{}, {} – {}, {}".format(s.strftime("%a, %b %-d"), _time(s),
                                        e.strftime("%a, %b %-d"), _time(e))

    # Like ``short`` but for places that already show the start date in a
    # date block: "Friday · 4:00 PM – 6:00 PM", or the full range.
    @property
    def short_dow(self):
        if not self.multi_day:
            return "{} · {}".format(self.start.strftime("%A"), self.time)
        return self.short

    # Admin list form with the year: "Feb 12, 2027 · 4:00 PM – 6:00 PM",
    # or "Feb 12, 2027, 4:00 PM – Feb 14, 2027, 12:00 PM".
    @property
    def admin(self):
        s, e = self.start, self.end
        if not self.multi_day:
            return "{} · {}".format(s.strftime("%b %-d, %Y"), self.time)
        return "{}, {} – {}, {}".format(s.strftime("%b %-d, %Y"), _time(s),
                                        e.strftime("%b %-d, %Y"), _time(e))


def event_when(start, end=None):
    """Jinja global: ``event_when(ev.event_starts_at, ev.event_ends_at)``.
    Returns None when there is no start, so templates keep their
    ``{% if %}`` guard on the start date."""
    if not start:
        return None
    return EventWhen(start, end)
