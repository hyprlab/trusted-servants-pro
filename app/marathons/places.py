# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where a group or a marathon is: a city, a postal code and a country, and
from those the state or province, the county and every name the place is
searched by. It all comes from places.db (scripts/build_places.py), on this
server: no outside service is asked.

Place data from GeoNames (https://www.geonames.org), CC BY 4.0."""

import os
import re
import sqlite3
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache

from ..models import db
from ..models.marathons import Marathon, MarathonAccount
from .fold import fold, postal

FILE = os.path.join(os.path.dirname(__file__), "places.db")
TYPED = ("country", "city", "postal_code")
KEPT = (*TYPED, "region", "place_terms")
# Countries whose addresses are written with the state's short name.
WITH_STATE = {"US", "CA", "AU"}
# The part of a full postal code that the file knows areas by.
AREAS = {
    **dict.fromkeys(("GB", "GG", "IM", "JE"), lambda c: c[:-3] if len(c) > 4 else c),
    **dict.fromkeys(("CA", "IE", "MT"), lambda c: c[:3]),
    **dict.fromkeys(("US", "PR", "VI", "GU", "AS", "MP"), lambda c: c[:5]),
}


def _ask(sql, *values):
    # Opened for one question at a time: threads can't share a connection,
    # and the file takes microseconds to open.
    db = sqlite3.connect(f"file:{FILE}?mode=ro&immutable=1", uri=True)
    try:
        return db.execute(sql, values).fetchall()
    finally:
        db.close()


@dataclass(frozen=True)
class Country:
    code: str
    name: str
    label: str  # what a postal code is called there, "" without any
    required: bool
    pattern: str
    example: str
    gap: int
    sign: str
    terms: str

    @property
    def called(self):
        """The label within a sentence."""
        return self.label.lower() if self.label in ("Postal code", "Postcode") else self.label

    def written(self, code):
        """A postal code the way it is written there."""
        if not self.sign or abs(self.gap) >= len(code):
            return code
        return code[: self.gap] + self.sign + code[self.gap :]

    def read(self, text):
        """What was typed as a postal code, or None when it can't be one."""
        code = postal(text)
        if self.pattern and self.pattern.startswith(r"\d"):
            code = re.sub(r"^[A-Z]{1,3}(?=\d)", "", code)  # "D-80331", "LV-1010"
        fits = re.fullmatch(self.pattern, code) if self.pattern else re.fullmatch(r"(?=.*\d).{2,12}", code)
        return code if fits else None


@lru_cache(maxsize=1)
def countries():
    """``{code: Country}`` by name."""
    found = [Country(*row) for row in _ask("SELECT * FROM country")]
    return {c.code: c for c in sorted(found, key=lambda c: fold(c.name))}


@lru_cache(maxsize=1)
def _zones():
    return dict(_ask("SELECT name, country FROM zone"))


def country_of(tz_name):
    """The country most people on a clock live in, to offer first."""
    return _zones().get(tz_name, "US" if (tz_name or "").startswith("US/") else "")


# ———— Finding a place ————


def _by_postal(country, code):
    """``(region id, county id)`` of a postal code. One the file doesn't have
    takes the region its neighbors agree on."""
    code = AREAS.get(country, lambda c: c)(code)
    starts = [code[:n] for n in range(len(code), 0, -1)]
    marks = ",".join("?" * len(starts))
    sql = f"SELECT region, county FROM postal WHERE country = ? AND prefix IN ({marks}) ORDER BY length(prefix) DESC"
    found = _ask(sql, country, *starts)
    if found:
        return found[0]
    for start in starts[1:]:
        near = _ask(
            "SELECT region FROM postal WHERE country = ? AND prefix > ? AND prefix < ?",
            country,
            start,
            start + "~",
        )
        if near:
            region, votes = Counter(r for (r,) in near).most_common(1)[0]
            return (region if votes > 0.8 * len(near) else None), None
    return None, None


def _city(country, region, name):
    """The largest city of a name: in the region, or anywhere without one."""
    sql = "SELECT region, county, terms FROM city WHERE country = ? AND terms LIKE ?"
    values = [country, f"%|{fold(name)}|%"]
    if region:
        sql, values = sql + " AND region = ?", [*values, region]
    found = _ask(sql + " ORDER BY people DESC LIMIT 1", *values)
    return found[0] if found else (None, None, "")


def _region(number):
    found = _ask("SELECT country, name, abbr, terms FROM region WHERE id = ?", number) if number else []
    return found[0] if found else ("", "", "", "")


def _county(number):
    return _ask("SELECT name FROM county WHERE id = ?", number)[0][0] if number else ""


def _join(*terms):
    """Lists of terms as one, each once."""
    each = dict.fromkeys(t for part in terms for t in part.split("|") if t)
    return f"|{'|'.join(each)}|" if each else ""


def _written(city, land, abbr):
    """ "Annapolis, MD", "Toronto, ON, Canada", "Munich, Germany"."""
    out = [city]
    if land.code in WITH_STATE and abbr:
        out.append(abbr)
    if land.code != "US" or not abbr:
        out.append(land.name)
    return city if len(out) == 2 and fold(land.name) == fold(city) else ", ".join(out)


def describe(country, city, code, state=None):
    """``(region, place_terms)``: how a place is written and the names it is
    searched by. ``state`` is its region's id, for one without a code."""
    land = countries().get(country)
    if land is None:
        return city, _join(fold(city))
    region, county = _by_postal(country, postal(code)) if code else (state, None)
    of_region = _region(region)
    # A postal code of Puerto Rico may come with the United States as country.
    at = countries().get(of_region[0], land)
    of_city = _city(at.code, region, city)
    if not region:
        of_region = _region(of_city[0])
    codes = f"{fold(code)}|{postal(code).lower()}" if code else ""
    # The file has several names for some, as "Bronx|New York City|NYC".
    of_county = [fold(n).removesuffix(" county") for n in _county(county or of_city[1]).split("|")]
    names = [fold(city), of_city[2], *of_county, of_region[3], at.terms, land.terms, codes]
    return _written(city, at, of_region[2]), _join(*names)


def fields(country="", city="", code="", *, state=None, label=None):
    """A place as the columns of a group or a marathon (models Placed), all
    None without a city. ``label`` keeps the way it was written."""
    region, terms = describe(country, city, code, state) if city else (None, None)
    return {
        "country": country or None,
        "city": city or None,
        "postal_code": code or None,
        "region": label or region,
        "place_terms": terms,
    }


def check(form, *, needed=True):
    """The columns for the place in a form, and what is wrong with it. One
    that isn't ``needed`` may be left empty, or go without a postal code."""
    problems, land = {}, countries().get(form.get("country", ""))
    city, typed = " ".join(form.get("city", "").split())[:120], form.get("postal_code", "")
    if not needed and not city and not postal(typed):
        return fields(), {}
    if land is None:
        problems["country"] = "Choose a country."
    if not city:
        problems["city"] = "Enter the city or town."
    code, wrong = _postal_code(land, typed, needed) if land and land.label else ("", "")
    if wrong:
        problems["postal_code"] = wrong
    return {} if problems else fields(land.code, city, code), problems


def _postal_code(land, typed, needed):
    """``(the code as it's written there, what is wrong with it)``."""
    if not postal(typed):
        return "", f"Enter the {land.called}." if needed and land.required else ""
    code = land.read(typed)
    if code:
        return land.written(code), ""
    like = f" It should look like {land.example}." if land.example else ""
    return "", f"Check the {land.called}.{like}"


# ———— Places written by hand ————


def from_text(text):
    """The country, city and state (see ``fields``) of a place written as
    "Annapolis, MD", "Toronto, Ontario" or "Munich, Germany"."""
    parts = [p.strip() for p in (text or "").split(",") if p.strip()]
    if len(parts) < 2:
        return {"city": (parts or [""])[0]}
    last = fold(parts[-1])
    found = _ask("SELECT country, id FROM region WHERE terms LIKE ?", f"%|{last}|%")
    known = [place for place in found if _city(*place, parts[0])[2]]
    lands = [(code, None) for code, land in countries().items() if f"|{last}|" in land.terms]
    country, state = [*known, *lands, *found, ("", None)][0]
    return {"country": country, "city": parts[0], "state": state}


def fill():
    """Work out the places stored only as they were typed, before they had
    fields of their own."""
    for model in (MarathonAccount, Marathon):
        for row in model.query.filter(model.region != "", model.place_terms.is_(None)):
            for name, value in fields(**from_text(row.region), label=row.region).items():
                setattr(row, name, value)
            if model is MarathonAccount:
                row.meets_in_person = True
    db.session.commit()


# ———— Names of places in a search ————


@lru_cache(maxsize=2000)
def is_wide(name):
    """Whether a folded name is a country, a state or a part of the world."""
    like = f"%|{name}|%"
    return any(_ask(f"SELECT 1 FROM {t} WHERE terms LIKE ? LIMIT 1", like) for t in ("country", "region"))


@lru_cache(maxsize=2000)
def is_known(name):
    """The same, or a city."""
    return is_wide(name) or bool(_ask("SELECT 1 FROM city WHERE terms LIKE ? LIMIT 1", f"%|{name}|%"))
