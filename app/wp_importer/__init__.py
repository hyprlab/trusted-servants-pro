# SPDX-License-Identifier: AGPL-3.0-or-later
"""WordPress post importer — REST or CSV → Stories / Announcements / Events / Blog.

The package's modules follow the wizard's stages: ``fetch`` and
``csv_source`` read the posts, ``stash`` keeps them between steps,
``acf`` and ``fields`` map custom fields, ``apply`` plans and commits,
``images`` downloads images, all through ``net.safe_get``.

Wizard flow (driven by routes in app/routes/wp_import.py and templates in
templates/wp_import_*):

  1. Source pick → admin chooses REST (URL + user + app password) or CSV.
  2. Connect / parse → posts + categories + tags normalized into one
     shape and written to a stash JSON keyed by an opaque token. The
     stash lives in ``$TSP_DATA_DIR/wp_import/<token>.json`` so it
     survives gunicorn worker churn within a single boot.
  3. Map → admin assigns each post (or all posts in a category) to one
     of stories / announcements / events / blog / skip. The mapping is
     saved back into the stash.
  4. Dry run → ``compile_plan`` walks the saved mapping and resolves
     per-target slug uniqueness, so the preview names exactly which
     rows would be created vs. skipped vs. blocked by a slug clash. It
     also reports how many BlogCategory / BlogTag rows would be auto-
     created (matching by slug + name first; net-new rows added when
     no match).
  5. Commit → ``apply_plan(dry_run=False)`` creates the rows + downloads
     featured images via ``download_image_to_uploads`` (with sha256
     dedupe through MediaItem) + materializes BlogCategory / BlogTag
     rows for each WP category / tag a blog-targeted post carries.
     Stash is deleted on success.

Post body is stored as the WP-rendered HTML — the rendered Stories /
Announcements / Events / Blog templates already pass body through the
``markdown`` Jinja filter, which routes HTML through bleach with the
SAFE_RICH_TAGS allowlist. So WP HTML round-trips through to the public
site without a separate HTML→Markdown pass.
"""

from .acf import discover_fields, suggest_mapping
from .apply import apply_plan, compile_plan
from .csv_source import parse_csv
from .fetch import fetch_wp
from .fields import (
    ACF_DATE_ALIASES,
    ACF_FIELD_ALIASES,
    ACF_TIME_ALIASES,
    COMMIT_CHUNK_SIZE,
    MAX_FETCH_POSTS,
    TARGET_FIELDS,
    TARGET_LABELS,
    TARGETS,
)
from .images import _download_image_full, download_image_to_uploads, rewrite_inline_images
from .net import DEFAULT_TIMEOUT, IMAGE_MAX_BYTES, USER_AGENT, UnsafeFetchError, safe_get
from .stash import new_token, stash_delete, stash_load, stash_purge_old, stash_save

__all__ = [
    "ACF_DATE_ALIASES",
    "ACF_FIELD_ALIASES",
    "ACF_TIME_ALIASES",
    "COMMIT_CHUNK_SIZE",
    "DEFAULT_TIMEOUT",
    "IMAGE_MAX_BYTES",
    "MAX_FETCH_POSTS",
    "TARGETS",
    "TARGET_FIELDS",
    "TARGET_LABELS",
    "USER_AGENT",
    "UnsafeFetchError",
    "_download_image_full",
    "apply_plan",
    "compile_plan",
    "discover_fields",
    "download_image_to_uploads",
    "fetch_wp",
    "new_token",
    "parse_csv",
    "rewrite_inline_images",
    "safe_get",
    "stash_delete",
    "stash_load",
    "stash_purge_old",
    "stash_save",
    "suggest_mapping",
]
