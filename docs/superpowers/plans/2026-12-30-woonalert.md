# woonalert Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Telegram bot that alerts a person when a social or mid-price rental home that fits them appears at Woonnet Rijnmond or Woonnet Haaglanden, with a web panel for the admin.

**Architecture:** One Django project, two processes in one container: `web` (the admin panel) and `bot` (Telegram polling plus timed jobs). They share one SQLite file. Site readers turn site data into one `HomeData` shape; a pure rules function judges it per person; matches wait in the database until the bot sends them.

**Tech Stack:** Python 3.14, uv, Django 6.1, django-unfold, django-allauth, python-telegram-bot 22, httpx, pydantic-settings, loguru, honcho, gunicorn, WhiteNoise, SQLite, pytest, ruff.

**Spec:** [`docs/superpowers/specs/2026-12-30-woonalert-design.md`](../specs/2026-12-30-woonalert-design.md)

## Global Constraints

- Never place a reaction on a home, never log in to a housing site, never ask for those credentials.
- No personal data in git, PR texts or logs. Logs use person ids. Test people are invented.
- Do not copy code from `Noatel/Huissie` (no licence).
- `httpx` logger at WARNING: Telegram URLs contain the bot token.
- Time zone `Europe/Amsterdam`. Store aware datetimes.
- Money is `Decimal`, never `float`. Parse JSON numbers with `parse_float=Decimal`.
- Ruff line length 120. Type hints everywhere. Comments only for a why the code cannot show.
- Conventional Commits, atomic. In `gitops-homelab`: `Category|Action: description`.
- About 600 lines of source per PR, tests counted separately. Over that: split the PR.
- Commit steps inside a PR run only after Diego's OK on that PR, in task order, one commit per task.

## The PR loop (used at the end of every PR)

- [ ] **L1** `make lint && make test && make verify` → all pass.
- [ ] **L2** Run the PR's "Live check" steps. Write down each check and its result.
- [ ] **L3** Stop. Show Diego the results and the diff summary. Wait for his OK.
- [ ] **L4** Run the tasks' commit steps, push, `gh pr create`. The body lists the checks and results.
- [ ] **L5** Run the `review-pr` skill on the PR. At its triage step take the recommended triage without stopping (Diego approved this on 2026-12-30). Stop only for a finding that would change what the spec says.
- [ ] **L6** Watch CI with `gh pr checks --watch`. Fix lint, format and simple type failures. Show Diego anything else.
- [ ] **L7** Repeat L1 and L2 on the final commit.
- [ ] **L8** `gh pr merge --merge`, then remove the worktree and branch.

## Review Focus

1. A rent exactly on a limit (€740.12, €959.71, €1,263.32) belongs to the lower group; one cent more does not. → Task 4
2. A person who skipped income and birth year still gets homes, with a warning. → Task 4
3. One malformed home in a feed is skipped and logged; the other homes still go through. If over half are malformed, the check fails. → Task 2
4. A person who blocked the bot is set to inactive, and the others still get their messages. → Task 7
5. A list of 40 homes is split so that no message is over Telegram's 4096 characters. → Task 7

## File map

```
config/env.py settings.py urls.py wsgi.py health.py
sites/base.py rijnmond.py haaglanden.py registry.py
homes/models.py conditions.py income.py rules.py checking.py overview.py admin.py
homes/management/commands/check_sites.py
people/models.py admin.py
bot/render.py setup.py handlers.py delivery.py jobs.py app.py notify.py
bot/management/commands/runbot.py
locale/nl/LC_MESSAGES/django.po
templates/admin/index.html
tests/fixtures/{rijnmond,rijnmond_rules,haaglanden}.json
tests/e2e/{compose.yaml,fake_telegram.py,stub_sites.py,test_*.py}
Dockerfile Procfile entrypoint.sh Makefile .github/workflows/ci.yml README.md
```

---

# PR 1: base, image, site readers

### Task 0: GitHub repo and worktree

