# The Marathon website

A public website for the marathon meetings of many fellowships, posted by the
fellowships themselves. It is a module: its code is in `app/marathons/`, and in
files named after it in `app/models/`, `app/routes/`, `app/builder/`,
`app/bundle/`, `app/templates/` and `app/static/`.

It is what the [marathon edition](RELEASING.md#editions) of TS Pro is for. That edition has no other modules: no meetings, libraries, Zoom accounts, posts, stories, blog, Intergroup, contacts or forms, and no Settings → Modules. Every screen of the website is in the sidebar, and signing in opens the **Overview**. An install that had other modules on keeps their data, but nothing shows it.

## Features

- A public listing of marathon meetings: dates, times, locations, Zoom links
  and artwork, in the visitor's own time zone or any other.
- Search, and filters for fellowship type (AA, NA, CMA and more), online, in
  person or hybrid, one fellowship, and time. A filtered list has its own
  address to share.
- A search in the header of every page that shows marathons and groups as you
  type.
- A calendar with day, week and month views.
- A marathon shows as live only while a meeting is on. One with a meeting a day
  for two weeks says its daily hours, the hours left and when it is on next.
- Marathons held every day of the year, for 24 hours or at set hours, with a
  homepage section of their own.
- A page for each marathon at a short address
  (`/marathons/new-years-marathon`), with the join details, the full schedule
  by day and part of day, a mark on the meeting happening now, a copy button
  for the link and a calendar file.
- A page for each fellowship with all of its marathons.
- Fellowship accounts: a fellowship signs up, confirms its email address, and
  posts and updates its own marathons on simple pages that have nothing to do
  with TS Pro admin. An admin can ask to approve new accounts first, or turn
  sign-up off. Cloudflare Turnstile keeps bots out.
- Emails about new groups and claims go to the people you choose for each.
- An admin can post marathons for groups that have no account. Such a group
  signs up from its marathon's page to claim it, and an admin hands it over, or
  the claim is accepted automatically.
- The schedule editor fills a whole day in one step (a meeting every hour,
  for example), reads a schedule pasted in any shape or a CSV file, and copies
  a past marathon to new dates.
- Artwork upload for each marathon. A marathon without any gets a drawn cover
  in the color of its fellowship type.
- Pages of its own made in the page builder (alpha), the homepage included, with
  elements for the search, the calendar, fellowship types and marathons. Each
  element has a Design panel for its background, colors, text, buttons and
  spacing.
- Ten themes (Daybreak, Transit, Playbill, Evergreen, Night Shift, Patchwork,
  Noticeboard, Lava Lamp, Accordion and Lights On), each with its own hero,
  marathon cards and section layouts. Every theme keeps the changes made to it.
- Each hero moves and follows the mouse: a sun that rises where you point, train
  lines you can pluck, a stage light, fir boughs in the wind, a dial that tells
  how many meetings each hour has, a quilt whose pieces turn, flyers that swing
  on their pins, wax that gathers under the mouse, letters that stretch, or a
  street where each building is a marathon and its lit windows are the hours
  with a meeting. A switch keeps it still, and it stays still for visitors whose
  device asks for less motion.
- A header that shrinks on scroll and takes the color of what is under it, on
  every page.
- Admins choose the name, logo, theme, colors, fonts, light or dark
  appearance, menu and footer. They can add a marathon for any group, whether
  or not it has an account, and edit, hide or remove any marathon.

## Setting it up

1. Go through the first-run setup. TS Pro has already added a homepage, the Post a marathon and About pages, a list of fellowship types, and a design to start from: the Night Shift theme with a logo, an icon and a link preview image. Change any of it under **Design & branding**. The site stays off the air, and only admins see it, until you turn it on from its Overview.
2. Under **Design & branding**, pick a theme and set the name, logo, colors and fonts. A theme changes the layout as well as the colors, and keeps your changes when you switch away and back. Upload one logo for light backgrounds and one for dark: the header and the footer each show the one that stands out on the color behind it. Under **Style** you choose whether the site is light, dark or the same as the visitor's device, and whether visitors can switch. The **Icons** tab has the browser tab icon and the iPhone and iPad home screen icon, and **Sharing** has the description, title and image for search results and link previews. What the header and the footer hold is under **Header** and **Footer**, the site's usual time zone with it (**Footer → Options → Time zone**).
3. Under **Fellowship types**, keep the types you want to offer, add your own and drag them into order. The public site shows a type once a published marathon has it.
4. Set up email under **Settings → Domain / Email**. Fellowships confirm their address with a code when they sign up, so nobody can sign up without it. They also need it for the links that give them a password.
5. Turn the site on from **Overview**.

## Groups and their accounts

- **Groups** in the sidebar lists the groups that post marathons, by those waiting for your answer, approved, on hold and declined. Choose one to open its page. At the left are all its marathons, and at the right, in five parts, everything else: **Group** has its name, fellowship type, website, time zone and contact, **Page** its logo, text and address, **Place** how and where it meets, **Sign-in** its email address and password, and **Status** puts it on hold or deletes it. For a group that waits, **Status** comes first and has **Approve** and **Decline**. A group with an email address has an account on the website. For one without, only admins post.
- A fellowship signs up on the **Post a marathon** page (`/post-a-marathon`). The form is the **Sign-up form** element of the page builder, so you can move it to another page: every sign-up link follows it.
- Sending the form emails a six-digit code to the address on it. There is no account until the fellowship types that code. It works for 15 minutes and for five tries, in the browser that sent the form, and a new one can be sent. A form that nobody confirms is deleted after a day.
- Choose who can sign up under **Groups → Sign-up settings**:
  - **Everyone**: after the code the fellowship gets its password and can post right away. If it leaves before that, **Forgot your password** on the sign-in page sends a link.
  - **With approval**: after the code the account waits for you. It shows as a badge in the sidebar, in notifications and by email. Approve or decline them under **Groups**. Approving one emails a link for its password, which works once, for 7 days. If the message can't be sent, the group's page opens with **Get a link**, to pass on yourself.
  - **Nobody**: the website has no sign-up form. You can still add groups yourself.
- **Turnstile on the sign-up form** in the same place adds Cloudflare Turnstile, which keeps bots out. It uses the keys under **Settings → Security**, whether or not the TS Pro admin sign-in does. Add the website's hostname to the widget in Cloudflare, or nobody can sign up.
- The same panel has the text over the form.
- Who is emailed about new groups and about claims is under **Settings → Email Alerts**, with a switch for each email. Choose groups of recipients, such as Public information and Technical, or type addresses ([Email alerts](DOCUMENTATION.md#email-alerts)). With nobody chosen, claims go to the people who get groups to approve.
- On the form a fellowship checks how it meets: online, in person or both. In person asks for a country, a city and, where the country uses them, a postal code, which goes by its local name and format (ZIP code, Postcode, Eircode, PIN code). A fellowship that is online only may say where it's based, so people nearby find it: its page then says "Based in", and its marathons still say online. It can change these on its **Group profile**, and a new marathon starts with them.
- A fellowship signs in at `/account/sign-in` and posts without further review. An admin can still hide or delete any marathon, put an account on hold, or work in an account on the fellowship's behalf.
- On a group's page, **Edit sign-in** changes its email address and has the settings for its password. An admin can also send a link for a new password there (**Reset password**), unlock the account after too many wrong passwords, and turn off **Self-reset password** so that only an admin can reset it. **Add a group** emails the group a link for its password, and needs no email address when only admins post for the group.
- Nobody chooses a password, and none is emailed. As for TS Pro users ([Passwords](DOCUMENTATION.md#passwords)), the link shows the group a strong generated one, which it saves and types back to finish. Until then its old password works. The links work once: 1 hour for **Forgot your password**, 24 hours for one an admin sends, and 7 days for a first password. A newer link replaces the one before. **Stop the old password now** in **Reset password** signs the group out and blocks the old password at once. For a group that can't open a link, **Generate and assign** there gives it a new password right away and shows it to you, once, to pass on. Signed in, a group gets a new one under **Email and password** on its **Group profile**. Passwords that groups chose before 6.13.0 keep working.
- A fellowship can turn on two-factor sign-in on its **Group profile**: after the password, it types a code from an authenticator app or one of ten recovery codes. To ask for it, turn on **Require two-factor (2FA)** under **Edit sign-in**: the fellowship sets it up at its next sign-in, and may skip that. To require it of everyone, turn on **Require two-factor (2FA) for every group** under **Groups → Sign-up settings**: no fellowship can skip it or turn it off. Turning it off for one account clears what was set up, for a fellowship that lost its phone and its recovery codes.
- To delete several groups at once, check them in the list and choose **Delete**. Their marathons, schedules and artwork are deleted too.
- These accounts are separate from TS Pro users. They have no role and can't open TS Pro admin. Sign-in is limited to 8 wrong passwords and 8 wrong codes for an account, and 20 of either for an IP address, in 15 minutes.
- An online marathon can be held on Zoom, Google Meet, Microsoft Teams, Discord, [Room](https://roomapp.dev) or anything else with a link. Paste the link under **Where** and the platform is picked from it; a Room server is known by how its links look, whatever its address. It asks only for what goes with that platform: a Discord invite has no Meeting ID, passcode or phone numbers. The Join buttons, the calendar files and the search name the platform.
- A single meeting can have its own link, on the same platform or another, in the schedule, under the **⋯** button of its row. Its row in the schedule then has a Join button from the start, not only while it is on.
- A web address can be typed without `https://`, which is added. One that can't be right is refused.
- Artwork can be JPG, PNG, WebP or GIF, up to 10 MB. It is saved again as WebP, at most 2048 pixels on its long side, and the original file is not kept. This also removes hidden data such as where a photo was taken. Link previews, and browsers and apps that can't show WebP, get a JPEG version. A group logo with a transparent background is saved as PNG and keeps it.

## Time zones

- A marathon is live while one of its meetings is on, and through breaks of up to 15 minutes. Otherwise its card says when it is on next. The ring and the hours left count only the hours with meetings. A marathon without a schedule is live from its start to its end.
- Visitors see online marathons in their own time zone, taken from their device. The **Times in** button in the homepage hero, above the results and the calendar, and in a marathon's schedule opens a searchable list to pick another one, and so does **Change** in the footer. The choice is kept on their device. The hero element's **Hide the time zone button** switch removes the one in the hero.

## Marathons held every day

- Under **How often is it held?**, on the form for a new marathon, under **When** in TS Pro admin and on the **Schedule** tab of a group's account, choose **Every day**. Leave **24 hours a day** on, or turn it off and enter the hours. When the second time is earlier than the first, it ends the next day.
- It has no list of meetings and no end date, so it stays listed until you hide, cancel or delete it. Changing a marathon that has a schedule to **Every day** removes its meetings when you save.
- The homepage shows these under **Every day of the year**, the ones that are on first. **Coming up** is for marathons with dates, and has one held every day only if you feature it. Homepages made before this option get the section after **Coming up** with the update.
- The section is the **Every day** element in the page builder, where you can move it, change its heading and choose which marathons it shows. With none to show, visitors don't see it.
- While **On now and up next** and **Coming up** both have no marathons, visitors see neither, and **Every day of the year** takes their place. The page builder keeps your own order, which is back as soon as either has one.
- The list of marathons has them after all the others, and the **Every day** filter shows only them. The calendar leaves them out and links to them below the days.
- The calendar file of one with set hours repeats every day. One that is on 24 hours a day has no calendar button.

## Searching by place

- The search finds a marathon or a group by its city, county, state or province, postal code and country, in full or short ("MD"), in several languages ("Bayern", "東京"), and by areas such as "New England" or "Scandinavia".
- A misspelled word is taken for the closest one in use, and the results say so. A word that is a real place with nothing listed finds nothing.
- The place names come with TS Pro (`app/marathons/places.db`), so no search or address leaves your server. `scripts/build_places.py` rebuilds the file from newer GeoNames data.

## Adding and editing marathons yourself

- **Marathons** lists every marathon. A group's own are on its page under **Groups**, and the number next to a type under **Fellowship types** opens those of all its groups.
- The **Overview** has the visitor numbers, the marathons coming up, the sign-up link for groups, the pages, the redirects, the backups and what's new in TS Pro. **Customize** picks which of them you see, and you can drag them into another order. Both are yours alone.
- **File Browser**, second in the sidebar, lists the artwork of every marathon and the logo of every group with the files uploaded there. A picture is named after its marathon or group, and the list says where it is shown. Deleting one that is in use warns first, then takes it off the marathon or group. Restore it within 30 days under **Watchtower → Deletes** and it goes back, unless there is a new picture by then. A picture leaves the list when its marathon or group gets another one, unless a page shows it too. The pictures under **Design & branding** aren't listed.
- The search in the sidebar, or Ctrl+K, finds marathons, groups, pages, files, users, settings and screens.
- Every screen is for admins, so **Settings → Users** makes admins only. An account with another role, from a database that came from another edition, can sign in but sees no screens.
- **New marathon** on the Overview and Marathons screens adds one for any group. Choose a group that has an account, or choose **A group not listed here** and type its name and its website.
- The page of a group under **Groups** changes everything visitors see about a group: its name, fellowship type, website, logo, time zone, text, how it meets, its place, and the address of its page, whose old address keeps working. An admin can leave out what isn't known, such as the contact name.
- A group's website shows on its page and on every marathon it hosts, and a change to it shows on all of them. **Website of this marathon**, with its contact details, is for a marathon with an address of its own. Its page then shows both.
- A group added this way has no email address and can't sign in. To hand its marathons over, open it under **Groups**, add its email address with **Edit sign-in**, then send it a link for its password.
- The page of a marathon whose group can't sign in has a **Claim it** link. It opens a sign-up form for that marathon, which shows it and starts with what you know of the group, and asks how the person is part of it. After the code from the email, the claim waits for you: you hear about it by email, in notifications and on a badge, and find it under **Claims** in the sidebar and on the Overview. Someone who has an account signs in from the same form and claims the marathon with a note. One whose account is still waiting for approval can claim too, with the same form and the same email address.
- **Hand it over** moves the marathon to the group that asked, at the same address, and can move everything listed for the same group with it. A new account is approved along with it, whatever the sign-up settings, and gets a link for its password. A group you added that has nothing left is removed; its logo, website and description fill in what the new group's profile doesn't have. **Decline** also turns down an account that is still waiting for approval; approve the account first to decline only the claim. Either answer is emailed, with your message. Claims need sign-ups to be open, so email has to be set up.
- **Claims** has the claims to answer, the marathons nobody has claimed, and the claims you handed over or declined. **Unclaimed** lists every marathon of a group that has no account, with a search. Drafts and hidden ones are in it too, but can't be claimed until visitors can see them. One with a claim to answer is under **To answer** instead. The **Approval** switch is on at first. Turn it off and claims are accepted automatically: whoever claims a marathon has it right after typing the code from the email, or at once when signed in, and nobody checks that it is theirs. You still get the email, and a notification for two weeks. Claims that wait already go on waiting. While **Who can sign up** is **With approval**, a claim from a new group waits too.
- An automatic claim moves that one marathon. When it was the last one of a group you added, that group is put on hold instead of removed, so you can give the marathon back to it.
- **Change group** moves a marathon to another group: it is in the **Actions** menu of every list of marathons, and next to each answered claim. Choose a group that has an account, one you post for, or **A group not listed here**, which has no account, so the marathon can be claimed again. The group that had it can't change it any more. The new one is emailed unless you turn that off; the old one isn't told.
- Click a marathon's name in the list to edit it. Its meetings are at the left, and the rest is in tabs at the right: Details, About, Where, When, Artwork and Publish. **Save** in the yellow bar stores everything you changed, in the schedule and in every tab. When something can't be saved, the tab with the note on it opens. **Posted by** under Details moves the marathon to another group. A picture, and a button under Publish, is stored right away. In a group's own account each part has a tab, saved on its own.
- **When** has the start, the end, the time zone and the length of a time slot, and the schedule lists every slot in between. When a slot is shorter than an hour, **Meetings start** sets whether each one starts as the last one ends, or by the clock with a break after it: 50-minute meetings can start every hour, with a 10-minute break. Type in a slot to make it a meeting. Slots left open aren't saved, and visitors don't see them. A new start day moves every meeting with it.
- **Paste or import** above the schedule brings in a schedule you already have. Paste it the way it is, from an email, a web page or a flyer: every meeting needs a time, and the order of the rest doesn't matter. Or choose a CSV file of up to 100 KB, saved from Excel, Numbers or Google Sheets, and check what each of its columns holds. Times in another US time zone are changed to the marathon's. When the text above or below the list has a meeting link, or a meeting ID with its passcode, you can use it to join the whole marathon. You see every meeting that was found, and the lines left out, before you add them, and nothing is saved until you save the schedule.

## The header and the footer

- The search button before the menu opens a field and shows up to six marathons and three groups as a visitor types, with links to all of them. The arrow keys choose a result, Enter opens it, or the list of marathons when none is chosen, and Escape closes the field. It searches as described under [Searching by place](#searching-by-place). In the page builder it is the **Search button** element: a header made there before this option gets it when you add the element.
- **Header** has the menu with its mega menus, a utility bar for short text, links and buttons, and an alert bar for a one-line message at the top of every page. The two bars take the theme's colors, or their own.
- **Footer** has four layouts, and under **Options** the content of each part: the logo's text, the links from the menu, the links for groups, your own link columns, social icons, small links, contact details, a copyright line and the "Powered by Trusted Servants Pro" link, which has a switch.
- Both open in the page builder, where you can rearrange the parts and add others. **Use the theme's header**, **Use a layout** and **Start over** take you back.

## Donations

- **Donations** adds a section to the footer that says what the website costs in a year, how much of it has been given, how much is still missing, and what happens with anything over that. It's off until you turn it on.
- **Text** has the link to your page on Buy Me a Coffee or any other donation service, and the words around it.
- **Costs** lists what you pay for, by the month or by the year. Together they are the goal for the year, which can start in any month.
- **Given** is where you add what came in. TS Pro takes no payments and doesn't ask the service for numbers. The website shows the sum and the date of the latest donation, never your notes.
- **Extra** says who gets the money that is left over, with links to those organizations.
- In the page builder it is the **Donations** element, which a page can hold too. A footer made in the builder shows the section only if it has that element.

## The About page

- The website starts with an **About** page at `/about`, linked in the menu. It says what the site does and what a marathon is. Edit it under **Pages**.
- To say who runs the site, add the **Person** element in the page builder: a few small lines and links, with a photo if you like. Its **Donation link** takes the link and wording from the Donations screen, and shows while donations are on.
- **Large first paragraph** on the **Text section** element sets how the text opens.
- The **Points** element is the cards under Features. Add, change or reorder the points as you like, and pick an icon for each.

## Addresses

| Address | What it shows |
| --- | --- |
| `/marathons` | Every upcoming marathon as cards, a list or a calendar by day, week or month, with search and filters |
| `/marathons?when=daily` | The marathons held every day |
| `/marathons/<name>` | One marathon and its schedule |
| `/marathons/<name>.ics` | The same as a calendar file |
| `/fellowships`, `/fellowships/<name>` | All fellowships, and one with its marathons |
| `/account` | A fellowship's own marathons |

## Emails, maintenance and staging sync

These work as [the documentation](DOCUMENTATION.md) says, with this added:

- **Email style** has a style for each of the website's themes. With a logo for light and one for dark backgrounds, emails show the one that stands out.
- A staging sync moves the design, settings, header, footer, menu, donation settings, fellowship types, pages, fonts, icons and files. The accounts, sign-up settings and received donations stay with each install. A fellowship type the staging install doesn't have stays on the live one.
- **Pull from Live** also brings the marathons, their schedules and artwork, and the groups, in place of the ones on the staging install. The groups come without their contact, email address, phone, password and two-factor sign-in, so nobody can sign in for them there and no email reaches them. Sign-ups that wait for approval and claims stay on the live one. A group that has an account on the staging install keeps it, and one the live site doesn't have stays with its marathons. The rollback snapshot has the marathons and groups as they were, without those details, and puts them back when you import it on the staging install.
- **Push to Live** never changes the marathons or groups on the live site. Neither does a website bundle imported there.
- The Fellowship website on the other side stays as it is, and so does which of the two is on. If one of its pages already has the address of an incoming one, the incoming page gets its website's name at the end, such as `/about-marathon`, and the links to it follow.
- Both installs need the module to sync this website.

## Busy sites

Visitors who aren't signed in get a page the website made up to 30 seconds ago, until the next full minute at most. Anything saved shows at once. Groups and admins who are signed in always get a new page.

## Third-party work

- The place names, regions and postal codes in `app/marathons/places.db` are from
  [GeoNames](https://www.geonames.org), under
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), cut down and
  rearranged by `scripts/build_places.py`.
- The Google Meet, Microsoft Teams and Discord signs in
  `app/templates/marathons/_platform.html` are from
  [Simple Icons](https://simpleicons.org), CC0 1.0. The names and signs are
  trademarks of their owners.
