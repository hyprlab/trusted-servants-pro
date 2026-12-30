// SPDX-License-Identifier: AGPL-3.0-or-later
// The Settings search's vocabulary: words that mean the same thing, and
// words that say nothing about which setting is wanted. Words that belong
// to one setting sit on it in the templates, as data-find="…".
const shared = window.tspAdmin.settingsSearch = window.tspAdmin.settingsSearch || {};

// Each line is one idea. Typing any of its words or phrases also finds
// settings that use another of them.
shared.SAME = [
  "login, log in, log on, logon, sign in, signin, sign on, signing in",
  "logout, log out, sign out, signout",
  "2fa, mfa, two factor, two step, multi factor, authenticator, totp, second factor, verification code, recovery codes",
  "otp, one time passcode, one time password, one time code, passcode",
  "password, passphrase, credentials, pwd, passwd",
  "captcha, recaptcha, turnstile, bot, robot, spam, cloudflare",
  "email, e mail, mail, mailbox",
  "smtp, mail server, outgoing mail, sending mail",
  "relay, api relay, sending method",
  "sender, from name, from email, from address, reply to",
  "domain, url, web address, hostname, site address",
  "link, url, hyperlink, shortcut, bookmark",
  "logo, brand, branding, emblem",
  "image, picture, photo, graphic, thumbnail",
  "icon, symbol, favicon",
  "color, colour, colors, colours, palette",
  "background, backdrop, wallpaper",
  "theme, dark mode, light mode, night mode, appearance, skin",
  "animation, motion, effect, transition",
  "text, wording, copy, message",
  "phone, mobile, iphone, ipad, ios, android, smartphone, tablet",
  "telephone, phone number, tel",
  "sidebar, side bar, menu, navigation, nav",
  "order, reorder, sort, arrange, rearrange",
  "module, feature, plugin, addon, add on, extension, app",
  "user, account, member, person, people, team, staff",
  "role, permission, access, privilege, rights, access level",
  "admin, administrator, superuser, owner",
  "add, new, create",
  "delete, remove, erase, clear",
  "edit, change, modify, rename",
  "update, upgrade, new version, latest version",
  "timezone, time zone, clock, local time, utc, gmt",
  "banner, alert, announcement bar, notice, notification bar, warning",
  "expire, expiry, end date, stop showing, until",
  "backup, back up, archive, snapshot, safe copy",
  "restore, recover, roll back, rollback, revert, undo",
  "import, upload, load, bring in, migrate, transfer, move",
  "export, download, save a copy",
  "storage, disk, disk space, space, drive, volume",
  "sync, synchronize, staging, push, pull, deploy, publish",
  "encryption, encrypted, secret, secure, private key",
  "key, api key, token",
  "website, web site, public site, site, frontend, homepage",
  "preview, link preview, open graph, og, share card, social card",
  "location, venue, place, address",
  "officer, trusted servant, chair, service position",
  "event, announcement, news",
  "email list, mailing list, newsletter, subscribers",
  "story, stories, testimony, share",
  "version, release, changelog, release notes, whats new",
  "help, support, contact, assistance",
  "bug, issue, problem, error",
  "font, typeface, typography",
  "cookie, consent, gdpr, privacy",
  "cache, caching, performance, speed",
  "maintenance, offline, closed, down",
].map(line => line.split(", "));

// Dropped from a longer search ("how do I change the logo"), kept when
// nothing else was typed.
shared.SKIP = new Set(("a an and any are at be by can cant do does dont find for from get have how i in is it make me my not "
  + "of on off or our set setting settings setup show the their there this to turn up use want we what when where "
  + "which who with you your enable disable enabled disabled change edit").split(" "));