- [ ] Commit the spec and this plan on `main`: `docs: add design and implementation plan`.
- [ ] `gh repo create DiegoHeer/woonalert --public --source . --push`.
- [ ] Create a worktree for branch `feat/site-readers` (superpowers:using-git-worktrees).

### Task 1: Project that runs as one container

**Files:** Create `pyproject.toml`, `manage.py`, `config/*`, `Dockerfile`, `Procfile`, `entrypoint.sh`, `Makefile`, `.github/workflows/ci.yml`, `.gitignore`, `.dockerignore`, `README.md`, `tests/e2e/compose.yaml`, `tests/e2e/test_container.py`, `tests/test_health.py`

**Interfaces — Produces:**
- `config.env.env` with: `django_secret_key`, `allowed_hosts`, `app_url`, `database_path="data/app.sqlite3"`, `telegram_bot_token=""`, `telegram_base_url="https://api.telegram.org/bot"`, `admin_chat_id: int | None`, `admin_emails=""`, `oidc_issuer`, `oidc_client_id`, `oidc_client_secret`, `rijnmond_url`, `haaglanden_url`, `delivery_seconds=60`, `debug=False`
- `GET /healthz` → 200 or 503 with JSON `{"web": bool, "bot": bool}`
- `config.health.beat() -> None` and `bot_alive(now: datetime) -> bool`; the heartbeat is the modified time of `<database folder>/bot.heartbeat`, limit 5 minutes
- `make lint | test | verify | dev`

- [ ] **Step 1: Failing tests**

```python
def test_health_is_ok_with_fresh_heartbeat(client, heartbeat_age):
    heartbeat_age(minutes=1)
    assert client.get("/healthz").status_code == 200

def test_health_fails_with_old_heartbeat(client, heartbeat_age):
    heartbeat_age(minutes=6)
    response = client.get("/healthz")
    assert response.status_code == 503
    assert response.json() == {"web": True, "bot": False}

def test_production_refuses_default_secret_key():
    result = run_manage("check", DEBUG="false", DJANGO_SECRET_KEY="")
    assert result.returncode != 0
```

- [ ] **Step 2:** `uv run pytest tests/test_health.py -v` → FAIL.
- [ ] **Step 3:** Implement. SQLite options: WAL, `busy_timeout` 5000, `transaction_mode` `IMMEDIATE`. Until PR 3, `runbot` only calls `beat()` every minute.
- [ ] **Step 4:** Image: `ghcr.io/astral-sh/uv:python3.14-bookworm-slim`, non-root user, volume `/data`, port 8000. `entrypoint.sh` runs `migrate`, then `exec honcho start`. `Procfile` has `web` (gunicorn, 2 workers) and `bot` (`python manage.py runbot`). `HEALTHCHECK` calls `/healthz` with Python.
- [ ] **Step 5:** `make verify` builds the image, starts `tests/e2e/compose.yaml`, runs `pytest -m e2e`, and always stops the containers. First e2e tests:

```python
def test_container_becomes_healthy(app): assert app.wait_healthy(seconds=60)
def test_container_stops_when_bot_dies(app):
    app.exec("pkill -f runbot"); assert app.wait_restarted(seconds=60)
def test_data_survives_restart(app): ...  # create a Django user, restart, assert it still exists
```

- [ ] **Step 6:** CI on pull requests and `main`: lint, test, verify.
- [ ] **Step 7:** `make lint && make test && make verify` → PASS.
- [ ] **Step 8:** Commit `feat: add project base with one-container image`.

### Task 2: Site readers

**Files:** Create `sites/*`, `tests/fixtures/*.json`, `tests/sites/test_rijnmond.py`, `tests/sites/test_haaglanden.py`

**Interfaces — Produces:**

