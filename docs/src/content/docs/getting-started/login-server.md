---
title: Koppel een loginserver
sidebar:
  order: 3
---

Een loginserver hoeft niet, maar we raden hem aan. Zonder loginserver heeft het beheerpaneel één beheerder met een
wachtwoord. Met een loginserver kun je inloggen met een passkey (een login zonder wachtwoord) en meer dan één beheerder hebben.

Woonalert werkt met elke loginserver die OpenID Connect kent (een standaard voor inloggen, ook wel OIDC). Alleen jij, de
beheerder, hebt dit nodig. De mensen die woningen krijgen, gebruiken alleen Telegram.

Heb je woonalert met één regel gestart? [Stap dan eerst over op `compose.yml`](quickstart.md#begin-met-composeyml).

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

Vul daarna dit in bij woonalert. Haal in `compose.yml` de `#` weg voor de vier regels:

| Instelling | Waarde |
|---|---|
| `OIDC_SERVER_URL` | Het adres van de loginserver, zonder `/` aan het einde |
| `OIDC_CLIENT_ID` | De client ID |
| `OIDC_CLIENT_SECRET` | Het client secret, in `.env` |
| `ADMIN_EMAILS` | De e-mailadressen die het paneel mogen openen |

Wil je het adres controleren? Open `<OIDC_SERVER_URL>/.well-known/openid-configuration` in een browser. Je moet een pagina
vol instellingen zien.

## Van een wachtwoord naar een loginserver, en terug

Zodra `OIDC_SERVER_URL` of `OIDC_CLIENT_ID` een waarde heeft, werkt het wachtwoord niet meer. Voer na de wijziging
`docker compose up -d` uit.

Wil je terug? Haal de waarden weg en voer het commando opnieuw uit. Had je een wachtwoord? Dan werkt het weer. Zo niet, dan
vraagt het paneel je er een te kiezen.

## Het e-mailadres moet bevestigd zijn

Woonalert vergelijkt je e-mailadres met `ADMIN_EMAILS`. De loginserver moet zeggen dat het adres bevestigd is
(`email_verified: true`). Anders weigert woonalert de login.

Kan iemand bij de loginserver zijn eigen adres zonder controle veranderen in dat van jou? Dan kan die persoon je paneel
openen. Laat dus alleen beheerders adressen wijzigen, of laat de loginserver een nieuw adres eerst controleren.

## Verwijder een beheerder

1. Haal het adres uit `ADMIN_EMAILS`.
2. Verwijder de geheime sleutel. Daarmee is iedereen uitgelogd. Zonder deze stap kan iemand die nog ingelogd is, toegang
   houden.

   ```bash
   docker compose exec woonalert rm -f /data/secret_key
   ```

   Staat er een `DJANGO_SECRET_KEY` in `.env`? Zet daar dan een nieuwe neer.
3. Voer `docker compose up -d --force-recreate` uit.
