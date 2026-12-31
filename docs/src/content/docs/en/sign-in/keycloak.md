---
title: Keycloak
sidebar:
  order: 4
---

This guide connects woonalert to [Keycloak](https://www.keycloak.org). It uses `https://keycloak.example.com` for
Keycloak, a realm with the name `home`, and `https://woonalert.example.com` for woonalert.

:::note
This guide follows the documentation of Keycloak. Nobody has tested it by hand with woonalert yet. Does a step not work?
Please [open an issue](https://github.com/DiegoHeer/woonalert/issues/new/choose).
:::

1. In the admin console, choose your realm.
2. Open **Clients** and click **Create client**.
3. Keep **Client type** OpenID Connect. Set **Client ID** to `woonalert`. Click **Next**.
4. Turn on **Client authentication**. Keep only **Standard flow**. Turn on **Require PKCE** with the method `S256`.
   Click **Next**.
5. Set **Valid redirect URIs** to `https://woonalert.example.com/accounts/oidc/pocket-id/login/callback/`. Click **Save**.
6. Open the **Credentials** tab and copy the **Client Secret**.
7. In `compose.yml`, remove the `#` in front of these four lines and fill them in:

   ```yaml
   OIDC_SERVER_URL: https://keycloak.example.com/realms/home
   OIDC_CLIENT_ID: woonalert
   OIDC_CLIENT_SECRET: ${OIDC_CLIENT_SECRET:?set OIDC_CLIENT_SECRET in .env}
   ADMIN_EMAILS: you@example.com
   ```

   In `.env`:

   ```bash
   OIDC_CLIENT_SECRET='<the client secret>'
   ```

   Then run `docker compose up -d`.

## E-mail address

Your user needs an e-mail address with **Email verified** turned on. You find it under **Users**.

People can change their own address in Keycloak by default. To stop that, open **Realm settings → User profile**, click
`email`, and clear **User** under **Who can edit?**. Also keep **User registration** off under **Realm settings → Login**.
