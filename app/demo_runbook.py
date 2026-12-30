# SPDX-License-Identifier: AGPL-3.0-or-later
"""The demo's run book and the groups that get its email alerts, invented like
the rest of demo_seed.py. They are made again at each boot, with dates counted
from that day, so there is always something that needs attention."""

from datetime import datetime, time, timedelta

from .models import (
    AlertGroup,
    RunbookAccount,
    RunbookPage,
    RunbookPerson,
    RunbookRenewal,
    RunbookVersion,
    SiteSetting,
    User,
    db,
)
from .runbook import due, handover

MAIL = "meridianrecovery.example"
VAULT = "Password manager, folder "

# key: name, role, phone, address before the @, notes, has left
PEOPLE = {
    "alex": ("Alex Rivera", "Webservant", "+1 (555) 016-3005", "webservant", "", False),
    "jordan": ("Jordan P.", "Chair", "+1 (555) 016-3001", "chair", "", False),
    "casey": ("Casey L.", "Secretary", "+1 (555) 016-3003", "secretary", "Has the key to the PO box.", False),
    "morgan": ("Morgan S.", "Treasurer", "+1 (555) 016-3004", "treasurer", "", False),
    "priya": ("Priya N.", "Zoom host coordinator", "+1 (555) 016-4004", "events", "", False),
    "robin": ("Robin T.", "Former webservant", "+1 (555) 016-4010", "robin", "", True),
    "dana": (
        "Dana W.",
        "Building manager, Meridian Community Center",
        "+1 (555) 016-7100",
        "",
        "Call for the heating, the front door and the parking lot. Weekdays 8 to 4.",
        False,
    ),
}

# name, purpose, link, signs in as, password kept in, two-factor, support,
# password last changed (days ago), who can sign in
ACCOUNTS = (
    (
        "Domain name",
        f"The address of the website and our email, {MAIL}",
        "https://registrar.example/login",
        f"webservant@{MAIL}",
        VAULT + "Website",
        "Authenticator app of the webservant and the chair",
        "Chat on their site, around the clock. Customer number 40218.",
        412,
        ("alex", "jordan", "robin"),
    ),
    (
        "Web hosting",
        "The server TS Pro runs on",
        "https://hosting.example/console",
        f"webservant@{MAIL}",
        VAULT + "Website",
        "Authenticator app of the webservant",
        "support@hosting.example, answers within a day",
        95,
        ("alex", "robin"),
    ),
    (
        "Off-site backups",
        "TS Pro Backup, on a second server",
        "https://backup.meridianrecovery.example",
        "meridian",
        VAULT + "Website",
        "",
        "",
        95,
        ("alex", "jordan"),
    ),
    (
        "Zoom",
        "All online meetings",
        "https://zoom.us/signin",
        f"zoom@{MAIL}",
        VAULT + "Meetings",
        "Email, shown under Zoom Accounts",
        "https://support.zoom.com",
        6,
        ("alex", "casey", "priya"),
    ),
    (
        "Email sending",
        "Sends the emails of TS Pro and the email list",
        "https://mail.example",
        f"webservant@{MAIL}",
        VAULT + "Website",
        "Authenticator app of the webservant",
        "",
        230,
        ("alex",),
    ),
    (
        "Phone line",
        "The helpline and its voicemail",
        "https://phone.example",
        f"secretary@{MAIL}",
        VAULT + "Office",
        "Text message to the secretary",
        "+1 (555) 016-9000",
        160,
        ("casey", "jordan"),
    ),
    (
        "Bank",
        "The Seventh Tradition account",
        "https://bank.example",
        "Each signer has a login of their own",
        "Each signer keeps their own",
        "Bank app on each signer's phone",
        "The branch on Lighthouse Ave",
        None,
        ("morgan", "jordan"),
    ),
)

# account: name, due in days, every so many months, remind days before, cost, notes
RENEWALS = {
    "Domain name": [
        (MAIL, 19, 12, 30, "$18 a year", "Renews by itself while the card on file is valid."),
        ("Card on file expires", 78, 0, 45, "", "Ask the treasurer for the new card."),
    ],
    "Web hosting": [("Server plan", 143, 12, 30, "$96 a year", "")],
    "Zoom": [("Zoom plan, 3 licenses", 204, 12, 45, "$480 a year", "Check first how many we still use.")],
    "Phone line": [("Helpline number", 61, 12, 30, "$60 a year", "")],
    "Bank": [("Liability insurance", 112, 12, 60, "$310 a year", "The community center asks for a copy.")],
}

