# SPDX-License-Identifier: AGPL-3.0-or-later
"""What build_places.py adds to GeoNames: how postal codes look, short names,
and the names of regions that aren't a state or a country."""

_words = str.split

# No longer countries, or with nobody living there.
NO_COUNTRY = {"AN", "CS", "AQ", "BV", "HM", "GS", "TF", "UM", "IO"}
COUNTRY_NAMES = {
    "AX": "Åland Islands",
    "BL": "Saint Barthélemy",
    "BQ": "Caribbean Netherlands",
    "CD": "Democratic Republic of the Congo",
    "CI": "Côte d'Ivoire",
    "CW": "Curaçao",
    "NL": "Netherlands",
    "PS": "Palestine",
    "RE": "Réunion",
    "ST": "São Tomé and Príncipe",
    "TL": "Timor-Leste",
    "TR": "Türkiye",
    "VA": "Vatican City",
}
COUNTRY_TERMS = {
    "AE": ["UAE", "Emirates"],
    "CD": ["DRC", "Congo"],
    "CG": ["Congo"],
    "CI": ["Ivory Coast"],
    "CZ": ["Czech Republic"],
    "GB": ["UK", "Britain", "Great Britain"],
    "KP": ["Korea"],
    "KR": ["Korea"],
    "MK": ["Macedonia"],
    "MM": ["Burma"],
    "NL": ["Holland"],
    "PS": ["Palestinian Territory"],
    "TR": ["Turkey"],
    "US": ["US", "USA", "America", "United States of America"],
}
CONTINENTS = {
    "AF": "Africa",
    "AS": "Asia",
    "EU": "Europe",
    "NA": "North America",
    "OC": "Oceania",
    "SA": "South America",
    "AN": "Antarctica",
}

# The languages places are found in, beside their own country's.
CITY_LANGUAGES = {"en", "es", "fr", "de", "pt", "it"}
LANGUAGES = CITY_LANGUAGES | {"nl", "pl", "ru", "uk", "ja", "zh", "ko", "ar", "hi", "tr"}
MORE_LANGUAGES = set(
    [
        "he",
        "fa",
        "el",
        "sv",
        "no",
        "nb",
        "da",
        "fi",
        "cs",
        "sk",
        "hu",
        "ro",
        "bg",
        "hr",
        "sr",
        "sl",
        "lt",
        "lv",
        "et",
        "ca",
        "eu",
        "ga",
        "cy",
        "is",
        "id",
        "vi",
        "th",
    ]
)

LABELS = {
    "US": "ZIP code",
    "PR": "ZIP code",
    "VI": "ZIP code",
    "GU": "ZIP code",
    "AS": "ZIP code",
    "MP": "ZIP code",
    "GB": "Postcode",
    "GG": "Postcode",
    "IM": "Postcode",
    "JE": "Postcode",
    "AU": "Postcode",
    "NZ": "Postcode",
    "IE": "Eircode",
    "IN": "PIN code",
    "BR": "CEP",
    "IT": "CAP",
}
# On paper only, or not at all: nobody there would know theirs.
NO_POSTAL = {"AE", "HK", "MO", "SY", "YE", "QA", "GY", "SR", "BZ", "BO", "PA", "ML", "ZW", "JM"}