```python
class Allocation(StrEnum):
    WAITING_TIME; LOTTERY; DIRECT_KANS; WISH_AND_WAIT; OUTSIDE_LANDLORD; FIRST_TO_RESPOND; OTHER

class Rule(TypedDict, total=False):   # and/or tree, text at the ends
    name: str; and_: list["Rule"]; or_: list["Rule"]

@dataclass(frozen=True)
class HomeData:
    site: str; external_id: str; url: str; address: str; place: str
    municipality: str | None; rent: Decimal | None; bedrooms: int | None
    allocation: Allocation; min_age: int | None; max_age: int | None
    large_family: bool; other_groups: tuple[str, ...]
    requirements: Rule | None; priorities: Rule | None
    published_at: datetime | None; closes_at: datetime | None

class SiteReader(ABC):
    code: str; name: str; municipalities: tuple[str, ...]
    def fetch(self, client: httpx.Client) -> list[HomeData]
    def with_rules(self, client: httpx.Client, home: HomeData) -> HomeData  # default: returns home

class SiteError(Exception)
READERS: dict[str, SiteReader]   # sites/registry.py; keys "rijnmond", "haaglanden"
```

- [ ] **Step 1:** Save one real response per source as fixtures. Cut to about 12 homes that cover every allocation type and group, plus a home-swap row, a rent of 0 and one malformed row. Remove photos.
- [ ] **Step 2: Failing tests**

```python
def test_rijnmond_maps_a_home(rijnmond_homes):
    home = rijnmond_homes["Ganzenhoek 30"]
    assert (home.rent, home.bedrooms, home.place) == (Decimal("937.23"), 3, "Spijkenisse")
    assert home.municipality == "Nissewaard"
    assert home.allocation is Allocation.WAITING_TIME

def test_rijnmond_rent_zero_is_unknown(rijnmond_homes): assert rijnmond_homes["Willem de Zwijgerlaan 14"].rent is None
def test_rijnmond_part_of_town(rijnmond_homes): assert rijnmond_homes["Viskaarweg 132"].municipality == "Rotterdam"
def test_rijnmond_unknown_place_has_no_municipality(): ...   # "Nergenshuizen" → None
def test_rijnmond_age_groups(): ...  # SENIORS55_PLUS → (55, None); YOUNG_PEOPLE21_UP_TO27 → (21, 27)
def test_rijnmond_rules_keep_the_tree_without_nbsp(): ...
def test_haaglanden_drops_home_swaps(haaglanden_homes): assert "Voorbeeldlaan 1" not in haaglanden_homes
def test_haaglanden_link(haaglanden_homes):
    assert haaglanden_homes["Sint Martinuslaan 280"].url.endswith(
        "/aanbod/nu-te-huur/te-huur/details/268301-sintmartinuslaan-280-voorburg")
def test_haaglanden_senior_home(haaglanden_homes): assert haaglanden_homes["Managuahof 58"].min_age == 55
def test_one_bad_row_is_skipped(reader): ...          # n - 1 homes, one warning log
def test_mostly_bad_rows_is_an_error(reader): ...     # raises SiteError
def test_http_500_and_graphql_errors_are_site_errors(reader): ...
```

- [ ] **Step 3:** `uv run pytest tests/sites -v` → FAIL.
- [ ] **Step 4:** Implement both readers. Timeout 30 s, no automatic retries, User-Agent `woonalert/<version>`. Use only GraphQL fields named in the spec. Rijnmond: 100 per page, follow `endCursor`, 20 pages at most. Unknown allocation name → `OTHER`; unknown group → `other_groups`.
- [ ] **Step 5:** Open 3 Haaglanden home pages and confirm that `amountOfRooms` is the number of bedrooms. If it counts all rooms, set `bedrooms = rooms - 1` and add a test for it.
- [ ] **Step 6:** Tests → PASS. Commit `feat: add readers for Woonnet Rijnmond and Haaglanden`.

### Task 3: Models and `check_sites --dry-run`

**Files:** Create `homes/models.py`, `people/models.py`, migrations, `homes/management/commands/check_sites.py`, `tests/homes/test_check_sites_command.py`, `tests/e2e/stub_sites.py`

