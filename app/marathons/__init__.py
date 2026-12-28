# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon website: marathon meetings from many fellowships, posted by
the fellowships themselves.

  vocab.py          occasions, meeting kinds, formats and the default types
  settings.py       the site's settings, one JSON object on SiteSetting
  times.py          time zones: UTC in the database, a clock on the page
  queries.py        which marathons and meetings a visitor asked for
  search.py         finding them by words, places and near misses
  fold.py           text the way the search compares it
  places.py         countries, cities and postal codes, from places.db
  paging.py         long lists that grow on scrolling
  schedule.py       a marathon's meetings grouped by day and part of day
  calendar.py       the month, week and day calendars
  schedule_edit.py  saving a schedule
  importing/        reading one from a pasted list or a CSV file
  artwork.py        uploaded artwork and logos of groups
  files.py          those pictures in the File Browser
  logos.py          the website's own logo, for light and dark backgrounds
  accounts.py       fellowship accounts: sessions, sign-in limits, passwords
  drafting.py       saving, copying and publishing a marathon
  mail.py           the emails accounts and the admin get
  ics.py            calendar downloads
  seed.py           the fellowship types, pages and pictures (starter/) a new
                    site starts with
  context.py        what every page of the site renders with
  modules.py        the versions of the site's scripts, for the browser
  dispatch.py       which website answers a public address
  views.py          the public pages
  account_views.py  the fellowships' own pages, under /account
  second_factor.py  their two-factor sign-in: the code, and setting it up
  profile.py        what a group says about itself: checked and trimmed
  links.py          the web addresses people type in
  joining.py        the sign-up form and the accounts it asks for
  join_code.py      a sent form, kept until its email address is confirmed
  claims.py         a group's claim to a marathon the admins posted for it, and
                    handing it over (claim_views.py asks for one)
  editor.py         the marathon editor, open at a desk (desk.py): a
                    fellowship's account or TS Pro admin

The admin's screens are in app/routes/marathon_*.py, the page builder's
elements in app/builder/elements/marathon_parts.py. ``SiteSetting.site_kind``
says whether this website is on (app/site_kind.py).
"""
