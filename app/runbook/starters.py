# SPDX-License-Identifier: AGPL-3.0-or-later
"""Outlines a new procedure can start from. What only the group knows is a
line to fill in."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Starter:
    key: str
    title: str
    section: str
    body: str


STARTERS = (
    Starter(
        "site-down",
        "The website is down",
        "Emergencies",
        """## Is it down for everyone?

1. Open the site on a phone with Wi-Fi turned off.
2. If it opens there, the problem is your own connection.

## Who to call first

- The person who looks after the server: *name and phone number*
- The company that hosts it: *name, support address and customer number*

## Restart it

1. Sign in to the server. *Say how, and who has access.*
2. Go to the folder of TS Pro: `cd /opt/tspro`
3. See what is running: `docker compose ps`
4. Restart it: `docker compose up -d`
5. If it stops again, read why: `docker compose logs --tail 100`

## If the server itself doesn't answer

*Say how to restart it in the hosting company's control panel.*

## Tell people

*Who to tell, and where: the email list, the phone line, social media.*
""",
    ),
    Starter(
        "restore",
        "Restore from a backup",
        "Emergencies",
        """## Where the backups are

- *The backup targets in TS Pro admin, under Backups*
- *Any copy that is kept somewhere else*

## Before you start

- A restore replaces what is there now. Export what is left first, under **Settings, Data**.
- You need the backup's passphrase or key. *Say where it is kept.*

## Restore

1. Start TS Pro on a server. *Say which one.*
2. Sign in as an admin.
3. Restore the backup under **Backups**, or upload an export under **Settings, Data**.
4. Check the meetings, the website and that people can sign in.

## Last tried

*Try this once a year on another server, and write the date here.*
""",
    ),
    Starter(
        "zoom",
        "A Zoom meeting won't start",
        "Meetings",
        """## Check first

1. Is another meeting still running on the same Zoom account? It has to end first.
2. Does the host have the right account? It is on the meeting's page in TS Pro admin.

## The account wants a code

*Say where Zoom's sign-in codes go, and who can read them.*

## Nobody can get in

1. Tell the meeting, by *phone, text or the website's alert bar*.
2. Open the spare room: *its link*.
3. Call *the Zoom host coordinator*.
""",
    ),
    Starter(
        "new-admin",
        "A new admin takes over",
        "Service positions",
        """## Before the old one leaves

1. Open the old admin under **People** in the run book, choose **Mark as left** and go through their accounts together.
2. Sit together once for each account, and sign in with the new person's details.

## For the new admin

1. Make their TS Pro account an admin, under **Settings, Users**. Turn on two-factor for it.
2. Give them access to the password manager. *Say who can.*
3. Add them to the groups under **Settings, Email Alerts**.
4. Print a new offline copy of the run book for them.

## Afterwards

- Change the passwords the old admin knew. They are listed with the old admin under **People**.
- Disable the old admin's TS Pro account.
""",
    ),
)
BY_KEY = {s.key: s for s in STARTERS}