**Interfaces — Produces:**
- `Home`: the `HomeData` fields plus `first_seen`, `last_seen`, `online: bool`. Unique `(site, external_id)`. `Home.to_data() -> HomeData`
- `SiteCheck`: `site`, `started_at`, `finished_at`, `ok`, `home_count`, `error`
- `Person`: `name`, `invite_token` (unique, nullable), `chat_id` (unique, nullable), `language` (`en`/`nl`), `active`, `municipalities: list[str]` (JSON), `max_rent`, `min_bedrooms`, `income`, `people=1`, `children=0`, `birth_year`, `directkans_reminder=True`. Income and birth year nullable
- `Match`: `person`, `home`, `fits`, `reasons`, `warnings` (JSON lists of `{"code": str, "values": dict}`), `sent_at`, `answer` (`applied`/`not_for_me`/empty), `created_at`. Unique `(person, home)`
- `manage.py check_sites [--site CODE] [--dry-run]`: dry run prints homes and stores nothing

- [ ] **Step 1:** Failing test: dry run against the stub prints one line per home and leaves `Home.objects.count() == 0`.
- [ ] **Step 2:** Run → FAIL. Implement. Run → PASS.
- [ ] **Step 3:** e2e: `stub_sites.py` serves the fixtures over HTTP; `test_dry_run_reads_both_sites` runs the command in the container and finds the fixture addresses.
- [ ] **Step 4:** Commit `feat: add models and a dry-run site check`.

**Live check PR 1**
- [ ] Run the image with `check_sites --dry-run` on the real sites. Each site returns more than 0 homes.
- [ ] In a browser, compare the number of homes per site, and rent, bedrooms and place of 5 homes per site.
- [ ] Run the PR loop.

---

# PR 2: rules and checks

> Changed in PR 1: the Haaglanden source gives real income rules per home, stored as limits in `Rule`.
> So `homes/income.py`, `income_check` and `old_income_table` are dropped. The Haaglanden rows in Task 4
> are tested with rules from the fixture instead of a table. New reason code: `closed`.
>
> Changed in PR 2: `judge` takes the moment, not the year. Reasons are `closed`, `place`, `rent`, `bedrooms`,
> `large_family`, `people`, `children`, `income` and `age`. Warnings are `unknown_*`, `*_not_set`, `age_unsure`,
> `special_case`, `lower_chance`, `priority_for` and `priority_unsure`. A large family is 5 people or more, as the live homes ask.

### Task 4: Does it fit?

**Files:** Create `homes/conditions.py`, `homes/income.py`, `homes/rules.py`, `tests/homes/test_conditions.py`, `test_income.py`, `test_rules.py`

**Interfaces — Produces:**

```python
class Outcome(Enum): PASS; FAIL; UNKNOWN

@dataclass(frozen=True)
class Preferences:
    municipalities: frozenset[str]; max_rent: Decimal | None; min_bedrooms: int
    income: int | None; people: int; children: int; birth_year: int | None

def evaluate(rule: Rule | None, prefs: Preferences, year: int) -> tuple[Outcome, list[str]]
    # the list holds texts that failed or are unknown; None → (PASS, [])
def income_check(home: HomeData, prefs: Preferences, year: int) -> tuple[Outcome, Note | None]   # Haaglanden only

@dataclass(frozen=True)
class Note: code: str; values: dict[str, str]
@dataclass(frozen=True)
class Verdict: fits: bool; reasons: list[Note]; warnings: list[Note]
def judge(home: HomeData, prefs: Preferences, year: int) -> Verdict
```

Reason codes: `place`, `rent`, `bedrooms`, `age`, `large_family`, `condition`, `income_limit`.
Warning codes: `unknown_rent`, `unknown_place`, `unknown_bedrooms`, `unknown_group`, `unknown_condition`, `lower_chance`, `priority_for`, `cheap_social_income`, `middle_rent_income`, `income_not_set`, `old_income_table`.

