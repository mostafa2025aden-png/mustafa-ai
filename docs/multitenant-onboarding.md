# Multi-tenant SaaS onboarding (feature branch)

## Safety boundary

This feature is isolated on `feat/multitenant-saas-onboarding`. Do not merge or deploy
until the required production environment variables and database are configured and
the CI checks pass. Existing owner Google credentials remain in
`GOOGLE_REFRESH_TOKEN`; customer tokens are stored only in
`oauth_credentials.refresh_token_encrypted`.

## Required production configuration

Configure these on both the Flask service and Blogger MCP service:

- `DATABASE_URL`: managed PostgreSQL connection string. SQLite is supported only
  for local development; the tenant store deliberately fails closed on Render if
  this is absent.
- `TENANT_TOKEN_ENCRYPTION_KEY`: a Fernet key generated once and stored as a
  secret. Never commit it or reuse `SECRET_KEY` / `MCP_SECRET`.
- `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`: the Google OAuth Web client.
- `TENANT_GOOGLE_REDIRECT_URI`: exact HTTPS callback
  `https://mustafa-ai-7w7r.onrender.com/client/google/callback`; add it to the
  Google OAuth client's authorized redirect URIs.
- Existing owner-only `GOOGLE_REFRESH_TOKEN` stays on the MCP service and is
  never used for a client request.

The Flask app initializes the tenant schema on startup. The MCP service reads the
same PostgreSQL database. Do not point either service at the owner's SQLite file.

## Customer flow

1. Customer registers at `/client/register` and receives a CLIENT_BASIC tenant.
2. Customer signs in at `/client/login`.
3. Customer connects Google at `/client/google/connect`, grants Blogger access,
   and selects one blog.
4. The refresh token is encrypted before persistence. The selected blog is bound
   to that tenant.
5. The MCP OAuth authorization form accepts the customer's own email/password.
   The owner continues to authenticate using MCP_SECRET only.
6. MCP resolves the tenant, plan, active blog allowlist, and encrypted Google
   refresh token from PostgreSQL for every authenticated request.

## Important current limits

- Customer email verification, password reset, billing, tenant invitations,
  quotas/rate limits, and admin provisioning are not implemented in this phase.
- Existing chat history/memory remains in the legacy SQLite store. The new tenant
  tables are PostgreSQL-backed when DATABASE_URL is configured.
- The current client plan defaults to CLIENT_BASIC and publishing is disabled.
  Plan changes must be performed server-side, never from a client request.
- A Google OAuth refresh token is only returned when Google grants offline access.
  If Google omits it, the connection is rejected rather than storing an access token.
- The production database and encryption key are not provisioned by this PR.
  Keep Render unchanged until those secrets are configured and reviewed.
