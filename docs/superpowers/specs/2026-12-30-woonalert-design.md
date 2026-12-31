# woonalert: design

Status: approved by Diego on 2026-12-30, with the verification and review steps added. "Call" marks a choice made by Claude, not by Diego.

## Why

Someone who is new in the Rotterdam or The Hague region has little waiting time. They depend on
lotteries and on seeing every suitable home. Checking Woonnet Rijnmond and Woonnet Haaglanden
every day by hand, and working out which homes they may apply for, is slow and easy to get wrong.

woonalert tells a person on Telegram when a home appears that fits them, and says why it fits.

## Goals

- A Telegram message soon after a fitting home appears, with a link to the home page.
- Setup by tapping buttons, on an iPhone, in English or Dutch.
- An admin web panel where Diego sees what happens and can fix it.
- One Docker container on Diego's home server.
- Clean, minimal code: frameworks do the UI, login, database and chat plumbing.
- A new site (Pararius is the likely next one) is one new reader, with no change to matching,
  the bot or the panel.

## Not in version 1

Pararius and other sites, WhatsApp, AI features, a public API, more than one admin role.

## Must never happen

- The app applies for a home. Rijnmond rule 4.4f ends a registration when an automatic reaction
  is placed. The app never logs in to a housing site and never asks for those credentials.
