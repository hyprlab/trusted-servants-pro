# SPDX-License-Identifier: AGPL-3.0-or-later
"""The ``auth`` blueprint, which the modules of this package add their routes to."""

from flask import Blueprint

bp = Blueprint("auth", __name__, url_prefix="/tspro/auth")
