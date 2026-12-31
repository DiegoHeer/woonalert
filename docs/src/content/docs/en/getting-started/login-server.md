---
title: Connect a login server
sidebar:
  order: 3
---

A login server is optional, but we recommend it. Without one, the admin panel has one admin with a password. With one, you
can log in with a passkey (a login without a password) and have more than one admin.

Woonalert works with each login server that speaks OpenID Connect (a standard for logging in, also called OIDC). Only you,
the admin, need this. The people who get homes only use Telegram.

Did you start woonalert with one line? [Change to `compose.yml`](quickstart.md#start-with-composeyml) first.

There is a guide for each of these:

- [Pocket ID](../sign-in/pocket-id.md): small, and a good choice if you have nothing yet
- [Authelia](../sign-in/authelia.md)
- [Authentik](../sign-in/authentik.md)
- [Keycloak](../sign-in/keycloak.md)

## What each login server needs

Make one client (also called an app) for woonalert:

- **Type:** confidential, with a client secret.
- **Callback address:** `<APP_URL>/accounts/oidc/pocket-id/login/callback/`, such as
  `https://woonalert.example.com/accounts/oidc/pocket-id/login/callback/`. The words `pocket-id` and the last `/` are
  part of it for **every** login server.
- **Scopes:** `openid profile email`.
- **PKCE:** woonalert always sends it, with `S256`. You can make it required.

Then set these in woonalert. In `compose.yml`, remove the `#` in front of the four lines:

| Setting | Value |
|---|---|
| `OIDC_SERVER_URL` | The address of the login server, without a `/` at the end |
| `OIDC_CLIENT_ID` | The client ID |
| `OIDC_CLIENT_SECRET` | The client secret, in `.env` |
| `ADMIN_EMAILS` | The e-mail addresses that may open the panel |

To check the address, open `<OIDC_SERVER_URL>/.well-known/openid-configuration` in a browser. It must show a page full
of settings.

## From a password to a login server, and back

As soon as `OIDC_SERVER_URL` or `OIDC_CLIENT_ID` has a value, the password no longer works. Run `docker compose up -d` after
the change.

Do you want to go back? Remove the values and run the command again. If you had a password, it works again. If not, the panel
asks you to choose one.

## The e-mail address must be verified

Woonalert compares your e-mail address with `ADMIN_EMAILS`. The login server must say that the address is verified
(`email_verified: true`). Without that, woonalert refuses the login.

Someone who can change their own address at the login server to yours, without a check, can open your panel. So let only
admins change addresses there, or let the login server check a new address first.

## Remove an admin

1. Take the address out of `ADMIN_EMAILS`.
2. Remove the secret key. This logs everyone out. Without it, a person who is logged in can keep access.

   ```bash
   docker compose exec woonalert rm -f /data/secret_key
   ```

   Do you have a `DJANGO_SECRET_KEY` in `.env`? Then put a new one there.
3. Run `docker compose up -d --force-recreate`.
