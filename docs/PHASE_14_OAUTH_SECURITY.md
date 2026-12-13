# OAuth Security

- Authorization Code flow.
- Random `state`, stored in `oauth_authorization_sessions`, single use, 10 minute expiry.
- Redirect URI is fixed at connect time and sent with the token request.
- Minimum scopes from the platform registry.
- Tokens are encrypted with Fernet. The key comes from `SECRET_KEY` through SHA-256.
- Tokens are never returned by any API.
- Disconnect deletes the encrypted credential row.
- Client IDs and secrets come only from environment variables.
- OAuth and disconnect events are audited.

## Limitations
PKCE is not implemented. Refresh token rotation is not implemented. Token revocation
at the provider is not implemented. No token was issued or tested.

## Environment names
- `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`
- `INSTAGRAM_CLIENT_ID`, `INSTAGRAM_CLIENT_SECRET`
- `TIKTOK_CLIENT_ID`, `TIKTOK_CLIENT_SECRET`
