---
title: Koppel een loginserver
sidebar:
  order: 3
---

Het beheerpaneel heeft zelf geen wachtwoorden. Je logt in via een loginserver die OpenID Connect kent (een standaard voor
inloggen, ook wel OIDC). Alleen jij, de beheerder, hebt dit nodig. De mensen die woningen krijgen, gebruiken alleen
Telegram.

Voor deze loginservers is er een uitleg:

- [Pocket ID](../sign-in/pocket-id.md): klein, en een goede keuze als je nog niets hebt
- [Authelia](../sign-in/authelia.md)
- [Authentik](../sign-in/authentik.md)
- [Keycloak](../sign-in/keycloak.md)

## Wat elke loginserver nodig heeft

Maak één client (ook wel app) voor woonalert:

- **Type:** confidential, met een client secret.
- **Callback-adres:** `<APP_URL>/accounts/oidc/pocket-id/login/callback/`, zoals
  `https://woonalert.example.com/accounts/oidc/pocket-id/login/callback/`. De woorden `pocket-id` en de laatste `/` horen
  erbij, voor **elke** loginserver.
- **Scopes:** `openid profile email`.
- **PKCE:** woonalert stuurt dit altijd mee, met `S256`. Je mag het verplicht maken.

Vul daarna dit in bij woonalert:

| Instelling | Waarde |
|---|---|
| `OIDC_SERVER_URL` | Het adres van de loginserver, zonder `/` aan het einde |
| `OIDC_CLIENT_ID` | De client ID |
| `OIDC_CLIENT_SECRET` | Het client secret, in `.env` |
| `ADMIN_EMAILS` | De e-mailadressen die het paneel mogen openen |

Wil je het adres controleren? Open `<OIDC_SERVER_URL>/.well-known/openid-configuration` in een browser. Je moet een pagina
vol instellingen zien.

## Het e-mailadres moet bevestigd zijn

Woonalert vergelijkt je e-mailadres met `ADMIN_EMAILS`. De loginserver moet zeggen dat het adres bevestigd is
(`email_verified: true`). Anders weigert woonalert de login.

Kan iemand bij de loginserver zijn eigen adres zonder controle veranderen in dat van jou? Dan kan die persoon je paneel
openen. Laat dus alleen beheerders adressen wijzigen, of laat de loginserver een nieuw adres eerst controleren.

## Verwijder een beheerder

1. Haal het adres uit `ADMIN_EMAILS`.
2. Zet een nieuwe `DJANGO_SECRET_KEY` in `.env`. Daarmee is iedereen uitgelogd. Zonder deze stap kan iemand die nog
   ingelogd is, toegang houden.
3. Voer `docker compose up -d` uit.
