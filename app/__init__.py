# SPDX-License-Identifier: AGPL-3.0-or-later
"""The app factory. create_app() runs the setup steps in app/setup/ in a
fixed order; keep it."""

from flask import Flask

from .migrate_sqlite import _migrate_sqlite
from .models import db
from .setup.blueprints import register_blueprints
from .setup.config import configure, csrf, load_user, login_manager
from .setup.data_migrations import _backfill_media
from .setup.database import one_at_a_time
from .setup.errors import register_error_handlers
from .setup.filters import register_filters
from .setup.proxy import trust_proxies
from .setup.request_hooks import register_request_gates, register_security_headers
from .setup.startup import prepare_database, start_background_jobs
from .setup.template_globals import register_template_globals

# Kept importable from here: the database and the extensions (``from . import
# db``), and the two boot steps the routes run again (``from . import
# _backfill_media, _migrate_sqlite``).
__all__ = ["_backfill_media", "_migrate_sqlite", "create_app", "csrf", "db", "login_manager"]


def create_app():
    app = Flask(__name__, instance_relative_config=False)
    # Accept URLs with or without a trailing slash. Werkzeug's
    # default behaviour 404s ``/foo/`` when the route was declared
    # as ``/foo`` (and vice-versa) — flipping this once on the URL
    # map relaxes the rule globally so external links / typos with
    # a stray trailing slash still resolve. Routes that need to
    # enforce one form can override per-rule via ``strict_slashes``
    # on the decorator.
    app.url_map.strict_slashes = False

    trust_proxies(app)
    configure(app)
    register_filters(app)

    from .crypto import init_fernet

    init_fernet(app)

    # >>> TSP demo overlay (branch: demo, keep on merge, not on main) >>>
    # Before the request gates below: the per-session before_request has to
    # run first, so the database path is set before anything reads it.
    from . import demo

    if demo.enabled():
        from . import product

        demo.install(app)
        product.register(app)
    # <<< TSP demo overlay <<<

    login_manager.user_loader(load_user)
    register_blueprints(app)
    register_request_gates(app)

    # Cache-bust token (?v=) on image + static asset URLs. See app/imgcache.py.
    from . import imgcache

    imgcache.register(app)

    register_security_headers(app)
    with one_at_a_time(app):
        prepare_database(app)
        start_background_jobs(app)
    register_template_globals(app)
    register_error_handlers(app)

    return app
