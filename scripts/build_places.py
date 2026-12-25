# SPDX-License-Identifier: AGPL-3.0-or-later
"""Make app/marathons/places.db: the countries, states, cities and postal
codes the Marathon website knows places by (app/marathons/places.py).

    python scripts/build_places.py <folder>

The folder holds these files of GeoNames (https://www.geonames.org, licensed
CC BY 4.0), unpacked: countryInfo.txt, admin1CodesASCII.txt, admin2Codes.txt,
cities5000.txt and alternateNamesV2.txt from export/dump/, and
allCountries.txt from export/zip/. It takes about a minute."""

import os
import sqlite3
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import build_places_data as data

from app.marathons.fold import fold, postal

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "marathons", "places.db")
NOT_NAMES = {"link", "wkdt", "post", "iata", "icao", "faac", "unlc", "tcid", "phon", "piny", "lauc", "uicn"}
TABLES = """
CREATE TABLE country (
  code TEXT PRIMARY KEY, name TEXT, label TEXT, required INTEGER, pattern TEXT, example TEXT, gap INTEGER, sign TEXT,
  terms TEXT);
CREATE TABLE region (id INTEGER PRIMARY KEY, country TEXT, name TEXT, abbr TEXT, terms TEXT);
CREATE TABLE county (id INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE postal (country TEXT, prefix TEXT, region INTEGER, county INTEGER, PRIMARY KEY (country, prefix))
  WITHOUT ROWID;
CREATE TABLE city (country TEXT, region INTEGER, name TEXT, people INTEGER, county INTEGER, terms TEXT);
CREATE INDEX city_country ON city (country);
CREATE TABLE zone (name TEXT PRIMARY KEY, country TEXT) WITHOUT ROWID;
"""


def rows(folder, name):
    with open(os.path.join(folder, name), encoding="utf8") as f:
        for line in f:
            if not line.startswith("#"):
                yield line.rstrip("\n").split("\t")


def terms(names):
    """Names as the search looks for them: "|maryland|md|"."""
    found = dict.fromkeys(t for t in map(fold, names) if len(t) > 1)
    return f"|{'|'.join(found)}|"


class Names:
    """What a place is called in other languages, by its GeoNames number."""

    def __init__(self, folder, languages):
        self.found = defaultdict(list)
        for f in rows(folder, "alternateNamesV2.txt"):
            wanted = languages.get(f[1])
            if wanted is None or f[2] in NOT_NAMES or f[6] == "1":  # nicknames
                continue
            language = f[2].split("-")[0]
            if f[7] == "1" and language != "en":  # old names, but for "Bombay"
                continue
            short = len(fold(f[3])) < 4
            if language == "abbr" or (language == "en" and short) or (language in wanted and not short):
                self.found[f[1]].append(f[3])

    def __getitem__(self, number):
        return self.found.get(number, [])


def read_places(folder):
    """The countries, regions and cities, each a dict with its number."""
    countries = {
        f[0]: {
            "id": f[16],
            "name": data.COUNTRY_NAMES.get(f[0], f[4]),
            "continent": f[8],
            "has_postal": bool(f[14]),
            "languages": {x.split("-")[0] for x in f[15].split(",") if x},
        }
        for f in rows(folder, "countryInfo.txt")
        if f[16] and f[0] not in data.NO_COUNTRY
    }
    regions = {
        f[0]: {"id": f[3], "country": f[0][:2], "name": f[1]} for f in rows(folder, "admin1CodesASCII.txt")
    }
    counties = {
        f[0]: data.BOROUGHS.get((f[0].split(".")[1], f[1].removesuffix(" County")), f[1])
        for f in rows(folder, "admin2Codes.txt")
    }
    cities = [
        {
            "id": f[0],
            "name": f[1],
            "ascii": f[2],
            "at": (float(f[4]), float(f[5])),
            "country": f[8],
            "region": f"{f[8]}.{f[10]}",
            "county": counties.get(f"{f[8]}.{f[10]}.{f[11]}"),
            "people": int(f[14]),
            "zone": f[17],
        }
        for f in rows(folder, "cities5000.txt")
        if f[8] in countries
    ]
    return countries, {k: r for k, r in regions.items() if r["country"] in countries}, cities


def wanted_languages(countries, regions, cities):
    out = {}
    for place in [*cities, *regions.values()]:
        many = data.LANGUAGES if "region" not in place else data.CITY_LANGUAGES
        out[place["id"]] = many | countries[place["country"]]["languages"]
    for country in countries.values():
        out[country["id"]] = data.LANGUAGES | data.MORE_LANGUAGES | country["languages"]
    return out


