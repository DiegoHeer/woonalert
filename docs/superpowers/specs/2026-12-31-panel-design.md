# The new admin panel

Replaces the section "The panel" of the [first design](2026-12-30-woonalert-design.md). The
rules, the site readers, the data and the Pocket ID login stay as they are. The bot gets one small repair
(see "No old homes after a change").

- [Design system](2026-12-31-panel-design-system.html): colours, letters and parts. Approved by Diego.
- [Mockup](2026-12-31-panel-mockup.html): the pages, clickable, with invented data. Approved by Diego.

Where this text and the mockup differ, this text wins.

## Why

The panel of today is a ready-made admin theme: purple, with tables and one long form. Diego wants a
completely new panel that fits the new logo. The admin opens it to see if everything works and who
got which homes, and to change what a person looks for.

**Goals**
- One look at the first page tells if both sites work and how many homes were sent.
- It looks like the mockup, on a phone, a tablet and a big screen, in light and in dark.
- Everything the panel is used for today is still possible.

**What goes away:** the separate list of checks (they are in the windows, per day), the filters on answer,
way of allocation, town list and online, sorting by column, a free range of days for one person,
searching people by name, and deleting more people at once. With a few people and about 100 homes,
search and the filters below are enough.

**Not goals:** new functions for the bot, more admins with different rights, a Dutch panel, a chart
library, a JavaScript framework.

**It fails if** the admin needs more clicks than today for a common task, or if a change in the panel
does something else than the same change in Telegram.

## Approaches

- **A. Our own Django pages and one style file. Picked by Diego.** Looks exactly like the mockup, and
  one package less (django-unfold). More work now, and a later page is not made for us.
- **B. Keep django-unfold and paint it.** Less work, but People and Homes stay ordinary tables and forms.

## Look

The tokens, sizes and parts are in the design system. The rules that matter most:

- **Yellow means one thing: a home was sent.** Green is normal, red is a failure. A state never has
  only a colour; it also has its own form or word.
- The page follows the light or dark setting of the device. There is no switch.
- Gabarito for titles and Figtree for text. The font files are in the repo (both have the Open Font
  License). The panel loads nothing from other servers, except the pictures of homes.
- One column below 760 px. The content is at most 1120 px wide, in the middle of a bigger screen; the
  dark band behind it fills the whole width.
- Text has a contrast of at least 4.5. Everything works with the keyboard, with a visible focus.

## Pages

The bar at the top has the logo, **Today**, **People**, **Homes** and **Log out**. After an action the
same page comes back with one message at the top: what happened, and what to do if it failed.

### Today: `/`

`?day=2026-12-28` shows another day. Without it: today. The oldest day is 90 days ago, because older
homes are deleted. A day outside that range, or a text that is not a day, shows today.

**The dark band**
- Title: "3 homes sent today", "1 home sent today" or "No homes sent today". For another day: "3 homes
  sent on Mon 28 Dec". One home sent to two people counts as two, so it equals the table below.
- One or two lines on the sites. Today: "Both sites work.", or "Woonnet Rijnmond does not work. The last
  check failed at 14:00.". A site works when its last finished check was good. Then "Next check at 19:50."
  On another day: only how many checks failed, if any.
- One row of **windows** per site, with the times above it, the number of homes online, and **Check now**
  (only today). Check now does what it does today: it waits for the answer and shows the result.

**The windows.** There is one window for each planned check time (8, 10, 12, 14, 16, 18, 19:50, 20:01),
from the same list that plans the checks. A window lasts until the next check time; the last one lasts
until midnight. So the repeats at 20:03 and 20:06 and a hand-made check fall into the window of their
moment. What happens before 8:00 belongs to the first window. Every home sent on a day is then in
exactly one window, and the windows add up to the title.

| Window | When |
|---|---|
| Yellow, with a number | Homes of this site were sent in this window |
| Red, with `!` | The last finished check in this window failed, and no homes were sent |
| Yellow with a red edge | Homes were sent, but the last finished check failed |
| Green, empty | Checked, nothing sent |
| Dashed edge, with `–` | The time is past, but there was no check, for example because the app was off |
| Thin edge, empty | Still to come |

A click on a window that has checks shows them: the time, the number of homes, the homes it could not
read, and the full error. This works without JavaScript (`popover`).

A window that ended a short time ago can still be waiting for its check. It becomes "no check" 5 minutes
after its planned time.

**Homes sent per person.** A table of the 7 days up to the chosen day. Per person one line with the name and
the total, and below it one row per site, with a box for each day. A stronger yellow means more homes: 0,
1–2, 3–5, 6–9, 10 or more. The steps are the same for every person and week, so they can be compared. The
number is always in the box and a legend explains the colors. The rows per site are left out when a person
got nothing in these 7 days. Shown are people who can get homes now, and everybody who got a home in these
days, as today. A box is a link to exactly those homes on the Homes page. The arrows move 7 days. The table
fits on a phone without sliding. Diego picked this after the first build; the mockup shows an older form.

