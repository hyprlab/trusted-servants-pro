*Fill in the text in italics. It is a placeholder for what only your group knows. Delete this line when you are done.*

TS Pro Backup is a server of its own that keeps the backups of one or more TS Pro installs. Each backup is encrypted before it leaves TS Pro, and the backup server can't read it. Only the private key opens it.

- The console is at: *https://backup.example.org*
- It runs on: *which server, in which folder, and who can sign in to it*
- Who can sign in to the console: *names*. The passwords are in the password manager.
- The private key is in: *the password manager, and the name of the entry. Never write the key itself here.*

**If the private key is lost, the backups can't be opened by anyone.** Check once a year that two people can get to it.

## Connect a TS Pro install

1. In the console, open **Sites** and choose **Add site**. Give it a name and choose **Create site**.
2. The next window shows the API key and the private key, this one time. Save both in the password manager before you close it.
3. In TS Pro admin, go to **Settings, Data, Off-site backups** and add a backup. Choose **TS Pro Backup**.
4. Enter the address of the console with `/api/v1` at the end, and the API key.
5. Choose **Test connection**. Compare the **encryption key fingerprint** with the one in the console, on the page of the site: they must be the same.
6. Choose how often it runs, and make a first backup.

## Look after the backups

- **Sites** shows when each site last sent something and how much it has stored.
- **Backups** lists every backup. Filter by site, then download or delete one. A download is still encrypted.
- How long backups are kept is under **Settings, Retention**, or on the page of the site: the newest of so many days, weeks, months and years. With all four at 0, everything is kept until someone deletes it.

## Restore

While TS Pro still opens, follow **Restore from a backup**. TS Pro gets the backup and opens it with the private key.

When you can't sign in to TS Pro any more, the console can send a backup back. This works only if it was allowed beforehand:

1. In TS Pro admin, open **Manage backups**, then **Edit** at this target.
2. Turn on **Allow this backup server to push a stored backup back**, enter the address of TS Pro, save, and choose **Test connection**. *Say here whether it is on.*

To use it:

1. In the console, open **Backups** and choose **Restore to site** beside a whole-site backup.
2. Check that the address is really your site.
3. Enter the private key, type `RESTORE` and choose **Push restore to site**.

This replaces everything on the site, and works only for backups made with the current key.

## Change the keys

The API key, when it may have leaked:

1. On the page of the site, choose **Rotate API key**.
2. Enter the new one in TS Pro admin, under **Edit** at the target, and choose **Test connection**.

The private key, when someone who had it leaves:

1. On the page of the site, choose **Rotate encryption keypair**.
2. Save the new private key. **Keep the old one**: the backups made until now open only with that one.
3. In TS Pro admin, open the target and choose **Test connection**, so it takes the new key.
4. Choose **Run now**.

## On its server

In the folder of TS Pro Backup, *folder*:

| To | Type |
| --- | --- |
| See whether it runs | `docker compose ps` |
| Read its messages | `docker compose logs --tail 100` |
| Restart it | `docker compose restart` |
| Update it | `docker compose pull && docker compose up -d` |
| See how full the disk is | `df -h .` |

- To copy the backup server itself, stop it, copy the whole folder `data` and the file `.env`, and start it again. The folder has keys the server needs, so copy all of it.
- After five wrong passwords, wait 15 minutes.
