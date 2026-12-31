# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which icons there are, the one for a name or an address, and searching
them. The names are looked up here: what someone's accounts are called isn't
sent anywhere. Only what is typed in the icon chooser goes to Iconify."""

import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

from .store import Unreachable, store

ICONIFY = "https://api.iconify.design"
LOGOS = "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons@main/tree.json"
# The sets that a match may come from, the first one before the next: app
# logos, then Iconify's logos in color, then those in one color.
SETS = ("logo", "logos", "simple-icons")
FRESH = 7 * 24 * 3600
TRY_AGAIN = 600  # seconds after the names couldn't be downloaded

# ———— The names ————


def _logo_names(kept):
    files = kept.download_json(LOGOS).get("webp", [])
    return [name.removesuffix(".webp") for name in files]


def _set_names(kept, prefix):
    found = kept.download_json(f"{ICONIFY}/collection", prefix=prefix)
    return [
        *found.get("uncategorized", []),
        *(n for part in found.get("categories", {}).values() for n in part),
    ]


def _download(kept):
    """Every name of each set. One that can't be reached keeps its old ones."""
    before = kept.read("names.json") or {}
    asks = [lambda: _logo_names(kept), *(lambda p=p: _set_names(kept, p) for p in SETS[1:])]
    with ThreadPoolExecutor(len(asks)) as pool:
        waiting = [pool.submit(ask) for ask in asks]
    names = {}
    for prefix, answer in zip(SETS, waiting, strict=True):
        try:
            names[prefix] = sorted(set(answer.result()))
        except (Unreachable, AttributeError, TypeError):
            names[prefix] = before.get(prefix, [])
    if any(names.values()):
        kept.write(names, "names.json")
    else:
        kept.write({}, "no-names.json")
    return names


_held = {}  # the names as this process read them, by the file's age
_refreshing = threading.Lock()


def _refresh(kept):
    if not _refreshing.acquire(blocking=False):
        return

    def run():
        try:
            _download(kept)
        finally:
            _refreshing.release()

    threading.Thread(target=run, daemon=True).start()


def _plain(name):
    return re.sub(r"[^a-z0-9]", "", name)


def _changed(kept):
    """The moment the names were kept, so another worker's are noticed."""
    try:
        return os.path.getmtime(kept.path("names.json"))
    except OSError:
        return None


def everything():
    """``{"names": {set: [name]}, "by_word": {"digitalocean": "logo:digital-ocean"}}``.
    The first time they are waited for; later a week's old ones do until the
    new ones are here."""
    kept = store()
    at = _changed(kept)
    if at is None:
        failed = kept.age("no-names.json")
        if failed is not None and failed < TRY_AGAIN:
            return {"names": {}, "by_word": {}}
        _download(kept)
        at = _changed(kept)
    elif kept.age("names.json") > FRESH:
        _refresh(kept)
    if _held.get("at") != at or _held.get("folder") != kept.folder:
        names = kept.read("names.json") or {}
        by_word = {}
        for prefix in SETS:
            for name in names.get(prefix, []):
                by_word.setdefault(_plain(name), f"{prefix}:{name}")
        _held.update(at=at, folder=kept.folder, found={"names": names, "by_word": by_word})
    return _held["found"]


# ———— The one for a name or an address ————

# Names of apps that are also everyday words. In the middle of a longer name
# they mean the word: "Phone line" isn't Line, nor "Monday meeting" monday.com.
_EVERYDAY = """
act answer badge black board boat book boost box branch bridge buddy buffer card center circle clash close
clubhouse code compass cup daily drip drop edge eight element ember files first flat flow folder forever
form free freedom fresh front genius grand group guide harbor haven hearth helix here home honor hope just
keep key kit lens less light lightning line link list literal local lucky mailbox main make man maps matter
may maybe memories mention message meta mix mono monday moon mural music near next note now office one open
orange org origin paper phoenix phone picture plane planet play pocket portal post postal printer progress
promises pulse quest radio range reach reason release render ring road rocket room root rush sage school
sections secure send service share signal simple sky solid spark spectrum spring square stack storm stream
sunrise sunshine sure surge task team teamwork terminal text thread threads tide tile time together tower
town unity uphold video voice volunteer warp waves web wifi wire wise wish word words work workplace world
zap
"""
EVERYDAY = set(_EVERYDAY.split())
# Countries whose names are one level further down, as in example.co.uk.
_SECOND_LEVEL = {"co", "com", "org", "net", "ac", "gov"}


def _of_address(url):
    """What an address may be called: voice.google.com is Google Voice, and
    else Google; cash.app is Cash App."""
    host = (urlsplit(url if "://" in url else f"//{url}").hostname or "").lower()
    labels = [label for label in host.split(".") if label and label != "www"]
    if len(labels) < 2 or labels[-1].isdigit():
        return []
    end = 2 if len(labels) > 2 and len(labels[-1]) == 2 and labels[-2] in _SECOND_LEVEL else 1
    name, under = labels[-end - 1], labels[: -end - 1]
    both = [form for sub in reversed(under) for form in (name + sub, sub + name)]
    return [_plain(form) for form in (*both, name + labels[-1], name)]


def _of_name(name):
    """What a name may be called: all of it, several of its words, and one of
    them, in three lists."""
    words = re.findall(r"[a-z0-9]+", re.sub(r"\(.*?\)|['’]s\b", " ", name.lower()).replace("&", ""))[:12]
    size = len(words)
    runs = ["".join(words[at : at + n]) for n in range(size - 1, 1, -1) for at in range(size - n + 1)]
    return ["".join(words)], runs, [w for w in words if len(w) > 2 and w not in EVERYDAY and not w.isdigit()]


def match(name, url="", *, loose=True):
    """The icon for something by its name and its address, or "". A single
    word of the name counts wherever it is, or with ``loose`` off only when it
    comes first: "Zoom Pro", but not "Droplet with Linux"."""
    whole, runs, words = _of_name(name)
    if not loose:
        words = [word for word in words if whole[0].startswith(word)]
    by_word = everything()["by_word"]
    tried = (*whole, *runs, *_of_address(url or ""), *words)
    return next((by_word[word] for word in tried if word in by_word), "")


# ———— Searching ————

FROM = {"logo": "App logo", "mdi": "Material", "simple-icons": "Simple Icons", "custom": "Your upload"}
_FONT_AWESOME = "fa6-solid,fa6-regular,fa6-brands"
MOST = 240


def _entry(prefix, name, label=None):
    came_from = "Font Awesome" if prefix.startswith("fa6-") else FROM.get(prefix, prefix)
    return {"ref": f"{prefix}:{name}", "label": label or name, "from": came_from}


def logos(query, most=MOST):
    """The app logos with every word of a search: plex before plexamp, and
    that before nginx-proxy-for-plex. The number of all there are, too."""
    words = query.lower().split()
    found = [n for n in everything()["names"].get("logo", []) if all(w in n for w in words)]
    asked = "-".join(words)
    if words:
        found.sort(key=lambda n: (_plain(n) != _plain(asked), not n.startswith(words[0]), n))
    return [_entry("logo", name) for name in found[:most]], len(found)


def iconify(query, where="", most=120):
    """What Iconify finds, in one of its sets or in all of them."""
    prefixes = {"mdi": "mdi", "fa": _FONT_AWESOME}.get(where)
    asked = {"query": query, "limit": most, **({"prefixes": prefixes} if prefixes else {})}
    found = store().download_json(f"{ICONIFY}/search", **asked).get("icons", [])
    return [_entry(*full.split(":", 1)) for full in found if ":" in full]
