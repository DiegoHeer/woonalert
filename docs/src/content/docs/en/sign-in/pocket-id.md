---
title: Pocket ID
sidebar:
  order: 1
---

[Pocket ID](https://pocket-id.org) is a small login server that uses passkeys. This guide uses `https://id.example.com`
for Pocket ID and `https://woonalert.example.com` for woonalert.

1. In Pocket ID, open **Administration → Clients** and click **Add client**.
2. Fill in:
   - **Name:** `Woonalert`
   - **Client type:** Confidential
   - **Callback URL:** `https://woonalert.example.com/accounts/oidc/pocket-id/login/callback/`
3. Click **Create client**. Copy the **Client secret** now, because Pocket ID shows it only once. Also copy the
   **Client ID**.
4. Open the **Access** tab, and choose who may sign in. A new client can let no one in.
5. In `compose.yml`, remove the `#` in front of these four lines and fill them in:

   ```yaml
   OIDC_SERVER_URL: https://id.example.com
   OIDC_CLIENT_ID: <the client ID>
   OIDC_CLIENT_SECRET: ${OIDC_CLIENT_SECRET:?set OIDC_CLIENT_SECRET in .env}
   ADMIN_EMAILS: you@example.com
   ```

   In `.env`:

   ```bash
   OIDC_CLIENT_SECRET='<the client secret>'
   ```

   Then run `docker compose up -d`.

## E-mail address

The address in Pocket ID must be the same as in `ADMIN_EMAILS`, and it must be verified. If woonalert says "This account
has no access", look at the user in Pocket ID and check that the address is marked as verified.

Pocket ID users can change their own details by default. Is there anyone else in your Pocket ID? Turn off
**Self-service account editing** under **Administration → Configuration**.
