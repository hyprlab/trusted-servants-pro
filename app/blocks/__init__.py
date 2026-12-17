# SPDX-License-Identifier: AGPL-3.0-or-later
"""Helpers for the homepage block-content store.

A single JSON column on SiteSetting (`frontend_blocks_json`) holds the
admin-edited copy for every block type. Each block partial reads from
``site_blocks(site)[block_type]`` with a sensible default fallback.

The pipe-delimited textarea format used in the admin (``token | token``)
keeps the editor compact while still letting authors compose 3+ items
per block without juggling raw JSON.

  content.py        block defaults, ``site_blocks``, the pipe-text parsers
  listings.py       the meetings and events blocks' filtered lists
  footer.py         the footer content store and ``footer_content``
  footer_blocks.py  footer content dict to and from a blocks list
  footer_form.py    parsing the footer editor's form posts

The names below are the ones the rest of the app imports from app.blocks.
"""

from .content import site_blocks
from .footer import footer_content
from .footer_form import parse_footer, parse_footer_bg
from .listings import filtered_events, filtered_meetings

__all__ = [
    "filtered_events",
    "filtered_meetings",
    "footer_content",
    "parse_footer",
    "parse_footer_bg",
    "site_blocks",
]
