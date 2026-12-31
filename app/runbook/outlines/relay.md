*Fill in the text in italics. It is a placeholder for what only your group knows. Delete this line when you are done.*

TS Pro Relay sends the email of TS Pro. Many hosting companies, such as DigitalOcean, block the ports email is sent through. TS Pro hands its messages to the relay over HTTPS instead, and the relay, on a server that may send email, passes them to the mail server.

- The relay is at: *https://relay.example.org*
- It runs on: *which server, in which folder, and who can sign in to it*
- The mail server it uses: *name of the email provider*
- Who can sign in to the relay: *names*. The passwords are in the password manager.

## See whether an email was sent

1. Sign in to the relay and open **Transaction Log**.
2. Choose **Sent**, **Failed**, **Unauthorized** or **Rate limited** to see only those.
3. The reason for a failure is in the column **Detail**. It is only shown here, not in TS Pro.

**Sent** means the mail server took it. If it didn't arrive, look in the spam folder and in the email provider's own log. The times are in UTC.

## Connect TS Pro to it

1. In the relay, open **API key**, show the key and copy it.
2. In TS Pro admin, go to **Settings, Domain / Email**.
3. Set **Sending method** to **API relay (HTTPS)**.
4. Enter the **Relay URL** and the **Relay API key**.
5. Enter the **From email**. The relay may only allow certain senders: they are under **SMTP delivery, Allowed From**.
6. Choose **Save Email Settings**, then **Test connection** and **Send Test**.

## The mail server's password changed

1. In the relay, open **SMTP delivery**.
2. Enter the new password and choose **Save SMTP settings**.
3. Open **Send a test** and send one to yourself.

## Change the API key

Do this when someone who knew it leaves.

1. In the relay, open **API key** and choose **Generate new key**. The old one stops working at once, and TS Pro can't send email until the next steps are done.
2. Copy the new key.
3. Enter it in TS Pro admin under **Settings, Domain / Email**, save, and choose **Send Test**.

## If no email goes out

1. In TS Pro admin: **Settings, Domain / Email, Test connection**.
2. If the relay doesn't answer, open its address in a browser with `/healthz` at the end. If that fails too, see below.
3. **Unauthorized** in the log: the API key in TS Pro isn't the relay's. Copy it again.
4. **Rate limited**: more than 60 messages in an hour. Raise `RELAY_SEND_PER_HOUR` in the relay's `.env` and run `docker compose up -d`.
5. **Failed**: read **Detail**. It is mostly the mail server's password, or a sender it doesn't allow.

## On its server

In the folder of the relay, *folder*:

| To | Type |
| --- | --- |
| See whether it runs | `docker compose ps` |
| Read its messages | `docker compose logs --tail 100` |
| Restart it | `docker compose restart` |
| Update it | `docker compose pull && docker compose up -d` |

- Its data is `data/relay.db`. To back it up, stop it, copy the folder `data` and the file `.env`, and start it again.
- Don't change `RELAY_SECRET_KEY` in `.env`. The mail password and the API key are encrypted with it, and would have to be entered again.
- After five wrong passwords, wait a minute before you try again.