**Rules the tests do not show by themselves:** AND: any FAIL → FAIL; all PASS → PASS; else UNKNOWN. OR: any PASS → PASS; all FAIL → FAIL; else UNKNOWN. Age is `year - birth_year`. State pension age (AOW) is 67. "met eigen vermogen, ouder dan de AOW-leeftijd" is FAIL below 67, else UNKNOWN. Large family means 4 or more children.

- [ ] **Step 1: Failing condition tests**, one row per phrase, person = 1 adult, income 45,000, born 1990:

```python
@pytest.mark.parametrize(("text", "expected"), [
    ("een huishouden van 1 persoon en inkomen vanaf € 30.251,- t/m € 53.305,- per jaar en jonger dan de AOW-leeftijd", PASS),
    ("een huishouden van 1 persoon en inkomen vanaf € 53.306,- per jaar", FAIL),
    ("een huishouden van 2 personen of meer en inkomen vanaf € 58.864,- per jaar", FAIL),
    ("een huishouden van 1 persoon en inkomen t/m € 30.250,- per jaar en jonger dan de AOW-leeftijd", FAIL),
    ("een huishouden van 1 persoon met eigen vermogen, ouder dan de AOW-leeftijd en inkomen t/m € 53.305,- per jaar", FAIL),
    ("een huishouden van minimaal 3 en maximaal 4 personen", FAIL),
    ("een huishouden van minimaal 1 en maximaal 2 personen", PASS),
    ("minimaal 1 kind jonger dan 18 jaar", FAIL),
    ("Inwoners uit de gemeente 'Nissewaard'", UNKNOWN),
])
```

Plus `test_or_passes_with_one_pass`, `test_or_with_unknown_is_not_fail`, `test_and_fails_with_one_fail`, `test_missing_income_is_unknown`.

- [ ] **Step 2: Failing rules tests**

```python
def test_outside_home_above_income_is_hidden(): ...   # reasons == [condition]
def test_unknown_condition_is_sent_with_warning(): ...
def test_priority_town_is_shown_not_judged(): ...     # fits, warnings == [priority_for]
def test_priority_for_families_lowers_chance(): ...   # fits, warnings == [lower_chance]
def test_unknown_place_is_sent_with_warning(): ...
def test_hidden_home_lists_every_reason(): ...        # place and bedrooms both present
def test_no_income_or_birth_year_still_fits(): ...    # Review Focus 2: warning income_not_set

@pytest.mark.parametrize(("rent", "income", "people", "fits", "warning"), [   # Haaglanden, 2027. Review Focus 1
    ("740.12", 45_000, 1, True, "cheap_social_income"),
    ("740.13", 45_000, 1, True, None),
    ("793.18", 45_000, 3, True, "cheap_social_income"),
    ("959.71", 53_305, 1, True, None),
    ("959.71", 53_306, 1, False, None),
    ("959.72", 53_306, 1, True, None),
    ("1263.32", 45_000, 1, True, "middle_rent_income"),
    ("1263.32", 72_788, 1, False, None),
])
```

- [ ] **Step 3:** Run → FAIL. Implement with the 2027 table from the spec. Run → PASS.
- [ ] **Step 4:** Commit `feat: judge if a home fits a person`.

### Task 5: Site checks that store matches

**Files:** Create `homes/checking.py`, `tests/homes/test_checking.py`; modify `check_sites.py`; add e2e test

**Interfaces — Produces:**
- `run_check(code: str) -> SiteCheck`: reads the site, updates homes, judges homes for active people who finished setup. Never raises for a site failure
- `rejudge(person: Person) -> None`: judges all online homes again; never changes a match that has `sent_at`
- `failures_in_a_row(code: str) -> int`
- `delete_old_homes(now: datetime) -> int`

- [ ] **Step 1: Failing tests**

