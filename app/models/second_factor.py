# SPDX-License-Identifier: AGPL-3.0-or-later
"""Two-factor sign-in, for a TS Pro user and for a fellowship account alike."""

import json

from .base import db


class SecondFactor:
    """A second factor from any standard authenticator app (TOTP).

    ``mfa_required`` is the master switch: set by an admin, by default on new
    admin accounts, and by enrolling. ``mfa_enabled`` says the account has
    enrolled, so a secret is stored. One that is required but not enrolled is
    shown a setup page at its next sign-in.

    The secret is stored encrypted. Recovery codes are a JSON list of
    single-use SHA-256 hashes; the codes themselves are shown once."""

    mfa_required = db.Column(db.Boolean, nullable=False, default=False)
    mfa_enabled = db.Column(db.Boolean, nullable=False, default=False)
    mfa_secret_enc = db.Column(db.LargeBinary)
    mfa_recovery_codes_json = db.Column(db.Text)

    def mfa_active(self):
        """Whether signing in asks for a code. A stale secret never does once
        the requirement is cleared."""
        return bool(self.mfa_required and self.mfa_enabled and self.mfa_secret_enc)

    def mfa_setup_pending(self):
        """Whether two-factor is required but not set up yet."""
        return bool(self.mfa_required and not (self.mfa_enabled and self.mfa_secret_enc))

    def enroll_mfa(self, secret_b32):
        """Turn two-factor on with this secret and return fresh recovery
        codes in plain text, to be shown exactly once."""
        from ..crypto import encrypt

        self.mfa_secret_enc = encrypt(secret_b32)
        self.mfa_enabled = True
        self.mfa_required = True
        return self.new_recovery_codes()

    def new_recovery_codes(self):
        """A fresh set in plain text; the old ones stop working."""
        from .. import totp

        codes = totp.generate_recovery_codes()
        self.mfa_recovery_codes_json = json.dumps(totp.hash_recovery_codes(codes))
        return codes

    def clear_mfa(self):
        """Turn two-factor off: requirement, enrolment, secret and codes."""
        self.forget_authenticator()
        self.mfa_required = False

    def forget_authenticator(self):
        """Drop the enrolment, secret and codes. An account that must use
        two-factor sets it up again at its next sign-in."""
        self.mfa_enabled = False
        self.mfa_secret_enc = None
        self.mfa_recovery_codes_json = None

    def _recovery_hashes(self):
        try:
            return json.loads(self.mfa_recovery_codes_json or "[]")
        except (ValueError, TypeError):
            return []

    def recovery_codes_left(self):
        return len(self._recovery_hashes())

    def check_second_factor(self, code):
        """What a code is: ``"app"`` for the one the authenticator app shows,
        ``"recovery"`` for an unused recovery code, or ``""``. A recovery code
        is used up; the caller commits."""
        from .. import totp
        from ..crypto import decrypt

        if totp.verify(decrypt(self.mfa_secret_enc), code):
            return "app"
        hashes, given = self._recovery_hashes(), totp.hash_recovery_code(code)
        if given not in hashes:
            return ""
        hashes.remove(given)
        self.mfa_recovery_codes_json = json.dumps(hashes)
        return "recovery"
