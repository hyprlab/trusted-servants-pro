# SPDX-License-Identifier: AGPL-3.0-or-later
"""The app's blueprints, and which of them are exempt from form CSRF."""

from .config import csrf


def register_blueprints(app):
    from ..auth import bp as auth_bp
    from ..frontend import bp as frontend_bp
    from ..routes import bp as main_bp
    from ..routes import frontend_sync_bp, public_bp, restore_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(public_bp)
    app.register_blueprint(frontend_bp)
    app.register_blueprint(restore_bp)
    app.register_blueprint(frontend_sync_bp)
    # Inbound remote-restore + frontend-sync APIs are authenticated by a
    # shared token, not a session cookie — exempt the whole blueprints from
    # form-CSRF.
    csrf.exempt(restore_bp)
    csrf.exempt(frontend_sync_bp)
    # Built-in MCP server: bearer-token JSON-RPC, so no form CSRF. Its
    # changes are posted to the admin routes inside the app, with CSRF.
    # The page builder (app/builder_routes.py) and its site runtime.
    from ..builder_routes import bp as builder_bp
    from ..builder_routes import runtime_bp as builder_runtime_bp

    app.register_blueprint(builder_bp)
    app.register_blueprint(builder_runtime_bp)
    # The Marathon website (app/marathons/), which takes the public side's
    # place when it is the one turned on.
    from ..marathons.blueprint import bp as marathons_bp

    app.register_blueprint(marathons_bp)
    from ..mcp import bp as mcp_bp

    app.register_blueprint(mcp_bp)
    csrf.exempt(mcp_bp)
