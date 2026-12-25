# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which marathons a visitor asked for. The filters live in the address, so
every view of the site can be linked, bookmarked and shared."""

from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from urllib.parse import urlencode

from sqlalchemy import func, or_
from sqlalchemy.orm import contains_eager, joinedload

from ..models import Marathon, MarathonAccount, MarathonMeeting, MarathonProgram, db
from . import times
from .vocab import OCCASION_NAMES

WHEN = [
    ("upcoming", "Upcoming"),
    ("live", "Happening now"),
    ("today", "Today"),
    ("day", "Next 24 hours"),
    ("week", "Next 7 days"),
    ("month", "Next 30 days"),
    ("past", "Past"),
    ("dates", "Choose dates"),
]
FORMATS = ("online", "in_person", "hybrid")
HOURS = [(str(h), f"{h % 12 or 12} {'AM' if h < 12 else 'PM'}") for h in range(24)]
EARLIEST, LATEST = datetime(2000, 1, 1), datetime(2100, 1, 1)


@dataclass(frozen=True)
class Filters:
    q: str = ""
    types: tuple = ()
    format: str = ""
    when: str = "upcoming"
    start: date | None = None
    end: date | None = None
    hour: str = ""
    occasion: str = ""
    region: str = ""
    language: str = ""
    group: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def params(self):
        """The filters that differ from "everything upcoming", for a link."""
        out = [
            (k, getattr(self, k)) for k in ("q", "format", "hour", "occasion", "region", "language", "group")
        ]
        out = [(k, v) for k, v in out if v]
        out += [("type", t) for t in self.types]
        if self.start:
            out.append(("from", self.start.isoformat()))
        if self.end:
            out.append(("to", self.end.isoformat()))
        if self.when != "upcoming" and not (self.start or self.end):
            out.append(("when", self.when))
        return out

    @property
    def count(self):
        """How many filters are on, the search aside."""
        dates = 1 if (self.start or self.end) else 0
        return (
            len([p for p in self.params if p[0] not in ("q", "from", "to") and p != ("when", "dates")])
            + dates
        )

    def applied(self, programs, dated=True):
        """The filters chosen beside the search and the format, each with the
        query that takes it off: ``[{key, label, url}]``."""
        codes = {p.slug: p.code for p in programs}
        out = [(f"type-{t}", codes.get(t, t), {"type": t}) for t in self.types]
        if dated and self.dates_label:
            out.append(("when", self.dates_label, {"when": "upcoming", "start": None, "end": None}))
        out.append(("hour", self.hour_label, {"hour": ""}))
        out.append(("occasion", OCCASION_NAMES.get(self.occasion), {"occasion": ""}))
        out += [(name, getattr(self, name), {name: ""}) for name in ("region", "language")]
        if self.group:
            account = MarathonAccount.query.filter_by(slug=self.group).first()
            out.append(("group", account.group_name if account else self.group, {"group": ""}))
        return [
            {"key": key, "label": label, "url": self.query(**without)} for key, label, without in out if label
        ]

    @property
    def dates_label(self):
        """The days asked for, or "" for everything upcoming."""
        first, last = (d.strftime("%b %-d, %Y") if d else "" for d in (self.start, self.end))
        if first and last:
            return first if first == last else f"{first} to {last}"
        if first or last:
            return f"From {first}" if first else f"Until {last}"
        return "" if self.when in ("upcoming", "dates") else dict(WHEN)[self.when]

    @property
    def hour_label(self):
        return dict(HOURS).get(self.hour, "")

    @property
    def is_past(self):
        return self.when == "past" and not (self.start or self.end)

    @property
    def cleared(self):
        """The query with every filter off and the search kept."""
        return Filters(q=self.q, extra=self.extra).query()

    def query(self, **changes):
        """The query string with some filters changed (``type`` toggles)."""
        toggled = changes.pop("type", None)
        new = replace(self, **{k: v for k, v in changes.items() if k in self.__dataclass_fields__})
        if toggled:
            kept = tuple(t for t in new.types if t != toggled)
            new = replace(new, types=kept if toggled in new.types else (*new.types, toggled))
        return urlencode(new.params + list(new.extra.items()))


def parse_date(raw):
    try:
        return date.fromisoformat((raw or "").strip()[:10])
    except ValueError:
        return None


def from_args(args, extra=None):
    """Filters from a request's arguments; anything unknown is ignored."""
    when = args.get("when", "")
    fmt = args.get("format", "")
    occasion, hour = args.get("occasion", ""), args.get("hour", "")
    start, end = parse_date(args.get("from")), parse_date(args.get("to"))
    if "when" in args and when != "dates":
        start = end = None
    elif start or end:
        when = "dates"
    return Filters(
        q=" ".join(args.get("q", "").split())[:120],
        types=tuple(dict.fromkeys(t[:60] for t in args.getlist("type") if t))[:30],
        format=fmt if fmt in FORMATS else "",
        when=when if when in dict(WHEN) else "upcoming",
        start=start,
        end=end,
        hour=hour if hour in dict(HOURS) else "",
        occasion=occasion if occasion in OCCASION_NAMES else "",
        region=args.get("region", "").strip()[:160],
        language=args.get("language", "").strip()[:60],
        group=args.get("group", "").strip()[:120],
        extra=extra or {},
    )


