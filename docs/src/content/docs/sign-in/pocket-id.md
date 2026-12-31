---
title: Pocket ID
sidebar:
  order: 1
---

[Pocket ID](https://pocket-id.org) is een kleine loginserver die met passkeys werkt. In deze uitleg is
`https://id.example.com` het adres van Pocket ID en `https://woonalert.example.com` dat van woonalert.

1. Open in Pocket ID **Administration → Clients** en klik op **Add client**.
2. Vul in:
   - **Name:** `Woonalert`
   - **Client type:** Confidential
   - **Callback URL:** `https://woonalert.example.com/accounts/oidc/pocket-id/login/callback/`
3. Klik op **Create client**. Kopieer het **Client secret** meteen, want Pocket ID toont het maar één keer. Kopieer ook de
   **Client ID**.
4. Open het tabblad **Access** en kies wie mag inloggen. Bij een nieuwe client kan het zijn dat niemand erin mag.
5. Haal in `compose.yml` de `#` weg voor deze vier regels en vul ze in:

   ```yaml
   OIDC_SERVER_URL: https://id.example.com
   OIDC_CLIENT_ID: <de client ID>
   OIDC_CLIENT_SECRET: ${OIDC_CLIENT_SECRET:?set OIDC_CLIENT_SECRET in .env}
   ADMIN_EMAILS: jij@example.com
   ```

   In `.env`:

   ```bash
   OIDC_CLIENT_SECRET='<het client secret>'
   ```

   Voer daarna `docker compose up -d` uit.

## E-mailadres

Het adres in Pocket ID moet hetzelfde zijn als in `ADMIN_EMAILS`, en het moet bevestigd zijn. Zegt woonalert "This account
has no access"? Open dan de gebruiker in Pocket ID en controleer of het adres als bevestigd is gemarkeerd.

Gebruikers van Pocket ID kunnen standaard hun eigen gegevens wijzigen. Gebruiken ook anderen jouw Pocket ID? Zet dan
**Self-service account editing** uit onder **Administration → Configuration**.