**Last homes sent.** The 5 homes that were sent last, and "See all homes". Each home has one sentence in
place of a list of people: "Sent 12:00 to Anna, Bo and Femke." and, when there is one, the answer: "Bo
applied. Anna said "Not for me"." Homes that fit nobody are only on the Homes page. Diego picked this after
the first build; the mockup still shows the older list per person.

### People: `/people/`

One line per person, by name: the name, the state (Gets homes, Paused, Setup not finished, Not joined
yet, No towns chosen), one sentence with what they look for, and the number of homes in the last 7 days. The sentence
never has the income or the birth year. The whole line is a link.

**Add a person** (`/people/new/`) asks only for a name and a language. "Save and make invite link" goes
to the page of the new person, with the link on it. The person answers the rest in the chat; the admin
can also fill it in.

### One person: `/people/<id>/`

- The form of the mockup, plus the **name**, which the mockup forgot. All towns are shown (12 and 9), in
  groups per site. The limits, the errors and the help texts stay as they are today.
- **Save changes** sends the person one message about what changed, and then saves and judges the homes
  again. The message goes first, so that a new home cannot arrive before it. If the message fails, the
  change is still saved, and the panel says that the person did not get the message.
- **Pause / Resume** is its own button and works at once. The person also gets a message about it.
  It is not shown for a person who has not finished the setup.
- **Make a new link** works at once and shows the link, with a Copy button. The text says that an older
  link stops working. The link is shown only this one time, as today.
- **Delete** first asks on a page of its own, which says what will be deleted.
- These three do not save the open form. The text next to them does not need to say so, but the browser
  warns before typed changes are lost.

**No old homes after a change.** The bot sends waiting homes every minute, in its own process. Between
saving and judging, it could send a home that fitted the old settings; after a long pause this is more
likely. So saving and judging become one step in the database (one transaction), in one shared function
that the panel and the chat both use. This is the small repair in the bot.

**No towns chosen** is a new state: the setup is done, but the person took away all towns in the chat and
gets nothing. The panel of today wrongly says "Gets homes".

### Homes: `/homes/`

Newest first, 30 per page. Each home has its picture, address, basic rent, bedrooms, how it is given out,
a link to the site, and "No longer online" when it is gone. Below it, sentences and not a list per person:
"Sent 18:00 to Anna and Bo." (with the day if it was not today) and the answers, "Fits Anna. Not sent yet.",
"Fits Anna, but the home is gone.", or "Fits nobody." The reasons, grouped by reason, open with a click on
"Why not?". Warnings that a person got are shown there too.

Filters: a street or town, a person, a site, and All / Sent / Hidden. They are in the address of the
page, so a link to a filter works. With a person chosen, Sent and Hidden are about that person, and only
that person is shown. Without a person, Sent is "sent to somebody" and Hidden is "judged, and hidden for
everybody". A link from the table on Today also gives a day; the page shows it as a small label that can
be removed.

A home without a picture, or with a broken one, shows the drawing of the design system. The browser does
not tell the housing site where the request comes from (`referrerpolicy="no-referrer"`).

## Safety

- **Every page is closed by default.** One middleware lets only a signed-in admin through. Open are only
  `/healthz`, the login and its callback, the pages "login cancelled" and "login failed", logging out,
  and static files. A new page can then not be
  forgotten.
- **Log out** ends on an open page "You are logged out" with a button to log in. It must not go to a
  closed page: Pocket ID would sign the admin in again at once.
- Everything that changes something is a POST with a CSRF token.
- With `DEBUG` and without a login server, the password form of Django is the login, as today.
- No income, birth year or chat number in lists, in addresses of pages or in the log.
- The panel keeps no history of changes, as today: it would keep data of people who erased theirs.

## Building it

- A new Django app `panel/` with views, a form, templates, one CSS file, and the fonts. `homes/overview.py`
  stays the place that counts. `homes/dashboard.py`, `homes/admin.py`, `people/admin.py`,
  `templates/admin/`, django-unfold and `django.contrib.admin` go away.
- JavaScript only for: copying the link, the drawing for a broken
  picture, and the warning about lost changes. Without it, all pages still work.
- No change in the database.

**Pull requests**, each with a review and a full test:
1. The message order and the one-step save, the style, the bar, the closed-by-default login, and Today. The old lists live at
   `/old/` for the moment.
2. People and one person.
3. Homes; the old panel and its packages go away. Then version 0.1.1.

There is no release between them.

## Tests

- The windows: each row of the table above, the repeats at 20:03, a check before 8:00, the change to
  summer time, and that they add up to the title.
- Every page: closed for a stranger; the tests go through the list of all addresses, so a new page is
  tested too.
- After a change or a pause, no home goes out that fitted only the old settings; in the panel and the chat.
- All rules of the form and the messages that exist today stay tested.
- End to end in Docker: sign in, look at Today, change a person and see the message, pause, check a site,
  find the home on Homes.
- By eye in a browser, before each pull request: 360, 768, 1280 and 1920 px, light and dark, with
  0, 1 and 6 people and with long names.

## Left to the builder

Names of files and functions, how the CSS is split, and the exact words of messages.
