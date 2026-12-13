# Account Setup Guide

1. Create the platform developer app.
2. Add the minimum publish scope.
3. Set the callback URL to `/api/v1/publishing/accounts/callback`.
4. Put client ID and secret in the server environment.
5. Complete platform app review or audit where required.
6. Use a professional or creator account where required.
7. Call `POST /publishing/accounts/connect` and open the returned URL.
8. Complete the login and consent screen.
9. Confirm the account appears with `CONNECTED`.
10. Register the same platform account in Phase 13 destination eligibility after a
    real authorization check.

YouTube needs Google Cloud OAuth consent configuration. Instagram needs a Meta app
and an Instagram professional account. TikTok needs an approved app and a creator
account.
