# SPDX-License-Identifier: AGPL-3.0-or-later
"""Element display conditions (Settings > Conditions).

A condition list is Breakdance's: a list of rule groups, and the element
shows when any group's rules all hold. app/builder/condition_rules.py has
the rules TS Pro can check; a rule it doesn't know never holds, so an
element is hidden rather than shown to visitors it wasn't meant for.
"""

from __future__ import annotations

from .. import page_cache
from . import condition_rules as rules


def check(cond, dyn_ctx=None) -> bool:
    if not isinstance(cond, list):
        return True
    groups = [grp for grp in cond if isinstance(grp, list) and len(grp)]
    if not groups:
        return True
    page_cache.personal()  # its browser, its cookies, where it comes from
    return any(all(rules.holds(r) for r in grp) for grp in groups)


def catalog(kind: str | None = None) -> list[dict]:
    return rules.catalog()
