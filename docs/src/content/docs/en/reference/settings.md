---
title: Settings
sidebar:
  order: 1
---

You set these under `environment` in `compose.yml`. The start files read the secrets from `.env`.

| Setting | | Meaning |
|---|---|---|
| `APP_URL` | Required | The address of the panel: `http://localhost:8000`, or a public one such as `https://woonalert.example.com` |
| `TELEGRAM_BOT_NAME` | Required | The user name of the bot without `@`, for the invite links |
| `TELEGRAM_BOT_TOKEN` | Required, secret | The token from @BotFather |
| `DJANGO_SECRET_KEY` | Required, secret | A long random text. It protects the logins. With a new one, admins must log in again |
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
