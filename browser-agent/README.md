# Mustafa AI Browser

Cloud-hosted Chromium + Playwright browser exposed through a protected MCP Streamable HTTP endpoint.

## Included tools
- browser_open: open public HTTP(S) pages
- browser_read: extract visible page text
- browser_screenshot: capture current viewport
- browser_click_link: click links by exact accessible name
- browser_click_button: click a visible button by exact accessible name; high-impact actions are blocked
- browser_fill: fill a field without submitting
- browser_back / browser_close

## Authentication

Production authentication uses Google OAuth through FastMCP's OAuth proxy. ChatGPT completes the OAuth authorization-code flow with PKCE; the MCP server validates the resulting access token. No fixed Bearer token is entered in ChatGPT.

Set these Render environment variables:
- BROWSER_AUTH_MODE=oauth
- BROWSER_OAUTH_CLIENT_ID
- BROWSER_OAUTH_CLIENT_SECRET

Register this exact authorized redirect URI on the Google OAuth web application:
https://mustafa-ai-browser.onrender.com/auth/callback

The Google OAuth app should use the non-sensitive OpenID scopes (openid, profile, email). Keep the client secret only in Render environment variables.

For temporary development only, BROWSER_AUTH_MODE=test disables OAuth and restricts browser navigation to the approved demo domains (example.com, iana.org, httpbin.org). Do not leave this mode enabled for production.

## Safety
- OAuth-protected MCP endpoints; /health is public.
- Blocks localhost, private, reserved and local network destinations.
- Button clicks are available by exact accessible name; destructive and financially consequential button labels are blocked.
- Does not execute purchases, publishing, deletion, or other high-impact actions.
- Credentials must never be sent in chat.

## Deploy
Deploy this folder as a Docker web service. Use Google OAuth credentials stored as Render environment variables; never hardcode credentials in source control.
