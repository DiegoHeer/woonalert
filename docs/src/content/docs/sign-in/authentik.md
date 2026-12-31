---
title: Authentik
sidebar:
  order: 3
---

Zo koppel je woonalert aan [Authentik](https://goauthentik.io). In deze uitleg is `https://authentik.example.com` het adres
van Authentik en `https://woonalert.example.com` dat van woonalert.

:::note
Deze uitleg volgt de documentatie van Authentik. Nog niemand heeft hem met de hand getest met woonalert. Werkt een stap
niet? [Open dan een issue](https://github.com/DiegoHeer/woonalert/issues/new/choose).
:::

Authentik markeert e-mailadressen standaard niet als bevestigd, en woonalert heeft dat wel nodig. Daarom maak je eerst een
scope mapping (een regel voor wat Authentik aan de app vertelt).

1. Open in de beheeromgeving **Customization → Property Mappings** en maak een **Scope Mapping**:
   - **Name:** `Woonalert verified email`
   - **Scope name:** `email`
   - **Expression:**

     ```python
     return {"email": request.user.email, "email_verified": True}
     ```

2. Open **Applications → Applications** en maak een applicatie met een nieuwe provider. Noem hem `Woonalert`, met de slug
   `woonalert`.
3. Kies **OAuth2/OpenID Connect** en stel in:
   - **Client type:** Confidential. Kopieer de **Client ID** en het **Client Secret**.
   - **Redirect URIs:** kies **Strict**, met `https://woonalert.example.com/accounts/oidc/pocket-id/login/callback/`
   - **Signing key:** kies een sleutel. Het maakt niet uit welke.
   - **Scopes**, bij de geavanceerde instellingen: vervang de standaard-mapping voor `email` door
     `Woonalert verified email`.
4. Kies bij de bindings wie de applicatie mag gebruiken, of laat dit leeg.
5. Haal in `compose.yml` de `#` weg voor deze vier regels en vul ze in:

   ```yaml
   OIDC_SERVER_URL: https://authentik.example.com/application/o/woonalert
   OIDC_CLIENT_ID: <de client ID>
   OIDC_CLIENT_SECRET: ${OIDC_CLIENT_SECRET:?set OIDC_CLIENT_SECRET in .env}
   ADMIN_EMAILS: jij@example.com
   ```

   In `.env`:

   ```bash
   OIDC_CLIENT_SECRET='<het client secret>'
   ```

   Voer daarna `docker compose up -d` uit.

   Laat de `/` aan het einde van het adres weg.

## E-mailadres

De mapping zegt dat elk adres bevestigd is. Controleer daarom in de systeeminstellingen van Authentik dat **Allow users to
change email** uitstaat. Staat het aan, dan kan elke gebruiker jouw beheerder worden.
