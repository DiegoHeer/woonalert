---
title: Keycloak
sidebar:
  order: 4
---

Zo koppel je woonalert aan [Keycloak](https://www.keycloak.org). In deze uitleg is `https://keycloak.example.com` het adres
van Keycloak, met een realm die `home` heet, en `https://woonalert.example.com` dat van woonalert.

:::note
Deze uitleg volgt de documentatie van Keycloak. Nog niemand heeft hem met de hand getest met woonalert. Werkt een stap niet?
[Open dan een issue](https://github.com/DiegoHeer/woonalert/issues/new/choose).
:::

1. Kies je realm in de beheeromgeving.
2. Open **Clients** en klik op **Create client**.
3. Laat **Client type** op OpenID Connect staan. Vul bij **Client ID** `woonalert` in. Klik op **Next**.
4. Zet **Client authentication** aan. Laat alleen **Standard flow** aan. Zet **Require PKCE** aan met de methode `S256`. Klik
   op **Next**.
5. Vul bij **Valid redirect URIs** `https://woonalert.example.com/accounts/oidc/pocket-id/login/callback/` in. Klik op
   **Save**.
6. Open het tabblad **Credentials** en kopieer het **Client Secret**.
7. Haal in `compose.yml` de `#` weg voor deze vier regels en vul ze in:

   ```yaml
   OIDC_SERVER_URL: https://keycloak.example.com/realms/home
   OIDC_CLIENT_ID: woonalert
   OIDC_CLIENT_SECRET: ${OIDC_CLIENT_SECRET:?set OIDC_CLIENT_SECRET in .env}
   ADMIN_EMAILS: jij@example.com
   ```

   In `.env`:

   ```bash
   OIDC_CLIENT_SECRET='<het client secret>'
   ```

   Voer daarna `docker compose up -d` uit.

## E-mailadres

Je gebruiker heeft een e-mailadres nodig waarbij **Email verified** aanstaat. Dat vind je onder **Users**.

Mensen kunnen in Keycloak standaard hun eigen adres wijzigen. Wil je dat niet? Open **Realm settings → User profile**, klik
op `email` en haal het vinkje weg bij **User** onder **Who can edit?**. Laat ook **User registration** uitstaan onder
**Realm settings → Login**.
