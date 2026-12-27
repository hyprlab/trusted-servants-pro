# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Flask-SQLAlchemy object every model module builds on, and how a column
with a JSON object is read."""

import json

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def load_settings(raw):
    """A column with a JSON object, as a dict: {} when it can't be read."""
    try:
        data = json.loads(raw) if raw else {}
    except (ValueError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}