def _open():
    """Every marathon a visitor may open (Marathon.is_public as SQL)."""
    return Marathon.query.join(MarathonAccount).filter(
        Marathon.status.in_(("published", "canceled")),
        Marathon.is_hidden.is_(False),
        MarathonAccount.status == "approved",
    )


def public():
    """The same, with what a card shows loaded in one go."""
    return _open().options(joinedload(Marathon.account), joinedload(Marathon.program))


def _search(query, text):
    """Every word must appear somewhere: the marathon, who holds it, its
    fellowship, or one of its meetings."""
    for word in text.split()[:8]:
        like = "%" + word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"

        def has(*cols, like=like):
            return or_(*[c.ilike(like, escape="\\") for c in cols])

        meetings = db.session.query(MarathonMeeting.marathon_id).filter(
            has(MarathonMeeting.title, MarathonMeeting.speaker, MarathonMeeting.kind, MarathonMeeting.host)
        )
        types = db.session.query(MarathonProgram.id).filter(has(MarathonProgram.code, MarathonProgram.name))
        query = query.filter(
            or_(
                has(Marathon.title, Marathon.summary, Marathon.description, Marathon.occasion),
                has(Marathon.venue_name, Marathon.address, Marathon.region, MarathonAccount.group_name),
                Marathon.id.in_(meetings),
                Marathon.program_id.in_(types),
            )
        )
    return query


def scoped(query, f):
    """Every filter but the dates."""
    if f.q:
        query = _search(query, f.q)
    if f.types:
        ids = db.session.query(MarathonProgram.id).filter(MarathonProgram.slug.in_(f.types))
        query = query.filter(Marathon.program_id.in_(ids))
    if f.format:
        query = query.filter(Marathon.format.in_({f.format, "hybrid"}))
    if f.occasion:
        query = query.filter(Marathon.occasion == f.occasion)
    if f.region:
        query = query.filter(func.lower(Marathon.region) == f.region.lower())
    if f.language:
        query = query.filter(func.lower(Marathon.language) == f.language.lower())
    if f.group:
        query = query.filter(MarathonAccount.slug == f.group)
    return query


def overlapping(query, start, end):
    """Marathons on at any point between two naive UTC times."""
    return query.filter(Marathon.starts_at < end, Marathon.ends_at > start)


def window(f, visitor):
    """The naive UTC start and end of the time asked about; None where it is
    open."""
    now = times.utcnow()
    if f.start or f.end:
        first = f.start or EARLIEST.date()
        last = max(f.end or LATEST.date(), first)
        return times.day_bounds(first, visitor)[0], times.day_bounds(last, visitor)[1]
    if f.when == "past":
        return None, now
    if f.when == "day":
        return now, now + timedelta(hours=24)
    if f.when in ("today", "week", "month"):
        days = {"today": 0, "week": 6, "month": 29}[f.when]
        today = times.to_local(now, visitor).date()
        return now, times.day_bounds(today + timedelta(days=days), visitor)[1]
    return now, None


