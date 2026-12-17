# SPDX-License-Identifier: AGPL-3.0-or-later
"""The ``auth`` blueprint: signing in and out, two-factor sign-in, password
reset and user management, one module per concern. Importing the package
registers every route on ``bp``."""

from . import login, mfa, password_reset, user_access, users  # noqa: F401  (registers the routes)
from .blueprint import bp
from .lockout import currently_locked_usernames, user_lockout_expires_in
from .login import _verify_turnstile
from .password_reset import send_existing_account_help
from .policy import ROLE_LABELS, is_email_username

# Kept importable from ``app.auth``: the names other modules import from it.
__all__ = [
    "ROLE_LABELS",
    "_verify_turnstile",
    "bp",
    "currently_locked_usernames",
    "is_email_username",
    "send_existing_account_help",
    "user_lockout_expires_in",
]
