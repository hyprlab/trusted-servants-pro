# SPDX-License-Identifier: AGPL-3.0-or-later
"""Outlines a new procedure can start from. The text of each is a file in
``outlines/``, named after its key. What only the group knows is a line to
fill in, in italics."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Starter:
    key: str
    title: str
    section: str

    @property
    def body(self):
        return (Path(__file__).parent / "outlines" / f"{self.key}.md").read_text(encoding="utf-8")


STARTERS = (
    Starter("site-down", "The website is down", "Emergencies"),
    Starter("restore", "Restore from a backup", "Emergencies"),
    Starter("zoom", "A Zoom meeting won't start", "Meetings"),
    Starter("new-admin", "A new admin takes over", "Service positions"),
    Starter("update", "Update TS Pro from the terminal", "TS Pro"),
    Starter("auto-updates", "How automatic updates work", "TS Pro"),
    Starter("containers", "Manage the Docker containers", "TS Pro"),
    Starter("backups", "Back up TS Pro", "TS Pro"),
    Starter("relay", "Use TS Pro Relay", "TS Pro"),
    Starter("tspro-backup", "Use TS Pro Backup", "TS Pro"),
)
BY_KEY = {s.key: s for s in STARTERS}
