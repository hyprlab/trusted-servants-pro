# SPDX-License-Identifier: AGPL-3.0-or-later
"""Outlines a new procedure can start from. The text of each is a file in
``outlines/``, named after its key. What only the group knows is a line to
fill in, in italics. Every run book starts with the included ones as
procedures of its own."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from ..models import RunbookPage, RunbookVersion, SiteSetting, db


@dataclass(frozen=True)
class Starter:
    key: str
    title: str
    section: str
    included: bool = False

    @property
    def body(self):
        return (Path(__file__).parent / "outlines" / f"{self.key}.md").read_text(encoding="utf-8")


STARTERS = (
    Starter("site-down", "The website is down", "Emergencies"),
    Starter("restore", "Restore from a backup", "Emergencies", included=True),
    Starter("zoom", "A Zoom meeting won't start", "Meetings"),
    Starter("new-admin", "A new admin takes over", "Service positions"),
    Starter("update", "Update TS Pro from the terminal", "TS Pro", included=True),
    Starter("auto-updates", "How automatic updates work", "TS Pro", included=True),
    Starter("containers", "Manage the Docker containers", "TS Pro", included=True),
    Starter("backups", "Back up TS Pro", "TS Pro", included=True),
    Starter("relay", "Use TS Pro Relay", "TS Pro", included=True),
    Starter("tspro-backup", "Use TS Pro Backup", "TS Pro", included=True),
)
BY_KEY = {s.key: s for s in STARTERS}


def add_included():
    """Put the included ones in a run book that is on, once: one that is
    deleted later stays away. The first worker to set the flag does it."""
    waiting = SiteSetting.query.filter_by(runbook_enabled=True, runbook_seeded=False)
    if not waiting.update({"runbook_seeded": True}):
        db.session.rollback()
        return
    have = {title.lower() for (title,) in db.session.query(RunbookPage.title)}
    for s in STARTERS:
        if s.included and s.title.lower() not in have:
            text = s.body.strip()
            page = RunbookPage(title=s.title, section=s.section, body=text, checked_on=date.today())
            page.versions.append(RunbookVersion(title=s.title, body=text, saved_by="TS Pro"))
            db.session.add(page)
    db.session.commit()