```python
def test_new_home_creates_a_match_per_person(): ...
def test_second_check_creates_nothing_new(): ...
def test_rules_are_fetched_once_per_home(): ...         # with_rules called once over two checks
def test_missing_home_goes_offline_and_can_return(): ...
def test_zero_homes_after_some_is_a_failure(): ...      # ok False, homes stay online
def test_failed_rules_request_keeps_home_with_warning_and_retries_next_check(): ...
def test_rejudge_adds_newly_fitting_homes(): ...
def test_rejudge_leaves_sent_matches(): ...
def test_person_without_chat_gets_no_matches(): ...
def test_homes_unseen_for_90_days_are_deleted(): ...    # 90 days goes, 89 days stays
```

- [ ] **Step 2:** Run → FAIL. Implement: site requests outside the database transaction, writes inside one. Run → PASS.
- [ ] **Step 3:** e2e `test_check_stores_fits_and_hidden_reasons`: stub sites, one invented person, run `check_sites` in the container, assert one known fit and one known hidden reason.
- [ ] **Step 4:** Commit `feat: store matches after each site check`.

**Live check PR 2**
- [ ] With the image and an invented person (1 adult, income 45,000, all municipalities, rent up to 1,263), run a real check of both sites.
- [ ] Open 3 fitting and 5 hidden homes per site in a browser. The page must agree with the verdict or the reason. Fewer available: check all of them.
- [ ] List every `unknown_condition` text. Add common ones to the parser, with a test.
- [ ] Run the PR loop.

---

# PR 3: the bot

> Changed while building: this is two PRs, Task 6 and Task 7, because of the size. The open question is stored on
> `Person.asking` instead of in a `ConversationHandler`, so a restart during the setup loses nothing. A person gets
> homes only when `setup_done` is set. `notify.send_text` moves to Task 9, its only user is the panel. Messages about
> one home show its first picture.

### Task 6: Private access and setup

**Files:** Create `bot/render.py`, `setup.py`, `handlers.py`, `app.py`, `locale/nl/...`, `tests/bot/test_setup.py`, `test_access.py`, `test_render.py`, `tests/e2e/fake_telegram.py`; modify `runbot.py`, `people/models.py`

**Interfaces — Produces:**
- `Person.invite() -> str` sets a new token and returns `https://t.me/<bot>?start=<token>`; token from `secrets.token_urlsafe(16)`
- `bot.app.build_app() -> Application`
- `render_note(note: Note, language: str) -> str`, `render_home(match: Match) -> tuple[str, InlineKeyboardMarkup]`, `render_list(matches: list[Match], language: str) -> list[str]`
- Commands `/start /settings /today /pause /help /delete`

- [ ] **Step 1: Failing tests**

```python
def test_stranger_gets_private_reply_and_no_record(): ...
def test_token_works_once(): ...
def test_joined_person_starting_again_sees_settings(): ...
def test_setup_in_dutch_saves_all_preferences(): ...    # taps through every question, then rejudge is called
def test_income_accepts_dutch_and_plain_numbers(): ...  # "46.700", "46700", "€ 46.700" → 46700; "veel" asks again
def test_income_and_birth_year_can_be_skipped(): ...
def test_one_setting_can_change_alone(): ...
def test_pause_stops_and_resumes(): ...
def test_delete_needs_confirm_and_erases_person_and_matches(): ...
def test_every_note_code_has_english_and_dutch_text(): ...
def test_all_texts_are_translated(): ...                # no empty or fuzzy entries in django.po
```

- [ ] **Step 2:** Run → FAIL. Implement with `ConversationHandler` and inline buttons; municipalities come from `READERS`, grouped by site, with "All". Use Django's async ORM in handlers. The last setup message says that the admin can see and change these settings. Escape site text for HTML messages.
- [ ] **Step 3:** Run → PASS. Commit `feat: add private bot with setup in English and Dutch`.

### Task 7: Delivery and timed jobs

**Files:** Create `bot/delivery.py`, `jobs.py`, `notify.py`, `tests/bot/test_delivery.py`, `test_jobs.py`; modify `app.py`

**Interfaces — Produces:**
- `async deliver(bot: Bot) -> None`
- `notify.send_text(chat_id: int, text: str) -> bool` (sync, for the panel; False on failure)
- `schedule(app: Application) -> None`