def dated(query, f, visitor):
    """The marathons on in that time; past ones are over altogether."""
    start, end = window(f, visitor)
    if f.is_past:
        return query.filter(Marathon.ends_at <= end)
    if f.when == "live":
        return query.filter(Marathon.starts_at <= start, Marathon.ends_at > start)
    return overlapping(query, start, end or LATEST)


def find(f, visitor, *, limit=None, offset=0):
    """``(marathons, how many there are in all)`` for the filters, soonest
    first; past ones newest first."""
    query = dated(scoped(public(), f), f, visitor)
    total = query.order_by(None).count()
    order = Marathon.starts_at.desc() if f.is_past else Marathon.starts_at
    query = query.order_by(order, Marathon.id)
    if limit:
        query = query.limit(limit).offset(offset)
    return query.all(), total


def programs(active_only=True):
    query = MarathonProgram.query
    if active_only:
        query = query.filter_by(is_active=True)
    return query.order_by(MarathonProgram.position, MarathonProgram.code).all()


def listed_programs():
    """The types visitors see: those with a marathon on the website."""
    used = {pid for (pid,) in _open().with_entities(Marathon.program_id).distinct()}
    return [p for p in programs() if p.id in used]


def groups(f):
    """The approved groups of the types, with every word of the search in
    their name, place or fellowship."""
    query = MarathonAccount.query.filter_by(status="approved").outerjoin(MarathonAccount.program)
    query = query.options(contains_eager(MarathonAccount.program))
    if f.types:
        query = query.filter(MarathonProgram.slug.in_(f.types))
    for word in f.q.split()[:8]:
        columns = (
            MarathonAccount.group_name,
            MarathonAccount.region,
            MarathonProgram.code,
            MarathonProgram.name,
        )
        query = query.filter(or_(*[c.icontains(word, autoescape=True) for c in columns]))
    return query.order_by(func.lower(MarathonAccount.group_name)).all()


def group_programs():
    """The types that approved groups are of."""
    used = db.session.query(MarathonAccount.program_id).filter_by(status="approved")
    return [p for p in programs() if p.id in {pid for (pid,) in used}]


def upcoming_counts():
    """``{program id: how many marathons are live or coming up}``."""
    rows = (
        _open()
        .filter(Marathon.ends_at > times.utcnow())
        .with_entities(Marathon.program_id, func.count(Marathon.id))
        .group_by(Marathon.program_id)
    )
    return dict(rows.all())


def distinct_values(column):
    """The regions or languages in use, for the filter lists."""
    rows = _open().with_entities(column).filter(column.isnot(None), column != "").distinct().order_by(column)
    seen = {}
    for (value,) in rows:
        seen.setdefault(value.lower(), value)
    return list(seen.values())


def meeting_counts(marathons):
    """``{marathon id: how many meetings}`` in one query."""
    ids = [m.id for m in marathons]
    rows = (
        db.session.query(MarathonMeeting.marathon_id, func.count(MarathonMeeting.id))
        .filter(MarathonMeeting.marathon_id.in_(ids))
        .group_by(MarathonMeeting.marathon_id)
    )
    return dict(rows.all()) if ids else {}


def meetings_between(marathons, start, end):
    """``{marathon id: [meeting, ...]}`` for those that touch the window."""
    out = {m.id: [] for m in marathons}
    if not out:
        return out
    rows = MarathonMeeting.query.filter(
        MarathonMeeting.marathon_id.in_(out), MarathonMeeting.starts_at < end, MarathonMeeting.ends_at > start
    ).order_by(MarathonMeeting.starts_at, MarathonMeeting.id)
    for row in rows:
        out[row.marathon_id].append(row)
    return out


def now_and_next(marathons):
    """``{marathon id: (the meeting on now or None, the next one or None)}``."""
    now = times.utcnow()
    out = {}
    for mid, rows in meetings_between(marathons, now, now + timedelta(days=400)).items():
        current = next((r for r in rows if r.starts_at <= now), None)
        out[mid] = (current, next((r for r in rows if r.starts_at > now), None))
    return out
