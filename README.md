# woonalert

A Telegram bot that tells you when a rental home that fits you appears at
[Woonnet Rijnmond](https://www.woonnetrijnmond.nl) or [Woonnet Haaglanden](https://www.woonnet-haaglanden.nl).
It only sends alerts. It never applies for a home.

Work in progress. See the [design](docs/superpowers/specs/2026-12-30-woonalert-design.md).

Put the token of a bot from [@BotFather](https://t.me/BotFather) in `.env`:

```
TELEGRAM_BOT_TOKEN=...
TELEGRAM_BOT_NAME=the_name_of_the_bot
```

For the admin panel on a server, also set these. Give Pocket ID the callback address
`<APP_URL>/accounts/oidc/pocket-id/login/callback/`.

```
APP_URL=https://woonalert.example.com
DJANGO_SECRET_KEY=a long random text
ADMIN_EMAILS=you@example.com,someone@example.com
OIDC_SERVER_URL=https://pocketid.example.com
OIDC_CLIENT_ID=...
OIDC_CLIENT_SECRET=...
```

On your own machine, `make dev` needs none of these. Create a login with
`DEBUG=true uv run python manage.py createsuperuser` and open http://localhost:8000.

```bash
make dev      # run the web and bot processes on this machine
make test     # unit tests
make texts    # collect new texts for translation in locale/nl
make verify   # build the image and test the running container
```