- [ ] **Step 1: Failing tests**

```python
def test_sends_once_and_sets_sent_at(): ...
def test_five_homes_are_five_messages_six_are_one_list(): ...
def test_forty_homes_are_split_under_4096_characters(): ...      # Review Focus 5
def test_blocked_person_is_deactivated_and_others_still_get_homes(): ...   # Review Focus 4
def test_network_error_keeps_match_for_next_minute(): ...
def test_paused_person_and_offline_home_are_not_sent(): ...   # use Person.objects.ready() and home.online
def test_applied_and_not_for_me_are_saved(): ...
def test_check_times(): ...    # exactly 08 10 12 14 16 18, 19:50, 20:01 Amsterdam time
def test_evening_check_repeats_only_when_needed(): ...   # 20:03 and 20:06 after a failure or no home published today at 20:00
def test_admin_hears_after_two_failures_once_and_on_recovery(): ...
def test_directkans_reminder_only_for_people_with_rijnmond_towns_and_setting_on(): ...
```

- [ ] **Step 2:** Run → FAIL. Implement with the bot's `JobQueue`. Site checks run in a thread so that chat stays responsive. Respect Telegram's `RetryAfter`. Delete old homes daily at 03:00. Run → PASS.
- [ ] **Step 3:** e2e with `fake_telegram.py` (answers `getMe`, `getUpdates`, `sendMessage`, `editMessageText`, `answerCallbackQuery`; records calls) and `DELIVERY_SECONDS=2`: invite → setup by taps → stub check → alert arrives → restart container → no second alert.
- [ ] **Step 4:** Commit `feat: send alerts and run timed checks`.

**Live check PR 3**
- [ ] Diego creates a separate test bot with @BotFather and puts the token in a local, ignored `.env`.
- [ ] Diego opens the invite link on his phone, does the setup, and taps every button once, in both languages.
- [ ] A real site check sends real homes. Diego opens 2 links on his phone.
- [ ] Let it run over one 20:00. The 20:01 check runs and the 19:55 reminder arrives. If a DirectKans home was online, confirm it was sent before 20:15; if none was, write that down.
- [ ] Search the container log for the token, chat id and income → not found.
- [ ] Run the PR loop.

---

# PR 4: panel and login

### Task 8: Pocket ID login

**Files:** Modify `config/settings.py`, `config/urls.py`; create `config/login.py`, `tests/test_login.py`; add `ghcr.io/navikt/mock-oauth2-server` to the e2e compose file

**Interfaces — Produces:** `AdminOnlyAdapter(DefaultSocialAccountAdapter)`: allows only verified e-mails in `ADMIN_EMAILS` (case ignored) and gives them admin rights.

- [ ] **Step 1: Failing tests:** `test_listed_email_becomes_admin`, `test_unlisted_email_is_refused_without_a_user`, `test_unverified_email_is_refused`, `test_removed_email_loses_access_at_next_login`, `test_password_login_is_off_in_production`, `test_anonymous_goes_to_pocket_id`.
- [ ] **Step 2:** Run → FAIL. Implement with allauth's `openid_connect` provider and PKCE; set `SECURE_PROXY_SSL_HEADER` and `CSRF_TRUSTED_ORIGINS` from `APP_URL`. Run → PASS.
- [ ] **Step 3:** Commit `feat: sign in to the panel with Pocket ID`.

### Task 9: People, start page and daily overview

**Files:** Create `homes/overview.py`, `homes/admin.py`, `people/admin.py`, `templates/admin/index.html`, `tests/homes/test_overview.py`, `tests/test_panel.py`

**Interfaces — Produces:**

```python
@dataclass(frozen=True)
class SiteCount: site: str; count: int; check_failed: bool
@dataclass(frozen=True)
class OverviewRow: day: date; person: Person; sites: list[SiteCount]; total: int
def daily_overview(start: date, end: date, person: Person | None = None) -> list[OverviewRow]  # newest day first
```

- [ ] **Step 1: Failing overview tests**

