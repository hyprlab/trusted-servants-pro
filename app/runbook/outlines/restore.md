*Fill in the text in italics. It is a placeholder for what only your group knows. Delete this line when you are done.*

## Where the backups are

- Off-site backups: **Settings, Data, Off-site backups, Manage backups** in TS Pro admin lists where they go.
- Database snapshots: `data/backups/` on the server. They hold the database only, without uploaded files.
- *Any copy that is kept somewhere else*

## Before you start

- A restore replaces everything: meetings, the website, uploaded files, users and settings.
- You need the passphrase of the backup, or the private key for one from TS Pro Backup. *Say where it is kept.*
- If TS Pro still opens, export what is there now: **Settings, Data, Export full archive**.

## If the server is gone

1. Get a new server and install TS Pro on it. The commands are at `https://github.com/hyprlab/trusted-servants-pro`.
2. Point the domain name at the new server. *Say where, and who can.*
3. Sign in with the account the installer shows, then go on with the next part.

## Get the backup

1. Go to **Settings, Data, Off-site backups, Manage backups** and choose **Restore** beside the target.
2. Pick the newest archive from before the trouble. Enter its passphrase or private key.
3. Choose **Download selected archive**. You get a `.zip` that is already decrypted. This changes nothing in TS Pro yet.

On a new server the target isn't there. Get the file from the place itself: the FTP or SFTP folder, Dropbox, or the **Backups** page of the TS Pro Backup console. That file is still encrypted.

## Put it back

1. Go to **Settings, Data** and find **Import**.
2. Choose the file. If it is still encrypted, enter the passphrase or the private key there.
3. Type `REPLACE` and choose **Import & Replace All Data**.
4. Everyone is signed out. Sign in with an account that is in the backup.

What was there before is moved to a folder named `backup-` and the date, inside `/opt/tspro/data`. Delete it once everything works: it takes as much room as the data itself.

## Check it

1. Open the website, a meeting and an uploaded file.
2. Send a test email: **Settings, Domain / Email, Send Test**.
3. Have someone else sign in.
4. Open **Manage backups** and choose **Run now**, to see that backups still work.

## Last tried

*Try this once a year on another server, and write the date here.*
