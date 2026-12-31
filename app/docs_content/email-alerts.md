Title: Email Alerts
Category: Configuration
Order: 3
Slug: email-alerts
Icon: bell
Summary: Choose who gets each email TS Pro sends to the people who run it, with groups such as Public information and Technical, and a switch for each email.

TS Pro emails the people who run it when something needs them: a new contact
message, a request for access, a backup that failed. **Settings → Email Alerts**
is where you choose who gets which email.

!!! note "Set up email first"
    Nothing is sent until outgoing email works. Set it up under **Settings →
    Domain / Email**. If your host blocks SMTP, use the
    [Email Relay](email-relay.md).

## Make groups

A group is people who get the same emails, such as **Public information** or
**Technical**.

1. Go to **Settings → Email Alerts** and choose **Add a group**.
2. Give it a name.
3. Tick the people with a TS Pro account, and type the addresses of anyone else,
   or of a shared mailbox.

Someone can be in several groups. **Admins** is always there: it is every admin
whose account isn't disabled.

## Choose who gets what

| Email | When it is sent |
| --- | --- |
| Access requests | Someone asks for an account on the login screen |
| Contact form | A message comes in from the website |
| Announcements and events | A visitor submits one to review |
| Stories | A visitor submits a story to review |
| Recovery contacts | There is a new entry or an update request to review |
| Your own forms | Someone fills in the form |
| Backup failed | A scheduled backup stops working |
| Storage is nearly full | The data volume or the server's disk reaches 85% |
| Renewals coming up | A service in the [Run Book](run-book.md) renews or a card expires soon, and again on the day |

Each email goes to the groups you choose, to addresses you type, or both. Someone
who is in two of them gets one email. With nobody chosen, the line under an email
says who gets it instead. Access requests and your own forms then go to nobody.

The switch beside an email stops it for everyone. What was sent in is still in
TS Pro.

Emails to visitors, and to people about their own account, aren't in the list.

## Next steps

- [Email Relay](email-relay.md): send mail when your host blocks SMTP.
- [Run Book](run-book.md): keep track of renewals and who can sign in to what.
- [Disk Space &amp; Housekeeping](disk-space.md): what to do when storage fills up.
