# woonalert

A Telegram bot that tells you when a rental home that fits you appears at
[Woonnet Rijnmond](https://www.woonnetrijnmond.nl) or [Woonnet Haaglanden](https://www.woonnet-haaglanden.nl).

- You set your towns, highest rent, household, income and age in the chat, in English or Dutch.
- The bot checks both sites eight times a day, also just after 20:00, when new homes appear.
- It sends each fitting home once, with a picture, a link, and a warning when you must check something.
- The admin panel shows what was found, what was sent, and why a home was hidden.

It only sends alerts. It never applies for a home, never logs in to a housing site, and never asks for
those passwords.

## Run it

You need Docker, a bot from [@BotFather](https://t.me/BotFather), and an OpenID Connect login server such
as [Pocket ID](https://pocket-id.org).

In a new folder, download [`deploy/basic/compose.yml`](deploy/basic/compose.yml) and change the values in it. The
top of the file says which secrets go in `.env`. Then run `docker compose up -d`.

Put a reverse proxy with HTTPS in front of it, such as Traefik or Caddy. No proxy yet?
[`deploy/caddy/`](deploy/caddy/) has a setup with Caddy. The proxy must pass on `Host` and
set `X-Forwarded-Proto`, else the login fails. The panel only answers on the address in `APP_URL`.

The Docker volume `woonalert-data` holds the only database, so back it up. Stop the container before you copy it: a
copy of a running database can miss the last changes. Do you have an older
install with a `data` folder? Keep `./data:/data` in your file, else woonalert starts with an empty database. That
folder must belong to user 1000.

| Setting | Meaning |
|---|---|
| `DJANGO_SECRET_KEY` | Required. A long random text. |
| `TELEGRAM_BOT_TOKEN` | Required. The token from @BotFather. |
| `TELEGRAM_BOT_NAME` | Required. The bot's user name without `@`, for invite links. |
| `APP_URL` | Required. The public address of the panel, such as `https://woonalert.example.com`. |
| `ADMIN_EMAILS` | Required. Who may open the panel, with commas between addresses. |
| `OIDC_SERVER_URL` | Required. The address of the login server. |
| `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET` | Required. From the login server. |
| `ADMIN_CHAT_ID` | Optional. The Telegram chat that hears when a site fails twice in a row. |
| `LOG_LEVEL` | Optional. `INFO` by default. |

Callback address for the login server: `<APP_URL>/accounts/oidc/pocket-id/login/callback/`.
It must send the e-mail address and say that the address is verified.

Then open the panel, add a person, and press "Save and make invite link". Send that link to them.

## Develop

You need [uv](https://docs.astral.sh/uv/), GNU gettext, and Docker for `make verify`.

```bash
make dev      # run the web and bot processes on this machine
make test     # unit tests
make lint     # style checks
make texts    # collect new texts for translation in locale/nl
make verify   # build the image and test the running container
```

Put `TELEGRAM_BOT_TOKEN` and `TELEGRAM_BOT_NAME` of a test bot in `.env`, and run `make dev`. Without a login server,
then create a login with `DEBUG=true uv run python manage.py createsuperuser` and open http://localhost:8000.

### Add a housing site

1. Write a `SiteReader` in `sites/`. Its `fetch` returns a `Found` with every home that is online as
   `HomeData`; `parse_rows` makes one and skips homes it cannot read. A value that the site does not give is
   `None`, never a guess. Raise `SiteError` when the site cannot be read.
2. Add it to `READERS` in `sites/registry.py`. The chat, the rules and the panel then use it.
3. Save a real answer without personal data in `tests/fixtures/`, and test the reader with it.

`DEBUG=true uv run python manage.py check_sites --site <code> --dry-run` prints what a reader finds.

### Release

Merge the open release PR. [release-please](https://github.com/googleapis/release-please) keeps it up to date from the
commit messages: `feat:` raises the middle number, `fix:` the last one. The merge makes the tag, and GitHub then runs all
checks and publishes the image for amd64 and arm64.

## Contributing

Found a bug or have an idea? See [CONTRIBUTING.md](CONTRIBUTING.md). Report security problems in private, as
[SECURITY.md](SECURITY.md) explains.

## Licence

[AGPL-3.0-or-later](LICENSE). If you run a changed version as a service for others, you must offer them its source
code.
