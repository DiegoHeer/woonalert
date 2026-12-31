---
title: Authelia
sidebar:
  order: 2
---

This guide connects woonalert to [Authelia](https://www.authelia.com). It uses `https://auth.example.com` for Authelia
and `https://woonalert.example.com` for woonalert.

:::note
This guide follows the documentation of Authelia. Nobody has tested it by hand with woonalert yet. Does a step not work?
Please [open an issue](https://github.com/DiegoHeer/woonalert/issues/new/choose).
:::

1. Is OpenID Connect not on in Authelia yet? Set it up first. It needs at least an `hmac_secret` and a key in `jwks`. See
   [the Authelia documentation](https://www.authelia.com/configuration/identity-providers/openid-connect/provider/).

2. Make a client secret and its digest (a scrambled copy). Authelia keeps only the digest:

   ```bash
   docker run --rm authelia/authelia:latest authelia crypto hash generate pbkdf2 \
     --variant sha512 --random --random.length 72 --random.charset rfc3986
   ```

   The random password is for woonalert. The digest is for Authelia.

3. Add a client to the Authelia configuration, under `identity_providers.oidc.clients`:

   ```yaml
   - client_id: 'woonalert'
     client_name: 'Woonalert'
     client_secret: '<the digest>'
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

   Keep `client_secret_post`. Woonalert sends the secret that way.

4. Restart Authelia.
5. In `compose.yml`, remove the `#` in front of these four lines and fill them in:

   ```yaml
   OIDC_SERVER_URL: https://auth.example.com
   OIDC_CLIENT_ID: woonalert
   OIDC_CLIENT_SECRET: ${OIDC_CLIENT_SECRET:?set OIDC_CLIENT_SECRET in .env}
   ADMIN_EMAILS: you@example.com
   ```

   In `.env`:

   ```bash
   OIDC_CLIENT_SECRET='<the random password>'
   ```

   Then run `docker compose up -d`.

## E-mail address

With users in a file, only you can change an address, so this is safe. With LDAP, make sure that people cannot change
their own `mail` value.
