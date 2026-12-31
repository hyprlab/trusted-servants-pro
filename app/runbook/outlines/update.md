*Fill in the text in italics. It is a placeholder for what only your group knows. Delete this line when you are done.*

TS Pro updates itself within a day of a release. Use this to update right away, or when automatic updates are off.

## Before you start

- You need to be able to sign in to the server. *Say who can, and where the key or password is kept.*
- The website is away for about a minute. Don't do it while an off-site backup is running.

## 1. See what is new

1. Go to **Settings, About** in TS Pro admin. It shows the version you have.
2. Choose **Check for updates**.
3. Read the release notes. They say so when something needs doing by hand.

## 2. Make a backup

1. Go to **Settings, Data**.
2. Choose **Export full archive** and keep the file until you know the new version works. If you set a passphrase, save it in the password manager first.

## 3. Update

1. Sign in to the server: `ssh` *user@address*
2. Become root, as the folder is closed to others: `sudo -i`
3. Go to the folder of TS Pro: `cd /opt/tspro`
4. Get the new version: `docker compose pull`
5. Start it: `docker compose up -d`

The website stays up during step 4. Changes to the database are made by themselves when the new version starts.

## 4. Check it

1. See that everything says **Up**: `docker compose ps`
2. Read the version: `docker compose exec tsp python -c "from app.version import __version__; print(__version__)"`
3. Open the website, and sign in to TS Pro admin.

## If it doesn't start

1. Read why: `docker compose logs --tail 100 tsp`
2. If a container is missing, start them again: `docker compose up -d`
3. If the disk is full (`df -h /`), delete old images with `docker image prune -af` and repeat the update.

## Go back to the version before

1. Open the settings of the containers: `nano /opt/tspro/docker-compose.yml`
2. Change `image: hyprlab/tspro:latest` to the version you had, such as `image: hyprlab/tspro:6.16.0`.
3. Save, then run `docker compose up -d`.
4. If something is wrong with the data as well, import the export from before the update: **Settings, Data, Import**.
5. Once it is solved, change the line back to `:latest`. Until then TS Pro doesn't update.

Going back from 4.0 or later to 3.x always needs the backup from before, because 4.0 changed how saved passwords are encrypted.
