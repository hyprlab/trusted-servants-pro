# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon website's header and footer as builder trees. Until an admin
makes their own in the builder, the public pages draw these."""

from __future__ import annotations

from functools import partial

from .site_convert import _group, _node, _root


def header_tree() -> dict:
    side = _node("mx_site_side", [_node("mx_site_mode"), _node("mx_site_account"), _node("site_menu_button")])
    row = _node("site_header_row", [_node("site_logo"), _node("mx_site_search"), _node("site_menu"), side])
    return _root([_node("site_utility_bar"), _node("site_header", [row])])


# ———— The footer's layouts, by the Fellowship website's names for them ————

_BRAND, _ZONE = partial(_node, "site_footer_brand"), partial(_node, "mx_site_zone")
_POWERED = partial(_node, "site_footer_powered_by")
_COLUMNS = ("mx_site_menu", "mx_site_account_links", "site_footer_links", "site_footer_contact")
_SMALL = ("site_footer_copyright", "site_footer_secondary_nav", "site_footer_privacy_links")


def _all(types, *more) -> list:
    return [*(_node(t) for t in types), *more]


def _classic() -> list:
    brand = _group("mega_brand", [_BRAND(), _ZONE(), _POWERED()])
    return [
        _group("classic_grid", [brand, *_all(_COLUMNS)]),
        _group("bottom", _all((*_SMALL, "site_footer_social")), hide_empty=True),
    ]


def _mega() -> list:
    brand = _group("mega_brand", [_BRAND(), _node("site_footer_social"), _ZONE(), _POWERED()])
    return [_group("mega_grid", [brand, *_all(_COLUMNS)]), _group("bottom", _all(_SMALL), hide_empty=True)]


def _stacked() -> list:
    return [
        _group("brand_center", [_BRAND(), _node("site_footer_social")]),
        _group("classic_grid", _all(_COLUMNS)),
        _group("bottom_center", _all(_SMALL, _ZONE())),
        _POWERED(),
    ]


def _minimal() -> list:
    return [
        _group("minimal_row", [_node("site_logo"), *_all(_SMALL), _node("site_footer_social"), _ZONE()]),
        _POWERED(),
    ]


LAYOUTS = {"classic": _classic, "mega": _mega, "stacked": _stacked, "minimal": _minimal}


def footer_tree(key: str) -> dict:
    key = key if key in LAYOUTS else "classic"
    return _root([_node("site_footer", [_node("mx_donations"), *LAYOUTS[key]()], variant=key)])
