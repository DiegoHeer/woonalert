---
title: Settings
sidebar:
  order: 1
---

You set these under `environment` in `compose.yml`. The start files read the three secrets from `.env`.

| Setting | | Meaning |
|---|---|---|
| `APP_URL` | Required | The public address of the panel, such as `https://woonalert.example.com` |
| `ADMIN_EMAILS` | Required | Who may open the panel. Put commas between addresses |
| `TELEGRAM_BOT_NAME` | Required | The user name of the bot without `@`, for the invite links |
| `TELEGRAM_BOT_TOKEN` | Required, secret | The token from @BotFather |
| `OIDC_SERVER_URL` | Required | The address of the login server |
| `OIDC_CLIENT_ID` | Required | The client ID from the login server |
| `OIDC_CLIENT_SECRET` | Required, secret | The client secret from the login server |
| `DJANGO_SECRET_KEY` | Required, secret | A long random text. It protects the logins. With a new one, admins must log in again |
| `ADMIN_CHAT_ID` | Optional | The Telegram chat that hears when a housing site fails twice in a row |
| `LOG_LEVEL` | Optional | `INFO` by default. `DEBUG` shows more |

After a change, run `docker compose up -d`.

The time zone is always Amsterdam, and the check times are fixed.