# title, section, pinned, last checked (days ago), body
PAGES = (
    (
        "The website is down",
        "Emergencies",
        True,
        40,
        """## Is it down for everyone?

1. Open the site on a phone with Wi-Fi turned off.
2. If it opens there, the problem is your own connection.

## Who to call first

- **Alex Rivera**, webservant: +1 (555) 016-3005
- The hosting company: support@hosting.example. The customer number is under Accounts, Web hosting.

## Restart it

1. Sign in to the server. Alex and Jordan have access.
2. Go to the folder of TS Pro: `cd /opt/tspro`
3. See what is running: `docker compose ps`
4. Restart it: `docker compose up -d`
5. If it stops again, read why: `docker compose logs --tail 100`

## Tell people

Casey sends a message to the email list, and changes the greeting on the helpline.
""",
    ),
    (
        "Restore from a backup",
        "Emergencies",
        False,
        400,
        """## Where the backups are

- On our backup server, every night. See Accounts, Off-site backups.
- A copy on the treasurer's USB stick, made each quarter.

## Restore

1. Start TS Pro on a new server.
2. Sign in as an admin.
3. Choose the newest backup under **Backups** and restore it.
4. Check the meetings, the website and that people can sign in.

Try this once a year on another server, then choose **Mark as checked**.
""",
    ),
    (
        "A Zoom meeting won't start",
        "Meetings",
        False,
        75,
        """## Check first

1. Is another meeting still running on the same Zoom account? It has to end first.
2. Does the host have the right account? It is on the meeting's page in TS Pro admin.

## The account wants a code

Open **Zoom Accounts** in TS Pro admin and choose **Retrieve the code**. It comes within a minute.

## Nobody can get in

1. Post the spare room's link in the website's alert bar.
2. Call Priya, the Zoom host coordinator: +1 (555) 016-4004
""",
    ),
    (
        "Open the community center",
        "Meetings",
        False,
        130,
        """1. The front door opens with the key from the lockbox. Ask Dana for the combination.
2. The light switches are behind the coat rack.
3. Set the heating to 68, and back to 60 when you leave.
4. Take the sign outside, with the arrow toward the ramp.

If something is broken, call Dana W., the building manager: +1 (555) 016-7100
""",
    ),
    (
        "Hand over a service position",
        "Service positions",
        False,
        20,
        """1. Open the person who leaves under **People**, and choose **Mark as left**.
2. Their page lists the accounts they can sign in to. Change those passwords one by one, and mark each.
3. Add the new person, and tick the accounts they need.
4. Give them the new passwords through the password manager.
5. Print a new offline copy for the binder in the office.
""",
    ),
)

# name, its TS Pro users, other addresses
GROUPS = (
    ("Public information", ("editor",), f"chair@{MAIL}"),
    ("Technical", ("admin",), ""),
)
# Which alert goes to which group; the rest go to every admin.
GOES_TO = {
    "Public information": ("contact_form_to", "submission_to", "story_form_to"),
    "Technical": ("backup_alert_to", "storage_alert_to"),
}


def _clear():
    """What an earlier boot made. Row by row, so what hangs on it goes too."""
    for model in (RunbookPage, RunbookAccount, RunbookPerson):
        for row in model.query:
            db.session.delete(row)
    db.session.flush()


def _seed_people():
    rows = {}
    for key, (name, role, phone, box, notes, has_left) in PEOPLE.items():
        email = f"{box}@{MAIL}" if box else ""
        rows[key] = RunbookPerson(
            name=name, role=role, phone=phone, email=email, notes=notes, has_left=has_left
        )
    db.session.add_all(rows.values())
    return rows


def _seed_accounts(people, today):
    fields = ("name", "purpose", "url", "login", "kept_in", "second_factor", "support")
    for *texts, changed, who in ACCOUNTS:
        account = RunbookAccount(**dict(zip(fields, texts, strict=True)))
        account.people = [people[key] for key in who]
        for name, days, every, remind, cost, notes in RENEWALS.get(account.name, ()):
            account.renewals.append(
                RunbookRenewal(
                    name=name,
                    due_on=today + timedelta(days=days),
                    every_months=every,
                    remind_days=remind,
                    cost=cost,
                    notes=notes,
                )
            )
        db.session.add(account)
        if account.name == "Zoom":  # changed by the webservant; the others need it
            handover.change(account, today - timedelta(days=changed), by=people["alex"].email)
            handover.given(account, people["casey"])
        elif changed is not None:
            account.changed_on = today - timedelta(days=changed)


def _seed_pages(today):
    for title, section, pinned, checked, body in PAGES:
        day = today - timedelta(days=checked)
        page = RunbookPage(title=title, section=section, body=body, is_pinned=pinned)
        page.checked_on, page.checked_by = day, "Alex Rivera"
        saved = datetime.combine(day, time(18))
        page.versions = [RunbookVersion(title=title, body=body, saved_at=saved, saved_by="Alex Rivera")]
        db.session.add(page)


def _seed_groups(site):
    if AlertGroup.query.count():
        return
    for name, users, addresses in GROUPS:
        group = AlertGroup(name=name, addresses=addresses or None)
        group.users = User.query.filter(User.username.in_(users)).all()
        db.session.add(group)
        db.session.flush()
        for field in GOES_TO[name]:
            setattr(site, field, f"group:{group.id}")


def seed():
    site = SiteSetting.query.first()
    today = due.today(site)
    site.runbook_enabled = True
    _clear()
    _seed_accounts(_seed_people(), today)
    _seed_pages(today)
    _seed_groups(site)
    db.session.commit()
