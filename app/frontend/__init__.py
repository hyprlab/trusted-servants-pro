# SPDX-License-Identifier: AGPL-3.0-or-later
"""Public-facing frontend blueprint.

When `SiteSetting.frontend_enabled` is True, requests to the root URL serve
a marketing/content homepage instead of bouncing straight to the login
screen. When the toggle is off, the root URL redirects to the admin login.

Admin pages remain at /tspro/* and the authenticated dashboard is at /tspro/.

  blueprint.py             the blueprint, visitor tap, public-section registry
  themes.py                themes and the header, footer and mega-menu layouts
  layouts.py               layout catalogs for every public page type
  template_settings.py     per-template appearance overrides and their CSS
  context.py               the shared page context, gates, post URLs, renderer
  branded_email.py         the branded email the public forms send
  views_meetings.py        homepage, meetings, hyperlist
  views_submissions.py     story and meeting submission forms
  views_directory.py       print list, library, fellowships
  views_events.py          events, archive, announcements
  views_stories_blog.py    stories and the blog
  views_forms.py           the contact form and custom forms
  views_recovery.py        the recovery contacts list and sign-up
  views_recovery_links.py  recovery contacts email links and contact relay
  views_pages.py           builder pages, previews, /siteindex, search index

The names below are the ones the rest of the app imports from app.frontend.
"""

from .blueprint import _PUBLIC_SECTIONS, bp
from .branded_email import _branded_field, _render_branded_email
from .context import (
    _client_ip,
    _collect_page_headings,
    _frontend_context,
    _post_live_clause,
    _post_url,
    _site,
)
from .layouts import (
    ANNOUNCEMENTS_LIST_TEMPLATES,
    ARCHIVE_TEMPLATES,
    BLOG_LIST_TEMPLATES,
    BLOG_POST_TEMPLATES,
    EVENT_TEMPLATES,
    EVENTS_LIST_TEMPLATES,
    FELLOWSHIPS_LIST_TEMPLATES,
    LITERATURE_LIBRARY_TEMPLATES,
    MEETING_TEMPLATES,
    MEETINGS_LIST_TEMPLATES,
    SITE_INDEX_TEMPLATES,
    STORIES_LIST_TEMPLATES,
    STORY_TEMPLATES,
    SUBMISSION_FORM_TEMPLATES,
    meetings_list_protips_resolved,
    meetings_list_sidebar_links_resolved,
)
from .template_settings import TPL_TYPE_CHOICES, template_settings, template_type_vars
from .themes import (
    FOOTER_PREBUILT_BLOCKS,
    FOOTER_SURFACE_THEMES,
    FOOTER_TEMPLATES,
    HEADER_TEMPLATES,
    HOMEPAGE_TEMPLATES,
    MEGAMENU_TEMPLATES,
    THEME_DEFAULT_MODE,
    THEMES,
    UTILITY_BAR_COLOR_MODES,
    all_footer_layouts,
    apply_theme_state,
    load_theme_states,
    reset_theme_state,
    save_theme_states,
    snapshot_theme_state,
)

# The view modules register their routes on ``bp`` as they load, and
# /siteindex lists the public sections in that order: keep it.
# isort: off
from . import views_meetings  # noqa: F401
from . import views_submissions  # noqa: F401
from . import views_directory  # noqa: F401
from . import views_events  # noqa: F401
from .views_stories_blog import _blog_visible_query
from . import views_forms  # noqa: F401
from . import views_recovery  # noqa: F401
from . import views_recovery_links  # noqa: F401
from . import views_pages  # noqa: F401
# isort: on

__all__ = [
    "ANNOUNCEMENTS_LIST_TEMPLATES",
    "ARCHIVE_TEMPLATES",
    "BLOG_LIST_TEMPLATES",
    "BLOG_POST_TEMPLATES",
    "EVENTS_LIST_TEMPLATES",
    "EVENT_TEMPLATES",
    "FELLOWSHIPS_LIST_TEMPLATES",
    "FOOTER_PREBUILT_BLOCKS",
    "FOOTER_SURFACE_THEMES",
    "FOOTER_TEMPLATES",
    "HEADER_TEMPLATES",
    "HOMEPAGE_TEMPLATES",
    "LITERATURE_LIBRARY_TEMPLATES",
    "MEETINGS_LIST_TEMPLATES",
    "MEETING_TEMPLATES",
    "MEGAMENU_TEMPLATES",
    "SITE_INDEX_TEMPLATES",
    "STORIES_LIST_TEMPLATES",
    "STORY_TEMPLATES",
    "SUBMISSION_FORM_TEMPLATES",
    "THEMES",
    "THEME_DEFAULT_MODE",
    "TPL_TYPE_CHOICES",
    "UTILITY_BAR_COLOR_MODES",
    "_PUBLIC_SECTIONS",
    "_blog_visible_query",
    "_branded_field",
    "_client_ip",
    "_collect_page_headings",
    "_frontend_context",
    "_post_live_clause",
    "_post_url",
    "_render_branded_email",
    "_site",
    "all_footer_layouts",
    "apply_theme_state",
    "bp",
    "load_theme_states",
    "meetings_list_protips_resolved",
    "meetings_list_sidebar_links_resolved",
    "reset_theme_state",
    "save_theme_states",
    "snapshot_theme_state",
    "template_settings",
    "template_type_vars",
]
