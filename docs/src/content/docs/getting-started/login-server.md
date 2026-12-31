---
title: Connect a login server
sidebar:
  order: 3
---

The admin panel has no passwords of its own. You log in through a login server that speaks OpenID Connect (a standard
for logging in, also called OIDC). Only you, the admin, need this. The people who get homes only use Telegram.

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

Then set these in woonalert:

| Setting | Value |
|---|---|
| `OIDC_SERVER_URL` | The address of the login server, without a `/` at the end |
| `OIDC_CLIENT_ID` | The client ID |
| `OIDC_CLIENT_SECRET` | The client secret, in `.env` |
| `ADMIN_EMAILS` | The e-mail addresses that may open the panel |

To check the address, open `<OIDC_SERVER_URL>/.well-known/openid-configuration` in a browser. It must show a page full
of settings.

## The e-mail address must be verified

Woonalert compares your e-mail address with `ADMIN_EMAILS`. The login server must say that the address is verified
(`email_verified: true`). Without that, woonalert refuses the login.

Someone who can change their own address at the login server to yours, without a check, can open your panel. So let only
admins change addresses there, or let the login server check a new address first.

## Remove an admin

1. Take the address out of `ADMIN_EMAILS`.
2. Put a new `DJANGO_SECRET_KEY` in `.env`. This logs everyone out. Without it, a person who is logged in can keep access.
3. Run `docker compose up -d`.
