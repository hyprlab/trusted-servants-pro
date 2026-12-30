# SPDX-License-Identifier: AGPL-3.0-or-later
"""The public websites this install can have: the built-in Fellowship website
and any that a module adds. Only one is on at a time (``SiteSetting.site_kind``).

A module is a package in ``app/`` with a ``website.py`` that holds
``WEBSITE``, a ``Website`` (base.py) of its own. It is found by that file, and
nothing else in TS Pro names it: the shared code asks the website that is on,
as ``site.website``, or goes through ``added()``. Its other files are found by
the package they are in, which loads every module in it (``load_all``): its
models, admin routes and builder elements."""

import importlib
import pkgutil
from functools import cache
from pathlib import Path

from flask import request

from .base import Website

FELLOWSHIP = Website()


@cache
def added():
    """The websites that modules add, by the name of their package."""
    folders = sorted(path.parent.name for path in Path(__file__).parents[1].glob("*/website.py"))
    root = __package__.rpartition(".")[0]
    return tuple(importlib.import_module(f"{root}.{name}.website").WEBSITE for name in folders)


def every():
    return (FELLOWSHIP, *added())


def by_kind(kind):
    """The website of a kind, or None when no module here has it."""
    return next((w for w in every() if w.kind == kind), None)


def of(site):
    """The website that is on."""
    return (by_kind(site.site_kind) if site is not None else None) or FELLOWSHIP


@cache
def blueprints():
    """The blueprints with the public pages."""
    return ("frontend", *(w.blueprint for w in added() if w.blueprint))


@cache
def screens():
    """What the endpoints of the websites' admin screens start with."""
    return ("main.frontend_", *(w.admin_endpoints for w in added() if w.admin_endpoints))


def spared(word, *more):
    """What moving or restoring a website leaves alone, in words."""
    names = ["users", "meetings", "libraries", *more, *(name for w in added() for name in w.own_data)]
    return f"{', '.join(names[:-1])} {word} {names[-1]}"


def page_cookies():
    """What a visitor's cookies say that a page depends on."""
    return [request.cookies.get(w.page_cookie, "") for w in added() if w.page_cookie]


def load_all(package, folder):
    """Load every module in a package, those a website's module added too."""
    for found in pkgutil.iter_modules(folder):
        importlib.import_module(f"{package}.{found.name}")