_BRITISH = r"[A-Z]{1,2}\d[A-Z\d]?\d[A-Z]{2}|GIR0AA"
_DIGITS = {
    3: "FO IS",
    4: "AT AU BE BG CH CY DK GE GL HU LI LU LV MD MK NO NZ PH SI TN ZA",
    5: "CR CU CZ DE EE ES FI FR GP GF GR HR ID IT KE KR LK LT MA MC ME MQ MX MY PK PL RE RS SA SE SK SM TH TR UA "
    "UY YT AX DO DZ GT XK VA BA",
    6: "BY CN IN KG KZ RO RU SG",
    7: "JP PT",
    8: "BR",
}
PATTERNS = {code: rf"\d{{{n}}}" for n, codes in _DIGITS.items() for code in codes.split()} | {
    **dict.fromkeys(("US", "PR", "VI", "GU", "AS", "MP"), r"\d{5}(\d{4})?"),
    **dict.fromkeys(("GB", "GG", "IM", "JE", "GI"), _BRITISH),
    "AR": r"[A-Z]?\d{4}([A-Z]{3})?",
    "CA": r"[A-Z]\d[A-Z]\d[A-Z]\d",
    "IE": r"[A-Z]\d[\dW][A-Z\d]{4}",
    "IL": r"\d{5}(\d{2})?",
    "MT": r"[A-Z]{3}\d{4}",
    "NL": r"\d{4}[A-Z]{2}",
    "TW": r"\d{3}(\d{2,3})?",
}
# Where a group has to give one: everyone there has a postal code and uses it.
REQUIRED = set(
    _words(
        "US PR VI GU CA MX BR AR AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IS IT LV LI LT LU MT NL NO PL PT RO SK "
        "SI ES SE CH GB GG IM JE GI AD MC SM AX FO GL RE GP MQ GF YT UA RU BY RS TR IL ZA IN JP KR CN TW SG MY TH ID "
        "PH LK AU NZ"
    )
)
_EXAMPLES = (
    "US=21401,CA=M5V 3L9,GB=SW1A 1AA,IE=D02 AF30,AU=3000,NZ=6011,DE=80331,FR=75001,ES=28001,IT=00184,NL=1012 AB,"
    "BE=1000,CH=8001,AT=1010,SE=111 20,NO=0150,DK=1050,FI=00100,IS=101,PL=00-001,PT=1100-148,GR=105 57,CZ=110 00,"
    "SK=811 01,HU=1051,RO=010011,BR=01310-100,MX=06000,AR=C1002,JP=100-0001,KR=03187,CN=100000,TW=100,IN=110001,"
    "SG=018956,ZA=8001,IL=9414201,MT=VLT 1117,UA=01001,RU=101000,TR=34122,PR=00901"
)
EXAMPLES = dict(pair.split("=") for pair in _EXAMPLES.split(","))
# Where a space or dash goes: after so many characters, from the end below 0.
GAPS = {
    **dict.fromkeys(("CA", "CZ", "SK", "SE", "GR", "IE", "MT"), (3, " ")),
    **dict.fromkeys(("GB", "GG", "IM", "JE", "GI"), (-3, " ")),
    **dict.fromkeys(("US", "PR", "VI", "GU", "AS", "MP", "BR"), (5, "-")),
    "JP": (3, "-"),
    "NL": (4, " "),
    "PL": (2, "-"),
    "PT": (4, "-"),
}

# Places with a code of their own whose postal codes are part of another
# country's: people there choose either.
PARTS_OF = {"US": ["PR", "VI", "GU", "AS", "MP"], "FR": ["RE", "GP", "MQ", "GF", "YT", "NC", "PF"]}

# Whose counties or provinces are worth telling apart by postal code.
COUNTIES = {"US", "GB", "IT", "ES", "FR", "BE"}
# The counties that are New York City's boroughs, which GeoNames doesn't tie
# to the city, by the names people use.
BOROUGHS = {
    ("NY", county): f"{name}|New York City|NYC"
    for county, name in {
        "Bronx": "Bronx",
        "Kings": "Brooklyn",
        "New York": "Manhattan",
        "Queens": "Queens",
        "Richmond": "Staten Island",
    }.items()
}

ABBREVIATIONS = {
    "CA": {
        "alberta": "AB",
        "british columbia": "BC",
        "manitoba": "MB",
        "new brunswick": "NB",
        "newfoundland and labrador": "NL",
        "northwest territories": "NT",
        "nova scotia": "NS",
        "nunavut": "NU",
        "ontario": "ON",
        "prince edward island": "PE",
        "quebec": "QC",
        "saskatchewan": "SK",
        "yukon": "YT",
    },
    "AU": {
        "australian capital territory": "ACT",
        "new south wales": "NSW",
        "northern territory": "NT",
        "queensland": "QLD",
        "south australia": "SA",
        "state of south australia": "SA",
        "tasmania": "TAS",
        "victoria": "VIC",
        "state of victoria": "VIC",
        "western australia": "WA",
        "state of western australia": "WA",
        "state of queensland": "QLD",
        "state of new south wales": "NSW",
        "state of tasmania": "TAS",
    },
}

