# SPDX-License-Identifier: AGPL-3.0-or-later
"""The two-factor secret someone is setting up, which isn't on their account
yet. It waits in the session, encrypted: Flask signs its session cookie but
doesn't hide what is in it."""

from flask import session

from ..crypto import decrypt, encrypt

# One for the page at sign-in, one for Settings > Your Access, and one there
# for replacing an authenticator, held only once the password was right.
WIZARD = "mfa_setup_wizard_secret"
SETTINGS = "mfa_setup_secret"
REPLACEMENT = "mfa_replacement_secret"


def hold(key, secret):
    session[key] = encrypt(secret).decode("ascii")


def held(key):
    """The secret, or an empty string when there is none."""
    return decrypt(session.get(key))


def drop(key):
    session.pop(key, None)