```python
def test_counts_sent_homes_per_day_person_and_site(): ...
def test_home_sent_at_2330_amsterdam_counts_for_that_day(): ...   # winter and summer time
def test_hidden_and_unsent_homes_are_not_counted(): ...
def test_failed_check_marks_only_that_site_and_day(): ...
def test_active_person_without_matches_has_a_zero_row(): ...
def test_new_reader_adds_a_column(): ...
```

- [ ] **Step 2: Failing panel tests**

```python
def test_people_list_hides_income(): ...
def test_saving_preferences_rejudges_and_tells_the_person_what_changed(): ...
def test_failed_message_shows_a_panel_warning_and_keeps_the_change(): ...
def test_saving_without_changes_sends_nothing(): ...
def test_invite_action_shows_a_link(): ...
def test_check_now_runs_one_site(): ...            # POST only
def test_count_links_to_those_matches(): ...
def test_homes_matches_and_checks_are_read_only(): ...
def test_start_page_shows_hidden_reason_in_words(): ...
```

- [ ] **Step 3:** Run → FAIL. Implement with Unfold's `ModelAdmin`, actions and dashboard callback. No custom JavaScript. Run → PASS.
- [ ] **Step 4:** e2e: sign in through the mock login, change the highest rent, see the bot message at the fake Telegram, press "Check now", see the count in the overview; an unlisted e-mail is refused.
- [ ] **Step 5:** Commit `feat: add admin panel with daily overview`.

**Live check PR 4**
- [ ] Open the panel in a real browser, at desktop and phone width. Take screenshots with invented people.
- [ ] Change a preference in the panel → the test bot tells the phone, and `/settings` shows the new value. Change it in Telegram → the panel shows it.
- [ ] Press "Check now" for both real sites. Compare the overview number with the messages on the phone.
- [ ] Point `RIJNMOND_URL` to a wrong address → the panel shows the error and ⚠️, and after 2 failures the admin gets one message.
- [ ] Run the PR loop.

---

# PR 5: release and homelab

### Task 10: Publish the image (woonalert repo)

- [ ] CI: on a tag `v*`, run all checks, then push `ghcr.io/diegoheer/woonalert:<version>` for amd64 with the workflow's own token.
- [ ] README: what it does, every setting, how to add a site reader, that it never applies for a home.
- [ ] Commit `ci: publish tagged images` and `docs: describe setup and site readers`. Run the PR loop; the live check is L1 plus one full phone round trip.
- [ ] After the merge, tag `v1.0.0`. Confirm that the server can pull the image without a login. If not, Diego makes the package public on GitHub.

### Task 11: Homelab service (`~/Projects/gitops-homelab`, own worktree)

**Files:** Modify `services/tools/docker-compose.yaml`; create `services/tools/woonalert.enc.env`

- [ ] Diego: create the real bot, create the Pocket ID client with callback `https://woonalert.dynabase.nl/accounts/oidc/pocketid/login/callback/`, and fill the secrets with `sops`. Claude never sees the values.
- [ ] Add the `woonalert` service as in the spec, following `deckview`, with a 512M memory limit. Read the repo's docs on DocoCD and ADRs first; add an ADR only if its rules ask for one.
- [ ] `docker compose config` and `uv run yamllint .` pass.
- [ ] Run the PR loop, with commit `Services|Add: included woonalert for rental home alerts`. Here L1 is this repo's own lint, and L2 is running the exact image and compose settings locally with test secrets.
- [ ] Add the Homarr tile with the `syncing-homarr` skill.

**Check on the server after the merge**
- [ ] The container is healthy and the data folder is not empty.
- [ ] Diego signs in with Pocket ID. A second account is refused.
- [ ] Invite one real person. Setup works on their iPhone.
- [ ] Both sites show a good check. The first alert arrives with a working link.
- [ ] Restart the container: no home is sent twice.
- [ ] Look again the next day after 20:01: checks, overview and memory use are normal.
- [ ] Confirm that the Zerobyte backup covers the new data folder.