REGION_GROUPS = {
    "US": {
        "New England": "CT ME MA NH RI VT",
        "Northeast": "CT ME MA NH RI VT NY NJ PA",
        "Mid-Atlantic": "NY NJ PA DE MD DC VA WV",
        "East Coast": "ME NH MA RI CT NY NJ DE MD DC VA NC SC GA FL",
        "Tri-state area": "NY NJ CT",
        "DMV": "DC MD VA",
        "Southeast": "VA WV KY TN NC SC GA FL AL MS AR LA",
        "Deep South": "GA AL MS LA SC",
        "Gulf Coast": "TX LA MS AL FL",
        "Midwest": "OH MI IN IL WI MN IA MO ND SD NE KS",
        "Great Lakes": "MN WI IL IN MI OH PA NY",
        "Great Plains": "ND SD NE KS OK TX MT WY CO NM",
        "Southwest": "AZ NM TX OK NV",
        "Rocky Mountains": "CO UT WY MT ID NM",
        "Mountain West": "CO UT WY MT ID NM AZ NV",
        "West Coast": "CA OR WA",
        "Pacific Northwest": "OR WA ID",
        "PNW": "OR WA ID",
        "Carolina": "NC SC",
        "Carolinas": "NC SC",
        "Dakota": "ND SD",
        "Dakotas": "ND SD",
        "Jersey": "NJ",
    },
    "CA": {
        "Maritimes": "NB NS PE",
        "Atlantic Canada": "NB NS PE NL",
        "Prairies": "AB SK MB",
        "Western Canada": "BC AB SK MB",
    },
}
COUNTRY_GROUPS = {
    "European Union": "AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE",
    "Scandinavia": "DK NO SE",
    "Nordic countries": "DK NO SE FI IS FO AX GL",
    "Nordics": "DK NO SE FI IS FO AX GL",
    "Baltics": "EE LV LT",
    "Baltic states": "EE LV LT",
    "Benelux": "BE NL LU",
    "Balkans": "AL BA BG HR GR XK ME MK RO RS SI",
    "Western Europe": "GB IE FR BE NL LU DE AT CH LI MC",
    "Southern Europe": "ES PT IT GR MT CY AD SM VA",
    "Eastern Europe": "PL CZ SK HU RO BG UA BY MD RU",
    "British Isles": "GB IE IM GG JE",
    "Latin America": "MX GT HN SV NI CR PA CO VE EC PE BO PY UY AR CL BR CU DO PR",
    "Central America": "GT HN SV NI CR PA BZ",
    "Caribbean": "AG AI AW BB BL BQ BS CU CW DM DO GD GP HT JM KN KY LC MF MQ MS PR SX TC TT VC VG VI",
    "Middle East": "AE BH CY EG IL IQ IR JO KW LB OM PS QA SA SY TR YE",
    "North Africa": "DZ EG LY MA TN SD EH",
    "West Africa": "BJ BF CV CI GM GH GN GW LR ML MR NE NG SN SL TG",
    "East Africa": "BI DJ ER ET KE MG MW MU MZ RW SC SO SS TZ UG ZM ZW",
    "Southern Africa": "BW LS NA SZ ZA ZM ZW MZ",
    "Central Asia": "KZ KG TJ TM UZ",
    "South Asia": "AF BD BT IN LK MV NP PK",
    "Southeast Asia": "BN KH ID LA MY MM PH SG TH TL VN",
    "East Asia": "CN HK JP KR KP MO MN TW",
    "Australasia": "AU NZ",
}


def _split(groups):
    return {name: set(members.split()) for name, members in groups.items()}


REGION_GROUPS = {country: _split(groups) for country, groups in REGION_GROUPS.items()}
COUNTRY_GROUPS = _split(COUNTRY_GROUPS)
