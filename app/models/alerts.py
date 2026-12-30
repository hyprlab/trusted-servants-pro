# SPDX-License-Identifier: AGPL-3.0-or-later
"""The groups of people that alert emails go to (app/alerts.py)."""

from .base import db

alert_group_users = db.Table(
    "alert_group_user",
    db.Column("group_id", db.Integer, db.ForeignKey("alert_group.id", ondelete="CASCADE"), primary_key=True),
    db.Column("user_id", db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), primary_key=True),
)


class AlertGroup(db.Model):
    """People who get the same alerts, such as Technical: TS Pro users, and
    addresses of people who have no account."""

    __tablename__ = "alert_group"
    # A deleted group's id isn't used again: an alert may still name it.
    __table_args__ = {"sqlite_autoincrement": True}

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(60), nullable=False)
    addresses = db.Column(db.Text)  # comma-separated
    users = db.relationship("User", secondary=alert_group_users, backref="alert_groups", order_by="User.id")

    def emails(self):
        return [u.email for u in self.users if u.email and not u.disabled] + [
            a for a in (self.addresses or "").split(",") if a
        ]
