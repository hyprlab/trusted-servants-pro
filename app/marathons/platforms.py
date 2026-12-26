# SPDX-License-Identifier: AGPL-3.0-or-later
"""What online marathons are held on: Zoom, Google Meet, Microsoft Teams,
Discord, Room or anything else with a link. A link mostly says so itself;
where it doesn't, the group's own choice counts."""

import re
from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Platform:
    key: str
    name: str  # "" when it is none of the ones known here
    link: str  # what its link is called
    example: str
    hosts: tuple = ()  # with the hosts below them; "g.co/meet" is one path of a host
    path: str = ""  # what the path of a link looks like on a server of one's own
    fields: tuple = ()  # what goes with the link, by the end of its column's name
    help: str = "One tap to join. Paste the whole link."

    @property
    def on(self):
        """ " on Zoom", for after "Join"."""
        return f" on {self.name}" if self.name else ""

    @property
    def matching(self):
        """For online.js, which picks the platform as a link is pasted."""
        return {"hosts": self.hosts, "path": self.path}


ZOOM = Platform(
    "zoom",
    "Zoom",
    "Zoom link",
    "https://zoom.us/j/123456789",
    ("zoom.us", "zoomgov.com", "zoom.com"),
    fields=("id", "passcode", "phone"),
)
OTHER = Platform(
    "other", "", "Meeting link", "https://example.org/meeting", fields=("id", "passcode", "phone")
)
PLATFORMS = (
    ZOOM,
    Platform(
        "meet",
        "Google Meet",
        "Google Meet link",
        "https://meet.google.com/abc-defg-hij",
        ("meet.google.com", "g.co/meet"),
        fields=("phone",),
    ),
    Platform(
        "teams",
        "Microsoft Teams",
        "Teams link",
        "https://teams.microsoft.com/meet/123456789",
        ("teams.microsoft.com", "teams.live.com", "teams.microsoft.us", "teams.cloud.microsoft"),
        fields=("id", "passcode", "phone"),
    ),
    Platform(
        "discord",
        "Discord",
        "Discord invite link",
        "https://discord.gg/abcdefg",
        ("discord.gg", "discord.com", "discordapp.com"),
        help="An invite that doesn't expire, to the server or the voice channel.",
    ),
    Platform(
        "room",
        "Room",
        "Room link",
        "https://room.example.org/j/1234567890",
        path=r"^/j/\d{10}/?$",
        fields=("id", "passcode"),
    ),
    OTHER,
)
BY_KEY = {p.key: p for p in PLATFORMS}
EXTRAS = ("id", "passcode", "phone")

# A link to one of them without https:// in front, for text that is pasted.
BARE = r"\b(?:[\w-]+\.)*(?:{})/[^\s<>]+|\b(?:[\w-]+\.)+[a-z]{{2,}}/j/\d{{9,11}}\b[^\s<>]*".format(
    "|".join(re.escape(h) for p in PLATFORMS for h in p.hosts)
)


def _host(url):
    try:
        return (urlsplit(url or "").hostname or "").lower()
    except ValueError:
        return ""


def _is_at(url, place):
    """Whether a link leads to a host or one below it, and to its path."""
    host, _, path = place.partition("/")
    mine = _host(url)
    return (mine == host or mine.endswith(f".{host}")) and (
        not path or urlsplit(url).path.lower().startswith(f"/{path}")
    )


def known(url):
    """The platform whose address a link has, or None."""
    return next((p for p in PLATFORMS if any(_is_at(url, h) for h in p.hosts)), None)


def _by_path(url):
    if not _host(url):
        return None
    return next((p for p in PLATFORMS if p.path and re.match(p.path, urlsplit(url).path)), None)


def of(url, chosen=""):
    """What a marathon is held on, from its link and what the group chose."""
    return known(url) or BY_KEY.get(chosen or "") or _by_path(url) or OTHER


def of_meeting(meeting):
    """The same for one meeting, which can have a link of its own."""
    marathon = meeting.marathon
    usual = marathon.held_on
    if not meeting.online_url:
        return usual
    same_place = _host(meeting.online_url) == _host(marathon.online_url)
    return known(meeting.online_url) or (usual if same_place else _by_path(meeting.online_url) or OTHER)


def settle(values, form):
    """Set the platform in the values of a form that has it, and clear what
    it has no use for, such as a Zoom ID left behind."""
    if "platform" not in form:
        return
    found = of(values.get("online_url"), form["platform"])
    values["platform"] = found.key
    for extra in EXTRAS:
        if extra not in found.fields:
            values[f"online_{extra}"] = ""
