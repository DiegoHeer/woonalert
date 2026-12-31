---
title: Authelia
sidebar:
  order: 2
---

Zo koppel je woonalert aan [Authelia](https://www.authelia.com). In deze uitleg is `https://auth.example.com` het adres van
Authelia en `https://woonalert.example.com` dat van woonalert.

:::note
Deze uitleg volgt de documentatie van Authelia. Nog niemand heeft hem met de hand getest met woonalert. Werkt een stap niet?
[Open dan een issue](https://github.com/DiegoHeer/woonalert/issues/new/choose).
:::

1. Staat OpenID Connect nog niet aan in Authelia? Stel dat eerst in. Je hebt minstens een `hmac_secret` en een sleutel in
   `jwks` nodig. Zie
   [de documentatie van Authelia](https://www.authelia.com/configuration/identity-providers/openid-connect/provider/).

2. Maak een client secret en de digest ervan (een onleesbare kopie). Authelia bewaart alleen de digest:

   ```bash
   docker run --rm authelia/authelia:latest authelia crypto hash generate pbkdf2 \
     --variant sha512 --random --random.length 72 --random.charset rfc3986
   ```

   Het willekeurige wachtwoord is voor woonalert. De digest is voor Authelia.

3. Voeg een client toe aan de configuratie van Authelia, onder `identity_providers.oidc.clients`:

   ```yaml
   - client_id: 'woonalert'
     client_name: 'Woonalert'
     client_secret: '<de digest>'
     public: false
     authorization_policy: 'two_factor'
     require_pkce: true
     pkce_challenge_method: 'S256'
     redirect_uris:
       - 'https://woonalert.example.com/accounts/oidc/pocket-id/login/callback/'
     scopes:
       - 'openid'
       - 'profile'
       - 'email'
     token_endpoint_auth_method: 'client_secret_post'
   ```

   Laat `client_secret_post` staan. Zo stuurt woonalert het secret mee.

4. Start Authelia opnieuw.
5. Haal in `compose.yml` de `#` weg voor deze vier regels en vul ze in:

   ```yaml
   OIDC_SERVER_URL: https://auth.example.com
   OIDC_CLIENT_ID: woonalert
   OIDC_CLIENT_SECRET: ${OIDC_CLIENT_SECRET:?set OIDC_CLIENT_SECRET in .env}
   ADMIN_EMAILS: jij@example.com
   ```

   In `.env`:

   ```bash
   OIDC_CLIENT_SECRET='<het willekeurige wachtwoord>'
   ```

   Voer daarna `docker compose up -d` uit.

## E-mailadres

Staan je gebruikers in een bestand? Dan kan alleen jij een adres wijzigen, en is dit veilig. Gebruik je LDAP? Zorg dan dat
mensen hun eigen `mail`-waarde niet kunnen wijzigen.
