---
title: Authentik
sidebar:
  order: 3
---

This guide connects woonalert to [Authentik](https://goauthentik.io). It uses `https://authentik.example.com` for
Authentik and `https://woonalert.example.com` for woonalert.

:::note
This guide follows the documentation of Authentik. Nobody has tested it by hand with woonalert yet. Does a step not work?
Please [open an issue](https://github.com/DiegoHeer/woonalert/issues/new/choose).
:::

Authentik does not mark e-mail addresses as verified by default, and woonalert needs that. So you first make a scope
mapping (a rule for what Authentik tells the app).

1. In the admin interface, open **Customization → Property Mappings** and create a **Scope Mapping**:
   - **Name:** `Woonalert verified email`
   - **Scope name:** `email`
   - **Expression:**

     ```python
     return {"email": request.user.email, "email_verified": True}
     ```

2. Open **Applications → Applications** and create an application with a new provider. Name it `Woonalert`, with the
   slug `woonalert`.
3. Choose **OAuth2/OpenID Connect**, and set:
   - **Client type:** Confidential. Copy the **Client ID** and the **Client Secret**.
   - **Redirect URIs:** matching mode **Strict**, with `https://woonalert.example.com/accounts/oidc/pocket-id/login/callback/`
   - **Signing key:** choose any key.
   - **Scopes**, under the advanced settings: replace the standard `email` mapping with `Woonalert verified email`.
4. Under the bindings, choose who may use the application, or leave it empty.
5. In `compose.yml`, remove the `#` in front of these four lines and fill them in:

   ```yaml
   OIDC_SERVER_URL: https://authentik.example.com/application/o/woonalert
   OIDC_CLIENT_ID: <the client ID>
   OIDC_CLIENT_SECRET: ${OIDC_CLIENT_SECRET:?set OIDC_CLIENT_SECRET in .env}
   ADMIN_EMAILS: you@example.com
   ```

   In `.env`:

   ```bash
   OIDC_CLIENT_SECRET='<the client secret>'
   ```

   Then run `docker compose up -d`.

   Leave out the `/` at the end of the address.

## E-mail address

The mapping says that every address is verified. So check in the Authentik system settings that **Allow users to change
email** is off. With it on, any user can become your admin.
