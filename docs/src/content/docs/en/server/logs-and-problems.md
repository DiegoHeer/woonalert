---
title: Logs and problems
sidebar:
  order: 2
---

## Did you start with one line?

The commands on this page are for `compose.yml`. Without that file, use these:

| With `compose.yml` | With one line |
|---|---|
| `docker compose logs woonalert` | `docker logs woonalert` |
| `docker compose exec woonalert …` | `docker exec -it woonalert …` |
| Change a setting in `compose.yml` | [Change to `compose.yml`](../getting-started/quickstart.md#start-with-composeyml) first |

## Read the logs

```bash
docker compose logs --tail 100 woonalert
```

For more detail, set `LOG_LEVEL: DEBUG` in `compose.yml` and run `docker compose up -d`. Woonalert hides the bot token in
its logs, but names of homes are visible. Read the text before you share it.

## The start says that port 8000 or the name is in use

Another program uses port 8000, or an earlier try left a container. Remove that container, and start with another port, such as
`8001`:

```bash
docker rm -f woonalert
docker run -d --name woonalert --restart unless-stopped -p 127.0.0.1:8001:8000 -v woonalert-data:/data ghcr.io/diegoheer/woonalert:latest
```

Then open `http://localhost:8001`.

## The container is not healthy

Woonalert is `healthy` when both the panel and the bot run. A bot that waits for a token also counts: the panel then asks for
it. The address `/healthz` tells which part has a problem:

```bash
docker compose exec woonalert python -c "import httpx; print(httpx.get('http://localhost:8000/healthz').text)"
```

`"bot": false` means that the bot did not show a sign of life for five minutes. The usual cause is no internet.

## The container keeps restarting

Read the logs. `Telegram refused TELEGRAM_BOT_TOKEN` means that the token in `.env` is wrong. Correct it and run
`docker compose up -d`.

## The bot does not answer

Does the panel say that Telegram refused the token? Then the token is not valid any more. Copy the token from
@BotFather and paste it on the page **Bot** in the panel. The bot then starts again by itself.

## The panel shows "Bad Request (400)"

The address in the browser is not the one in `APP_URL`, or the proxy does not pass on the `Host` header. See
[Reverse proxy](../getting-started/reverse-proxy.md).

## The panel asks for a setup code

The code is in the logs, until you choose a password:

```bash
docker compose logs woonalert | grep "Setup code"
```

## You forgot the password

Choose a new one with this command. Use your own name if it is not `admin`:

```bash
docker compose exec woonalert python manage.py changepassword admin
```

**"Too many wrong tries"** means that there were 10 wrong tries in a short time, by you or by someone else. Wait five minutes.

## The login through a login server fails

- **"This account has no access":** the address is not in `ADMIN_EMAILS`, or the login server does not say that it is
  verified. See [Connect a login server](../getting-started/login-server.md#the-e-mail-address-must-be-verified).
- **The login server refuses the callback address:** compare it letter by letter with
  `<APP_URL>/accounts/oidc/pocket-id/login/callback/`. If it starts with `http://`, the proxy does not set
  `X-Forwarded-Proto`.
- **An error before you see the login server:** the container cannot reach `OIDC_SERVER_URL`. Your browser can reach it,
  but the container must reach it too.

## A person gets no homes

1. Open **People**. The state must be **Gets homes**.
2. Open **Today**. The checks must be good. Press **Check now** to try one.
3. Open **Homes** and choose the person. **Why not?** tells why a home was hidden.

If the state is **Paused** and nobody pressed pause, the person blocked the bot in Telegram. They must unblock it and send
`/start`.

## A housing site fails

A site can be away for a short time, and the next check tries again. Does it fail all day? The site may have changed.
Look for a newer version, or [open an issue](https://github.com/DiegoHeer/woonalert/issues/new/choose).
