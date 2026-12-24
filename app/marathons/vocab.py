# SPDX-License-Identifier: AGPL-3.0-or-later
"""The fixed lists marathons are described with."""

OCCASIONS = [
    ("new-year", "New Year"),
    ("valentines", "Valentine's Day"),
    ("st-patricks", "St. Patrick's Day"),
    ("easter", "Easter"),
    ("mothers-day", "Mother's Day"),
    ("memorial-day", "Memorial Day"),
    ("founders-day", "Founders' Day"),
    ("pride", "Pride"),
    ("fathers-day", "Father's Day"),
    ("independence-day", "Independence Day"),
    ("labor-day", "Labor Day"),
    ("halloween", "Halloween"),
    ("thanksgiving", "Thanksgiving"),
    ("hanukkah", "Hanukkah"),
    ("christmas", "Christmas"),
    ("anniversary", "Group anniversary"),
    ("other", "Other"),
]
OCCASION_NAMES = dict(OCCASIONS)

FORMATS = [("online", "Online"), ("in_person", "In person"), ("hybrid", "Online and in person")]
FORMAT_NAMES = dict(FORMATS)

MEETING_KINDS = [
    "Opening",
    "Speaker",
    "Discussion",
    "Step study",
    "Literature",
    "Topic",
    "Beginners",
    "Meditation",
    "Gratitude",
    "Candlelight",
    "Ask-it basket",
    "Countdown",
    "Women",
    "Men",
    "LGBTQ+",
    "Young people",
    "BIPOC",
    "Fellowship",
    "Closing",
]

# (code, name, color). Seeded once; the admin edits them afterwards.
PROGRAMS = [
    ("AA", "Alcoholics Anonymous", "#2b4c9b"),
    ("NA", "Narcotics Anonymous", "#0b8062"),
    ("CMA", "Crystal Meth Anonymous", "#d6249f"),
    ("CA", "Cocaine Anonymous", "#7a3ff2"),
    ("HA", "Heroin Anonymous", "#c2410c"),
    ("MA", "Marijuana Anonymous", "#4d7c0f"),
    ("OA", "Overeaters Anonymous", "#cc4213"),
    ("GA", "Gamblers Anonymous", "#946a05"),
    ("DA", "Debtors Anonymous", "#0f766e"),
    ("SLAA", "Sex and Love Addicts Anonymous", "#e11d48"),
    ("SA", "Sexaholics Anonymous", "#9f1239"),
    ("SCA", "Sexual Compulsives Anonymous", "#be185d"),
    ("Al-Anon", "Al-Anon Family Groups", "#0275b1"),
    ("Nar-Anon", "Nar-Anon Family Groups", "#047857"),
    ("ACA", "Adult Children of Alcoholics", "#6d28d9"),
    ("CoDA", "Co-Dependents Anonymous", "#a21caf"),
    ("Recovery Dharma", "Recovery Dharma", "#a16207"),
    ("SMART", "SMART Recovery", "#1d4ed8"),
]
