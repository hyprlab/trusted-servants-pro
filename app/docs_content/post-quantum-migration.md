Title: Moving Your Backups to Post-Quantum Encryption
Category: Operations
Order: 6
Slug: post-quantum-migration
Icon: key
Summary: Trusted Servants Pro 4.0 and TS Pro Backup 2.0 protect off-site backups against a future quantum computer. This guide walks through the upgrade and the one step you do by hand: giving each backup site a new encryption key.

Trusted Servants Pro 4.0 and TS Pro Backup 2.0 change how your off-site backups
are encrypted, so that a copy of a backup taken today can't be read years from
now by someone with a quantum computer.

Most of the change happens by itself when you upgrade. One part does not: each
site on your TS Pro Backup server keeps its old encryption key until you give it
a new one. That takes about ten minutes per site, and this guide walks through
it.

## Do you need to do anything?

| Where your backups go | What to do |
| --- | --- |
| **TS Pro Backup** | Follow [Part 1](#part-1-upgrade-both-servers) to [Part 4](#part-4-deal-with-the-older-backups). This is the main part of the guide. |
| **SFTP** | Nothing is required. See [SFTP targets](#sftp-targets) to check your server and, if you want, insist on the stronger connection. |
| **FTP or Dropbox** | Nothing is required. See [FTP and Dropbox targets](#ftp-and-dropbox-targets). |
| **No off-site backups** | Nothing. The upgrade does its part by itself. |

Nothing stops working if you put this off. A site that still has its old key
keeps backing up exactly as before, and every backup you already have still
restores. What you gain by doing it is that backups made from then on are
protected.

## What changes, in plain terms

Your portal encrypts every backup before it leaves, to a key that belongs to
your site on the backup server. Until now that key rested on one kind of
mathematics (called X25519). It is safe against today's computers. A large
quantum computer, if one is built, could break it, and anyone who had kept a
copy of an encrypted backup could then open it.

A new key combines that mathematics with a second kind (ML-KEM-1024, a standard
designed to resist quantum computers). A backup stays private unless **both**
are broken.

Three other things change on their own when you upgrade:

- Passwords and tokens the portal stores (Zoom, SMTP, backup targets) are
  re-encrypted with a stronger cipher.
- The connection to an SFTP server uses the stronger method whenever the server
  offers it.
- Everyone is signed out once, because sign-in cookies are signed a new way.

## Before you begin

You'll need:

- **Admin access to both** your portal and your TS Pro Backup console.
- **A password manager**, or wherever you keep the site's private key now.
- **The private key you already have** for each site (it starts `tspsk_`). You
  still need it for every backup made before today, so don't delete it.
- A quiet moment: don't start while a backup is running.

!!! danger "Keep the old private key"
    Rotating a key does not re-encrypt the backups already stored. Those still
    open only with the **old** private key. If you throw it away, they are
    gone. You will end up with two keys for a while, and that is correct.

---

## Part 1: Upgrade both servers

Both must be upgraded before you rotate a key. The order between them doesn't
matter, and your backups keep running in between.

### 1.1 Upgrade the backup server to 2.0

On the machine that runs TS Pro Backup:

```bash
cd ~/tspro-backup     # your install folder
docker compose pull
docker compose up -d
```

Open the console. You'll be asked to sign in again, once. The version is shown
at the bottom of the sidebar: it should read **Ver. 2.0.0** or later.

### 1.2 Upgrade the portal to 4.0

If you used the one-command installer, Watchtower does this for you within a
day of the release. To do it now:

```bash
cd /opt/tspro         # your install folder
docker compose pull && docker compose up -d
```

Sign in again and check **Settings → About**: the version should be **4.0.0**
or later.

!!! note "What the first start of each new version does"
    Each server re-encrypts the passwords and tokens it stores, once, and first
    saves a copy of its database as it was: `data/backups/tsp-before-4.0.db` on
    the portal, `tspro_backup-before-2.0.db` in the backup server's data folder.
    An older version can't read the re-encrypted values, so those copies are the
    way back if you ever need one. See [Going back](#going-back).

---

## Part 2: Give each site a new key

Do this once for every site listed in the backup server's console.

### 2.1 See which sites need it

In the console, open **Sites**. A site that still has its old key carries an
amber **older key** badge. Open one.

At the top of the site's page is a card titled **This site's encryption key is
not post-quantum**, with these same steps in short.

### 2.2 Rotate the keypair

1. Scroll to **Connection details** and press **Rotate encryption keypair**.
2. Confirm. A window titled **New encryption key** opens with two things:
    - the new **private key**, which starts `tspsk2_`
    - the new key's **fingerprint**, ten groups of four characters
3. Press **Copy private key** and save it in your password manager as a **new**
   entry. Label it with the site's name and today's date.
4. Save the fingerprint beside it. It is what tells you later which key belongs
   to which backup.
5. Rename the entry for the old key (`tspsk_…`) so it's clear it covers backups
   made **before** today. Keep it.
6. Press **Done**. Back on the site's page, press **I've saved the private
   key** to dismiss the reminder.

!!! danger "The new private key is shown once"
    The backup server never keeps a copy. If the window closes before you've
    saved the key, rotate again to get another: no backup has been made with it
    yet, so nothing is lost.

From this moment the backup server expects the new key. Your portal doesn't
know about it yet, and its next backup will stop with a message rather than
upload anything, until you finish Part 2.

### 2.3 Tell the portal

1. In the portal, go to **Settings → Data → Off-site backups**.
2. Press **Edit** on the TS Pro Backup target.
3. Press **Test connection**.

You should see:

> Connection ok — encryption key fingerprint `…`. Confirm this matches the
> backup server's console.

Compare that fingerprint with the one you saved in step 2.2. They must be
identical. Under the API key field the page now also reads **This key is
post-quantum (X25519 with ML-KEM-1024)**.

4. Press **Save changes**.

!!! warning "If the fingerprints differ"
    Stop. The portal is talking to a different site, or a different server,
    than the one you rotated. Check the **Backup server API endpoint** and the
    **Site API key** on this page against the site's **Connection details** in
    the console.

---

## Part 3: Make a backup and prove you can open it

A key you haven't tested is a key you're hoping works. This takes two minutes.

### 3.1 Run a backup

On **Settings → Data → Off-site backups**, press **Run now** on the target and
wait for its status to turn to **OK**.

In the backup server's console, open **Backups**. The newest entry for your site
should show a green **Encrypted** badge followed by the start of the new
fingerprint, and **no** amber **Older key** badge.

### 3.2 Open it with the new key

1. Back in the portal, press **Restore** on the target.
2. Select the backup you just made.
3. Paste the new private key (`tspsk2_…`) into **Private key**.
4. Press **Download selected archive**.

You get an ordinary `.zip`. That is your proof: the key in your password
manager opens the backups being made now. Nothing has been restored or changed
by downloading it. Delete the downloaded file when you're done, since it is an
unencrypted copy of your whole portal.

Repeat Part 2 and Part 3 for each remaining site.

---

## Part 4: Deal with the older backups

The backups made before you rotated are still on the backup server, and still
encrypted the old way. The server can't upgrade them: it has never had your
private key, which is the point of the design. In the console's **Backups**
list they carry the amber **Older key** badge.

You have two choices.

**Let them age out.** The backup server removes old backups on its own
schedule (by default it keeps the last 7 days, 4 weeks, 12 months and 3 years),
so the older ones are replaced by new-key backups over time. Yearly copies stay
longest. This is the low-effort choice, and it keeps your history.

**Delete them now.** Once Part 3 has shown that a new backup opens, you can
remove the older ones with the trash button beside each in the console's
**Backups** list. This is the choice if you'd rather not leave any old-style
copies on the server. You lose the ability to go back to those dates.

Either way, **keep the old private key for as long as any Older key backup
remains**. When the last one is gone, you can delete it.

### Restoring one of the older backups

It works as before, with the old key:

1. In the portal, press **Restore** on the target and select the older backup.
2. Paste the **old** private key (`tspsk_…`) and press **Download selected
   archive**.
3. Import the `.zip` under **Settings → Data → Import**, as described in
   [Backup &amp; Restore](backup-restore.md).

!!! note "Remote restore only works with the current key"
    Pushing a backup back to the portal from the backup server's console
    (**remote restore**) is accepted only for backups made under the site's
    current key. For an older backup the console says so on its restore page.
    Use the download-and-import steps above instead.

---

## SFTP targets

SFTP protects a backup **while it travels**. From 4.0 the portal uses a
post-quantum method for that connection whenever the server offers one, and
servers running OpenSSH 9.9 or newer do. You don't have to change anything.

To see what your server does:

1. Go to **Settings → Data → Off-site backups** and press **Edit** on the SFTP
   target.
2. Press **Test connection**.

The result ends with one of two sentences:

- **Post-quantum key exchange is in use.** Nothing more to do.
- **This server does not offer post-quantum key exchange (OpenSSH 9.9 and newer
  do), so the connection uses classical key exchange.** Backups still work. To
  fix it, update OpenSSH on the SFTP server (`ssh -V` there shows its version),
  then test again.

Once the test reports post-quantum, you can tick **Require post-quantum key
exchange** and save. From then on, if the server ever stops offering it, the
portal refuses to connect instead of quietly falling back.

!!! tip "SFTP does not encrypt the stored file"
    On the SFTP server the backup is an ordinary `.zip` unless you also turn on
    **Encrypt every archive before upload** under **Encryption at rest** on the
    target. With it on, the file is encrypted with a passphrase you choose
    before it leaves the portal. That is worth having on any server you don't
    fully control.

## FTP and Dropbox targets

For these, what protects the backup is the passphrase option, **Encrypt every
archive before upload**, on the target's edit page.

- **If it's on:** nothing to do. Backups made from 4.0 on are encrypted with a
  stronger cipher (AES-256) using the same passphrase. Backups made earlier
  still restore with that passphrase.
- **If it's off:** your backups are stored unencrypted at that destination.
  Turn it on, choose a long passphrase, and save it in your password manager.
  Without the passphrase those backups can't be opened.

Passphrase encryption was never at risk from a quantum computer in the way the
keys above were, provided the passphrase is long. Four or more random words is
a good measure.

---

## Going back

You shouldn't need to, but you can.

**The portal, back to 3.x.** Stop the container, replace `data/tsp.db` with
`data/backups/tsp-before-4.0.db`, and start the older image. Anything changed
since the upgrade is lost.

**The backup server, back to 1.x.** Stop the container, replace
`tspro_backup.db` in its data folder with `tspro_backup-before-2.0.db`, and
start the older image.

A site whose key you have already rotated can't go back to its old key, and a
portal older than 4.0 can't back up to it. If you return the portal to 3.x
after rotating, its backups stop until it is on 4.0 again.

Once you're settled on the new versions, delete the two `before` copies. They
hold your stored passwords in the older encryption.

---

## Troubleshooting

!!! warning "This site uses a post-quantum encryption key (TSPEPK02), which this version of TS Pro cannot use"
    The site's key was rotated but the portal is still older than 4.0. Upgrade
    the portal ([step 1.2](#12-upgrade-the-portal-to-40)), then press **Test
    connection** on the target.

!!! warning "The server's encryption key changed since this target was configured"
    You rotated the key and haven't told the portal. Do
    [step 2.3](#23-tell-the-portal). Nothing was uploaded in the meantime.

!!! warning "The backup server offered an older key that is not post-quantum"
    The portal already has a new key for this target and won't step back to an
    old one. This happens if the backup server was restored from a copy made
    before you rotated, or the target now points at a different site. Rotate
    the site's keypair again in the console, then test the connection.

!!! warning "Upload refused: it is encrypted to a different key than this site's"
    The portal is using a key the backup server no longer expects. Press **Test
    connection** on the target so it picks up the current one, and compare the
    fingerprints.

!!! warning "Restore says the archive was encrypted to an older key, or to a post-quantum key"
    You pasted the key from the wrong side of the rotation. Backups with the
    **Older key** badge need the `tspsk_…` key. Backups without it need the
    `tspsk2_…` key.

!!! warning "Restore says the archive was encrypted to a different key, and shows the start of a fingerprint"
    The message shows the first characters of the fingerprint of the key that
    backup needs. Find the entry in your password manager whose fingerprint
    starts the same way.

!!! warning "I no longer have the old private key"
    Backups made before the rotation can't be opened by anyone. Delete them in
    the console. Backups made since are unaffected.

!!! warning "Everyone was signed out after the upgrade"
    That is expected, once. Sign in again.

---

## How it works under the hood

- **The key.** A new site key is a hybrid of X25519 and ML-KEM-1024
  ([FIPS 203](https://csrc.nist.gov/pubs/fips/203/final)). The portal makes one
  secret with each, and the key that encrypts the backup is derived from both,
  so breaking either one alone reveals nothing.
- **The backup.** The archive is encrypted with AES-256-GCM in 1 MiB pieces.
  Each piece is checked before it is written out when you restore, and a backup
  that has been cut short is detected.
- **The server still can't read it.** The backup server holds only the public
  half of the key. It can now tell that a backup was encrypted to the wrong key
  and refuse it, without being able to open anything.
- **Stored passwords.** Both servers store credentials with AES-256-GCM, and
  sign sessions with SHA-512.
- **HTTPS.** Connections between the portal, the backup server and the email
  relay use a post-quantum key exchange whenever the other end offers one. The
  Caddy that the installer sets up does. Behind another proxy, it depends on
  that proxy.

The full details are in the
[portal's documentation](https://github.com/hyprlab/trusted-servants-pro/blob/main/docs/DOCUMENTATION.md#post-quantum-encryption)
and the
[backup server's](https://github.com/hyprlab/tspro-backup/blob/main/docs/ARCHITECTURE.md#encryption).

## Next steps

- [Off-site Backups with TS Pro Backup](tspro-backup.md): setting up the backup
  server from the start.
- [Backup &amp; Restore](backup-restore.md): local exports, imports, and what an
  import replaces.
- [Upgrading &amp; Uninstalling](upgrading.md): how updates reach your portal.
