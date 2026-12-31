Title: Run Book
Category: Operations
Order: 7
Slug: run-book
Icon: clipboard
Summary: Write down what keeps your fellowship's website and services running: procedures, the accounts you depend on, what they cost, and who can sign in to what.

Volunteers rotate. The run book is where admins write down what the next person
needs to know, so it isn't only in someone's head. Only admins see it.

The [demo](site:/demo/login-admin) has one filled in, under **Run Book** in the
sidebar.

!!! danger "It isn't a password manager"
    Never write a password in the run book. It isn't encrypted by itself: every
    admin can read it, and so can anyone with the server or an unencrypted
    backup. Keep passwords in a password manager such as Bitwarden or KeePassXC,
    and write in the run book where they are.

## Turn it on

Go to **Settings → Modules** and turn on **Run Book**. It then shows in the
sidebar for every admin.

## Procedures

A procedure is a set of steps to follow, with pictures. Every run book starts
with seven about TS Pro itself:

- Update TS Pro from the terminal
- How automatic updates work
- Manage the Docker containers
- Back up TS Pro
- Restore from a backup
- Use TS Pro Relay
- Use TS Pro Backup

The text in italics is a placeholder for what only your group knows. Fill it in,
and delete the procedures you don't need; they don't come back.

Under the list are outlines for three more: the website is down, a Zoom meeting
won't start, and a new admin takes over.

The text looks finished while you write it. Use the toolbar, or type Markdown,
which shows only where the caret is: `## ` starts a heading and `1. ` a numbered
list. Click a cell of a table to change it.

Earlier versions are kept. A procedure can also remind admins to check that it
is still right: choose **Mark as checked** once you have.

## Accounts

List every account your fellowship depends on: the domain name, hosting, Zoom,
the phone line, the bank. For each one, note:

- what it is for, and where to sign in
- where its password is kept, and when it was last changed
- whether it has two-factor authentication, with a row for each way to get a
  code, such as an authenticator app, a text message or backup codes
- where to get help
- who can sign in

An account gets the logo that goes with its name or its address by itself. Click
the icon beside the name to choose another. **Website** in the list opens its
sign-in page in a new tab.

### Who can sign in

- **Link existing user** lists the people already in the run book, your
  Intergroup members and your TS Pro users. Search by name, position or email
  address.
- **Someone new** is for anyone else: type their name, email address and phone
  number.
- **Remove** takes someone off the account. They stay in the run book.

### When a password changes

Choose **Mark password changed** on the account's page. Anyone who has left is
taken off. Everyone else shows as needing the new password until you choose
**Mark as given**.

## Services

Services are what you pay for and have to renew, such as the domain name, hosting
or insurance. Each one belongs to an account, and you add it on that account's
page with its date, its cost and what it is paid with. **Services** in the run
book lists them all, the next one first.

TS Pro emails a reminder ahead of the date and again on the day. Set **Remind** to
**Off** for one that renews by itself. Choose who gets the reminders under [Email Alerts](email-alerts.md). Until email is set up, reminders show
only in TS Pro admin.

## Payment methods

List the cards and the PayPal, Venmo, Cash App or Zelle accounts that pay for your
services, then choose one for each service under **Paid with**. When a card is
replaced, its page shows every service to update.

For a card, note its type, last four digits, expiration date, name and billing
address. TS Pro reminds you before it expires.

!!! warning "Only the last four digits"
    Never write a whole card number or its security code in the run book. TS Pro
    asks before it saves something that looks like one.

## People

People are the ones who can sign in to those accounts, and anyone else worth
calling, such as the landlord. They don't need a TS Pro account.

Add them from an account's page, or choose **Add a person** under **People** to
list someone before they go with an account. **Link existing user**
there fills in what TS Pro knows about an Intergroup member or a TS Pro user.

### When someone leaves

1. Open them under **People** and choose **Mark as left**.
2. Their page lists every account they can sign in to. Change each password, and
   mark it as you go.
3. If they have a TS Pro account, disable it.

What is still to do stays under **Needs attention** until it is done, together
with services that renew soon, cards that expire and procedures to check again.

## Find something

The search at the top of the run book's sidebar looks in all of its parts at
once, notes and the text of procedures included.

## Keep an offline copy

You need the run book most when the server is down. **Print offline copy** opens
all of it on one page, to print or to keep with **Download PDF**. Make a new one
when something important changes.

## Next steps

- [Email Alerts](email-alerts.md): choose who gets the reminders.
- [Backup &amp; Restore](backup-restore.md): what the restore procedure should cover.
