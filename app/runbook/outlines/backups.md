*Fill in the text in italics. It is a placeholder for what only your group knows. Delete this line when you are done.*

## What is backed up

| Kind | What is in it | Where it is kept |
| --- | --- | --- |
| Off-site backup | Everything | Another server or Dropbox, on a schedule |
| Export | Everything | The computer you download it to |
| Database snapshot | The database, without uploaded files | On the server itself, the last 14 |

Only the first two help when the server is lost. The `.env` file and the Caddyfile are in none of them; a new install makes its own.

- Ours go to: *name of each target and who has access to it*
- The passphrases and private keys are in: *the password manager, and the name of the entry. Never write them here.*

All of it is under **Settings, Data** in TS Pro admin.

## Set up an off-site backup

1. Under **Off-site backups**, choose **Set up off-site backup**, or **Add another backup** if there is one.
2. Choose where it goes. TS Pro Backup is encrypted before it leaves the server; SFTP, FTP and Dropbox work with an account you have.
3. Fill in the connection and choose **Test connection**.
4. Choose how often, and how many to keep. Every night with 14 kept is a good start.
5. Turn on **Encrypt every archive before upload** and enter a passphrase. Save it in the password manager first: nobody can open the backups without it. TS Pro Backup has no passphrase, but a private key.
6. Leave **Run a first backup now** on, and choose **Enable target**.

## Check them, once a month

1. Go to **Settings, Data, Off-site backups, Manage backups**.
2. Each target should say **OK**, with a recent last run and a next run.
3. If one says **Failed**, read the message below its name. **History** has the earlier runs.
4. Put it right under **Edit**, choose **Test connection**, then **Run now**.

An email goes out when a scheduled backup stops working. **Settings, Email Alerts, Backup failed** says who gets it: *names*.

## Make one now

1. Under **All data**, choose **Export full archive**.
2. Enter a passphrase, or choose **Generate strong passphrase**, and save it in the password manager. Without one, anybody with the file can read it all.
3. Keep the file somewhere other than the server.

Do this before an update, an import or other large changes.

**Snapshot now**, under **Database snapshots**, does nothing when there is already one of today. Export instead.

## If a backup fails

- **Sign-in refused**: the password or key at the other end was changed. Enter the new one under **Edit**.
- **The server key changed**: ask whoever runs that server whether that is right before you accept the new one.
- **Dropbox**: authorize it again under **Edit**.
- **No room**: keep fewer backups, or make room at the other end.
- **It stops halfway, or TS Pro restarts**: the server may be short of memory. A server with 1 GB needs swap space, or 2 GB.

## Try a restore, once a year

A backup counts once it has been restored. Follow **Restore from a backup** on a test server, and write the date here: *date*
