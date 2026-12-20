# SPDX-License-Identifier: AGPL-3.0-or-later
"""Site-wide design tokens for the public web frontend.

Theme defaults flow as CSS custom properties on the public ``<body>``;
the admin can override any subset via the Site → Design admin page.
Per-section settings (e.g. the two-panel split's spacing dropdowns)
should resolve through the same scales so picking "Tight" anywhere
maps to the same value site-wide.

The font system in :mod:`app.fonts` follows the same model and is
declared as a sibling — this package covers everything else (spacing,
radius, shadow, colors, buttons, links, text):

  scales.py          the scales and keyword lists every token draws from
  theme_defaults.py  each theme's value for every token
  fields.py          the field schema behind the form, validator and emitter
  values.py          resolving and saving values; the Design screen's data
  css_vars.py        the CSS custom properties the public pages carry

The names below are the ones the rest of the app imports from app.design.
"""

from .css_vars import design_css_vars, neobrutal_hero_css_vars
from .fields import DESIGN_FIELDS, DESIGN_FIELDS_BY_KEY
from .values import derive_dark_color, design_studio_data, parse_design_form, resolve_design

__all__ = [
    "DESIGN_FIELDS",
    "DESIGN_FIELDS_BY_KEY",
    "derive_dark_color",
    "design_css_vars",
    "design_studio_data",
    "neobrutal_hero_css_vars",
    "parse_design_form",
    "resolve_design",
]
