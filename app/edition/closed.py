# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the marathon edition leaves out of TS Pro. An address of a closed part
answers "not found", signed in or not. When a TS Pro release brings a new
module, add its route files here."""

from flask import abort, current_app, request

# Files in app/routes/ whose every address is closed.
_ROUTES = {
    "access_requests",
    "blog",
    "blog_blocks",
    "blog_taxonomy",
    "contact_form",
    "email_list",
    "email_list_import",
    "form_studio",
    "form_submissions",
    "intergroup",
    "libraries",
    "locations",
    "meeting_schedule",
    "meetings",
    "popups",
    "post_save",
    "posts",
    "readings",
    "recovery_contacts",
    "search_runbook",
    "stories",
    "template_saves",
    "templates",
    "wp_import",
    "zoom",
}
_MODULES = {"app.mcp", *(f"app.routes.{name}" for name in _ROUTES)}
_RUN_BOOK = "app.routes.runbook"  # its files all start with this

# Single addresses in files the edition uses: the website switch, the
# Fellowship website's overview and what only the modules above need.
_ENDPOINTS = {
    "main.fe_dashboard_customize",
    "main.fe_dashboard_order_save",
    "main.frontend_autohide_sidebar_save",
    "main.frontend_module_toggle",
    "main.help_contact_save",
    "main.reply_signature_save",
    "main.watchtower_rc_abuse_resolve",
    "main.watchtower_request",
    "main.watchtower_request_archive",
    "main.watchtower_request_delete",
    "main.watchtower_request_handled",
    "main.watchtower_request_unarchive",
    "main.watchtower_requests",
}

# In a closed file, but the text editors of every screen use it.
_OPEN = {"main.markdown_preview"}


def is_closed(endpoint):
    view = current_app.view_functions.get(endpoint or "")
    if view is None or endpoint in _OPEN:
        return False
    module = view.__module__
    return endpoint in _ENDPOINTS or module in _MODULES or module.startswith(_RUN_BOOK)


def _refuse():
    if is_closed(request.endpoint):
        abort(404)


def register(app):
    app.before_request(_refuse)
