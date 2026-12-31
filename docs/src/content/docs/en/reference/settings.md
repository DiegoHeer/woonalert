---
title: Settings
sidebar:
  order: 1
---

You set these under `environment` in `compose.yml`. Put secrets in `.env`, and refer to them as in the start files.
Did you start woonalert with one line? [Change to `compose.yml`](../getting-started/quickstart.md#start-with-composeyml) first.

| Setting | | Meaning |
|---|---|---|
| `APP_URL` | Required | The address of the panel: `http://localhost:8000`, or a public one such as `https://woonalert.example.com` |
| `TELEGRAM_BOT_TOKEN` | Optional, secret | The token from @BotFather. Without it, you [paste it in the panel](../getting-started/telegram-bot.md) |
| `TELEGRAM_BOT_NAME` | Optional | The user name of the bot without `@`, for the invite links. Needed with `TELEGRAM_BOT_TOKEN` |
| `DJANGO_SECRET_KEY` | Optional, secret | A long random text that protects the logins. Without it, woonalert makes one and keeps it in the data volume |
| `OIDC_SERVER_URL` | Optional | The address of the login server |
| `OIDC_CLIENT_ID` | Optional | The client ID from the login server |
| `OIDC_CLIENT_SECRET` | Optional, secret | The client secret from the login server |
| `ADMIN_EMAILS` | Optional | Who may open the panel through the login server. Put commas between addresses |
| `ADMIN_CHAT_ID` | Optional | The Telegram chat that hears when a housing site fails twice in a row |
| `LOG_LEVEL` | Optional | `INFO` by default. `DEBUG` shows more |

A [login server](../getting-started/login-server.md) needs all four: the three `OIDC` settings and `ADMIN_EMAILS`. Without
them, you log in with a password.

After a change, run `docker compose up -d`.

The time zone is always Amsterdam, and the check times are fixed.