- Personal data (names, income, chat ids, anyone's living situation) ends up in a git repo, a PR
  text or in logs.
- A good home is hidden without a visible reason.
- A broken site reader looks like "no homes today".

## Approaches considered

**Chat app.** Telegram (picked by Diego): free, has buttons, made for bots. WhatsApp: the
official route needs a business setup and can cost money; unofficial routes risk a number ban.
A free AI bot: no guarantee that it sends a message the moment a home appears.

**Admin panel.** Web page with Pocket ID login (picked by Diego). Admin buttons in Telegram: less
work, but long lists are hard to read.

**Base.** Django with its admin (picked by Diego): ready-made lists, forms, filters and
migrations; he uses it in `deal-finder` and `huismus-api`. FastAPI with SQLAdmin: one process,
but fewer ready-made parts and a separate migration tool.

## Stack

| Part | Choice |
|---|---|
| Language, tools | Python 3.14, `uv`, ruff (line length 120), pytest, as in `deal-finder` |
| Web and admin | Django 6.1, `django-unfold` theme, WhiteNoise, gunicorn |
| Login | `django-allauth`, OpenID Connect with Pocket ID |
| Bot and timed work | `python-telegram-bot` with its job queue, long polling |
| Site requests | `httpx` |
| Settings | `pydantic-settings`, `loguru`, as in the existing apps |
| Database | SQLite in WAL mode at `/data/app.sqlite3` |
| Processes | `honcho` starts `web` and `bot`; if one stops, the container stops and Docker restarts it |

There is no API of our own and no task queue service. Celery, Redis, Scrapy and Postgres from
`huismus-api` are too heavy here. Use that repo as a reference for Django conventions only.

## Parts

```
config/       settings, urls, env
sites/        base.py (Home data class, reader interface, registry), rijnmond.py, haaglanden.py
homes/        models, checking (run a site check), rules (does it fit?), admin
people/       Person model, preferences, invite links, admin
bot/          chat handlers, message texts, timed jobs, `runbot` command
```

### Site readers

A reader has a code, a display name, the list of municipalities it covers, and
`fetch() -> list[Home]`. It turns site data into one common `Home` shape: site, external id, url,
address, municipality, basic rent, bedrooms, allocation type (waiting time, lottery, DirectKans,
wish and wait, outside landlord, first to respond), target groups, conditions, priority rules,
published at, closes at. A field a site does not give is `None`, never a guess.

**Rijnmond.** `POST https://housing.mesh-router.embracecloud.nl/graphql`, header
`x-ec-tenant-id: woonnetrijnmond`, no login. Tested 2026-12-30: 68 homes in one request.
- `housingPublications` gives id, startTime, allocationProcess.name, and unit: slug, basicRent,
  location, numberOfBedrooms, availableFor, suitability. There is no `endTime` field. Schema
  introspection is switched off, so only use fields that are known to work.
- `housingPublicationMatchRules(publicationId)` gives `requirementMatchRules` (hard conditions)
  and `priorityMatchRules`: and/or trees with Dutch text at the ends, for example
  `een huishouden van 1 persoon en inkomen vanaf €&nbsp;30.251,- t/m €&nbsp;53.305,- per jaar`.
  Fetch it once per new home and store it.
- The place name can be a part of a municipality (Hoogvliet is in Rotterdam). The reader holds a
  small place-to-municipality map.
- Wish-and-wait ads can have rent 0. That means unknown.
- `Noatel/Huissie` on GitHub reads the same source. It has no licence: do not copy its code.

**Haaglanden.** `GET https://woonnethaaglanden-aanbodapi.zig365.nl/api/v1/actueel-aanbod`, no login.
This is the source the website itself uses. Tested 2026-12-30: 216 rows in one request, of which
187 are `isWoningruil` (home swap) and must be dropped. The other 29 equal the website's list.
- It gives rent, bedrooms, age limits, household size, children, and income rules per rent and
  household size (`relatieHuurInkomenRegels`). `inkomenUitzondering` is a wider income limit whose
  meaning is not documented: treat it as a warning.
- New-build projects (`objectType: project`) are separate rows with only a total-rent range, so their
  basic rent is unknown. `closingDate` is the last day to react. `einddatumAanmelden` is only the end of
  the newsletter sign-up: do not use it.
- An older feed (`getallobjects`) misses projects and income rules. Do not use it.

Neither feed is an official public API and no site terms on automatic reading were found. So:
few requests, an honest User-Agent without personal data, and no retry storms.

### Does it fit?

A pure function: `(home, preferences) -> verdict, reasons, warnings`. No database, no network.

1. **Hide** when something certainly does not fit: municipality not selected, rent above their
   maximum, too few bedrooms, a target group they are not in (age, large family), a hard condition
   they fail, or a rent and income mix that breaks a legal limit.
2. **Send with a warning** when something is unknown or only likely: a condition text the parser
   does not know, unknown rent, unknown place, or a priority rule. Priority rules about household size,
   children, age and income are judged: "Lower chance: families with children go first". Rules
   about where someone lives or works are only shown, not judged: "Priority for: people from
   Nissewaard". The app does not store a current town or job. (Call)
3. **Send** otherwise.

Reasons and warnings are stored as a code with values, and shown as plain words in the reader's
language: English in the panel, English or Dutch in the bot.

*Income, Rijnmond:* parse the condition texts. Parser tests use real saved examples. An unknown
text gives a warning, never a hide. In an "or" group one known pass is enough; hide only when all
branches certainly fail.

*Income, Haaglanden:* use the income rules that come with each home. An income that only passes the
wider limit gives a warning. There is no income table in our code.

A home or project whose end date has passed is hidden.

### Data

- **Person**: name, invite token, Telegram chat id, language, active, preferences
  (municipalities, highest rent, fewest bedrooms, yearly gross income, people in the home,
  children under 18, birth year, DirectKans reminder on or off). Preferences sit on this one
  record, so the panel and the bot always show the same values. Last change wins.
- **Home**: the common shape, first seen, last seen. Unique on site and external id.
- **Match**: person, home, fits or hidden, reasons, warnings, sent at, answer (applied, not for
  me). Unique on person and home, so nobody gets a home twice.
- **SiteCheck**: site, start, end, ok or failed, number of homes, error text.

Homes not seen for 90 days are deleted, with their matches. (Call)

### Timed work (Europe/Amsterdam)

- **Check both sites** at 08:00, 10:00, 12:00, 14:00, 16:00, 18:00, 19:50 and 20:01. New homes
  appear at 20:00; outside landlords post during the day. The 20:01 check matters most, because
  DirectKans closes at 20:15. If it fails, or finds no home published today at 20:00, repeat at
  20:03 and 20:06. (Call)
- **Send** every minute: all matches that fit and have no "sent at", for homes that are
  online and people who are ready (active, joined, and with at least one municipality). This makes a restart safe.
  Six or more waiting homes for one person go out as one list message instead of many. (Call)
- **DirectKans reminder** at 19:55, for people who have it on and have a Rijnmond municipality.
- **Heartbeat** every minute, used by the health check.

A reader that fails, or returns 0 homes where the previous check had some, counts as failed.
After 2 failed checks in a row the admin gets one Telegram message, and one more when it works
again. Users get nothing.

When preferences change, all homes that are still online are judged again. Homes already sent are
not sent again.

### The bot

Private: `/start <token>` from an invite link is the only way in. A token works once. Anyone else
gets one polite "this bot is private" reply.

First start: language, municipalities (grouped by region, with "all" per region), highest rent,
fewest bedrooms, people in the home, children, birth year, income. Buttons where the choices are
few; typing a number for income and birth year. Income and birth year can be skipped, which turns
that rule into a warning. The bot says that Diego can see and change these settings.

```
🏠 New home: Rotterdam, Kralingen
€959 basic rent · 2 bedrooms · lottery
✅ Fits your income and household
ℹ️ Priority for: people from Rotterdam
[Open home]  [I applied]  [Not for me]
```

The first picture of the home shows above the text. List messages have no pictures.

Commands: `/settings`, `/today` (today's homes again), `/pause`, `/help`, `/delete` (erases their
data after a confirm). All bot texts use Django translations, English and Dutch.

### The panel

At `woonalert.dynabase.nl`, in English. (Call: English only.)

- **Start page:** status per site (last check, number of homes, error) with "Check now"; the
  daily overview; the latest homes with "sent" or "hidden: reason".
- **Daily overview:** one row per day and person, one column per site, plus a total. It counts
  homes sent that day in Amsterdam time, each once per person. Filter on person and dates. A
  number links to those homes. ⚠️ marks a day with a failed check for that site. Site columns come
  from the registry, so a new site adds its own column.
- **People:** list (without income), edit form with all preferences (with income), pause, create
  an invite link. After an admin saves changed preferences, the bot tells that person what
  changed. If that message fails, the panel says so; the change stays.
- **Homes, matches, checks:** read-only Django admin lists with filters.

Login: Pocket ID only, and only for e-mail addresses in the `ADMIN_EMAILS` setting. Every other
login is refused. No password login in production.

## Safety

- Secrets come from the environment: `DJANGO_SECRET_KEY`, `TELEGRAM_BOT_TOKEN`,
  `TELEGRAM_BOT_NAME` (not secret, for invite links),
  `OIDC_CLIENT_SECRET`, `ADMIN_EMAILS`, `ADMIN_CHAT_ID`.
- `httpx` logging stays at WARNING, because Telegram request URLs contain the bot token.
- Logs use person ids, never names, income or chat ids.

## Running it

**App repo:** new `DiegoHeer/woonalert` on GitHub, public like `deckview`, so the server can pull
the image without a login. (Call: Diego can choose private instead.) CI runs lint and tests, then
builds `ghcr.io/diegoheer/woonalert:<version>`.

**Homelab repo:** one `woonalert` service in `services/tools/docker-compose.yaml`: Traefik labels
like `deckview`, data at `/home/diego/services_data/tools/woonalert/data:/data`, secrets in
`services/tools/woonalert.enc.env`, `restart: unless-stopped`, a health check, and a Homarr tile
through the `syncing-homarr` skill. Commit format there is `Services|Add: ...`.

`/healthz` is ok when the web process answers and the bot heartbeat is under 5 minutes old.
Migrations run at container start, before the two processes.

**Steps for Diego by hand:** create the bot with @BotFather, create the Pocket ID client, fill the
encrypted secrets file.

## Tests

- Readers: against saved real responses with no personal data. No live calls in CI.
- Rules: a table of cases, with invented people only.
- Checks: new home, seen home, failed site, 0 homes, changed preferences, no double sending.
- Bot: setup flow and private access, with Telegram faked.
- Panel: overview numbers, ⚠️ on failed days, refused login.

## Verification

Unit tests are not enough. Every PR is also checked end to end, on the real Docker image:

1. **`make verify`** builds the image, starts the one container next to a fake Telegram server and
   stub housing sites, and runs the end-to-end tests. It grows with every PR and always runs all
   earlier checks too. CI runs it as well.
2. **Live check**: the same image against the real sites, and from the bot PR on also real
   Telegram, compared with what the websites show. Not in CI, to keep requests to the sites few.

Both run before Diego looks at the work, and again after review fixes. The PR text lists what was
checked and the result, without personal data.

## The path of every PR

1. Build in a git worktree.
2. `make verify` and the live check pass.
3. Stop: Diego looks at the result and gives his OK.
4. Commit, push, open the PR.
5. Run `/review-pr`. Diego approved the recommended triage in advance, so there is no stop there.
   Exception: a finding that would change what this document says goes to Diego.
6. CI is green, and `make verify` and the live check pass again on the final commit.
7. Merge with a merge commit. Remove the worktree and branch.

## Order of work

Each PR has about 600 lines of source at most, with tests counted separately:
1. Project base, Docker image, CI, models, both site readers.
2. Rules and checks.
3. Bot.
4. Panel and login.
5. Release, and the homelab PR. After that merge, `/verify-deploy`-style checks on the server.

## Left to the builder

Exact texts, layout details within Unfold, internal names, and test tooling.
