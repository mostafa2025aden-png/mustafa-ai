# Mustafa Blogger MCP

A standalone Python MCP server for Blogger API v3. It uses FastMCP Streamable HTTP at `/mcp` and protects MCP requests with an `Authorization: Bearer <MCP_SECRET>` header.

## Tools

- `list_blogs`
- `list_posts`
- `search_posts`
- `create_draft`
- `publish_post`
- `update_post`
- `suggest_search_descriptions` (read-only suggestions; does not save to Blogger)
- `inspect_blogger_theme_xml` (read-only XML syntax and common template-pattern checks)

The server requests only the Blogger scope: `https://www.googleapis.com/auth/blogger`.

## Deploy on Render

Create a new **Web Service** from this repository. Set **Root Directory** to `blogger-mcp`, build command to `pip install -r requirements.txt`, and start command to `uvicorn main:app --host 0.0.0.0 --port $PORT`. The included `render.yaml` contains the same settings.

Add these variables in the Render service Environment page; never put their values in Git:

- `GOOGLE_CLIENT_ID`: OAuth 2.0 client ID for a Google **Web application**.
- `GOOGLE_CLIENT_SECRET`: matching client secret.
- `GOOGLE_REFRESH_TOKEN`: obtained once from the OAuth callback and stored in Render.
- `BLOG_ID`: Blogger blog ID (optional per tool call override is supported).
- `MCP_SECRET`: long, random bearer secret.
- `GOOGLE_REDIRECT_URI`: `https://YOUR-RENDER-SERVICE.onrender.com/auth/google/callback`.

In Google Cloud Console, enable **Blogger API v3** and add the exact `GOOGLE_REDIRECT_URI` above to the OAuth client's **Authorized redirect URIs**. Set the OAuth consent screen up for the Google account that owns the blog.

## One-time Google authorization

1. Deploy the service with the client ID, client secret, redirect URI, and MCP secret configured.
2. Open `https://YOUR-RENDER-SERVICE.onrender.com/auth/google` and approve Blogger access with the intended Google account.
3. The callback displays the refresh token once. Copy it directly into Render as `GOOGLE_REFRESH_TOKEN`; the app does not persist it to disk, a database, or source control.
4. Redeploy the service after saving the variable. Do not share the token.

## Test

- `GET /health` should return `{"ok":true,"service":"mustafa-blogger-mcp"}`.
- `POST /mcp` without a valid bearer token should return HTTP 401.
- Connect an MCP client to `https://YOUR-RENDER-SERVICE.onrender.com/mcp` using the bearer token stored as `MCP_SECRET`.

## Security notes

No credentials or token values are included in source. OAuth state is HMAC-signed with `MCP_SECRET` and expires after ten minutes. The refresh token is shown only on the successful callback response so the owner can save it in Render's encrypted environment settings.

## SEO helper tools

`suggest_search_descriptions` builds concise draft snippets from each post's existing title and opening content. It returns suggestions only; Blogger API v3 does not expose a supported Search Description write field, so the tool never changes a post. `inspect_blogger_theme_xml` checks XML well-formedness and flags common dynamic-description and viewport zoom patterns. It does not upload, save, or apply a theme, and its checks do not guarantee Blogger theme acceptance.