class Regions:
    """Which region the states of the postal files are: they have names and
    numbers of their own."""

    def __init__(self, regions, cities, names):
        self.by_name, self.cities, self.known = defaultdict(dict), defaultdict(list), {}
        for key, region in regions.items():
            for name in [region["name"], *names[region["id"]]]:
                self.by_name[region["country"]].setdefault(fold(name), key)
        for city in cities:
            if city["region"] in regions:
                self.cities[city["country"]].append(city)
        self.keys = set(regions)

    def nearest(self, country, at):
        def far(city):
            return (city["at"][0] - at[0]) ** 2 + (city["at"][1] - at[1]) ** 2

        near = min(self.cities[country], key=far, default=None)
        return near["region"] if near else None

    def of(self, country, name, code, points):
        """The region of a state in the postal files, by its name, its code,
        or where most of its places are."""
        at = (country, name, code)
        if at not in self.known:
            key = self.by_name[country].get(fold(name)) if name else None
            if key is None and code and not code.isdigit() and f"{country}.{code}" in self.keys:
                key = f"{country}.{code}"
            if key is None:
                step = max(1, len(points) // 15)
                votes = Counter(self.nearest(country, p) for p in points[::step])
                key = votes.most_common(1)[0][0] if votes else None
            self.known[at] = key
        return self.known[at]


def read_postal(folder, countries, regions):
    """``{country: {code: Counter((region, county))}}``."""
    rows_of = defaultdict(list)
    for f in rows(folder, "allCountries.txt"):
        if f[0] in countries and f[9] and f[10]:
            rows_of[f[0]].append((postal(f[1]), f[3], f[4], f[5], (float(f[9]), float(f[10]))))
    out = defaultdict(lambda: defaultdict(Counter))
    for country, found in rows_of.items():
        states = defaultdict(list)
        for _code, name, number, _county, at in found:
            states[name, number].append(at)
        for code, name, number, county, at in found:
            county = data.BOROUGHS.get((number, county.removesuffix(" County")), county)
            if name or number:
                region = regions.of(country, name, number, states[name, number])
            else:
                region = regions.nearest(country, at) if len(found) < 10000 else None
            out[country][code][region, county if country in data.COUNTIES else None] += 1
    for country, parts in data.PARTS_OF.items():
        for part in parts:
            out[country].update(out[part])
    return out


def shortest(codes):
    """The fewest beginnings that tell the codes' regions apart:
    ``[(beginning, value), ...]``. ``codes`` is ``{code: value}``."""
    out = []

    def split(prefix, inside):
        values = {v for _c, v in inside}
        if len(values) == 1 and prefix:
            out.append((prefix, values.pop()))
            return
        groups = defaultdict(list)
        for code, value in inside:
            if code == prefix:
                out.append((prefix, value))
            else:
                groups[code[: len(prefix) + 1]].append((code, value))
        for longer, part in groups.items():
            split(longer, part)

    split("", list(codes.items()))
    return out


def country_rows(countries, names):
    for code, c in sorted(countries.items()):
        groups = [n for n, members in data.COUNTRY_GROUPS.items() if code in members]
        said = [c["name"], *names[c["id"]], *data.COUNTRY_TERMS.get(code, ())]
        said += [data.CONTINENTS[c["continent"]], *groups]
        has_postal = code not in data.NO_POSTAL and (c["has_postal"] or code in data.PATTERNS)
        label = data.LABELS.get(code, "Postal code") if has_postal else ""
        after, sign = data.GAPS.get(code, (0, ""))
        form = (
            label,
            code in data.REQUIRED,
            data.PATTERNS.get(code, ""),
            data.EXAMPLES.get(code, ""),
            after,
            sign,
        )
        yield code, c["name"], *form, terms(said)


def region_rows(regions, names):
    for key, r in regions.items():
        country, code = key.split(".")
        abbr = data.ABBREVIATIONS.get(country, {}).get(fold(r["name"]), "")
        if country == "US" and code.isalpha():
            abbr = code
        groups = [n for n, members in data.REGION_GROUPS.get(country, {}).items() if abbr in members]
        short = [abbr] if abbr else []
        yield int(r["id"]), country, r["name"], abbr, terms([r["name"], *names[r["id"]], *short, *groups])


def build(folder):
    countries, regions, cities = read_places(folder)
    names = Names(folder, wanted_languages(countries, regions, cities))
    found = read_postal(folder, countries, Regions(regions, cities, names))
    if os.path.exists(OUT):
        os.remove(OUT)
    db = sqlite3.connect(OUT)
    db.executescript(TABLES)
    counties = {}

    def county(name):
        return counties.setdefault(name, len(counties) + 1) if name else None

    def region(key):
        return int(regions[key]["id"]) if key in regions else None

    db.executemany("INSERT INTO country VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", country_rows(countries, names))
    db.executemany("INSERT INTO region VALUES (?, ?, ?, ?, ?)", region_rows(regions, names))
    for code, codes in found.items():
        best = {c: v.most_common(1)[0][0] for c, v in codes.items() if c}
        lines = [(code, prefix, region(r), county(n)) for prefix, (r, n) in shortest(best)]
        db.executemany("INSERT INTO postal VALUES (?, ?, ?, ?)", lines)
    for c in cities:
        said = terms([c["name"], c["ascii"], *names[c["id"]]])
        line = (c["country"], region(c["region"]), c["name"], c["people"], county(c["county"]), said)
        db.execute("INSERT INTO city VALUES (?, ?, ?, ?, ?, ?)", line)
    db.executemany("INSERT INTO county VALUES (?, ?)", [(n, name) for name, n in counties.items()])
    zones = {c["zone"]: c["country"] for c in sorted(cities, key=lambda c: c["people"])}
    db.executemany("INSERT INTO zone VALUES (?, ?)", sorted(zones.items()))
    db.commit()
    db.execute("VACUUM")
    for table in ("country", "region", "county", "postal", "city", "zone"):
        print(table, db.execute(f"SELECT count(*) FROM {table}").fetchone()[0])
    db.close()
    print(f"{os.path.getsize(OUT) / 1e6:.1f} MB")


if __name__ == "__main__":
    build(sys.argv[1])
