# FormPassport

FormPassport is an early prototype for checking international form compatibility using synthetic country profiles.

## What it does
- Opens a user-authorized public URL.
- Detects forms and common input fields.
- Tries synthetic names, email addresses, phone numbers, addresses and postal-code formats for US, UK, Saudi Arabia and Yemen.
- Reports browser-side HTML validation failures.
- Never submits forms, clicks purchase buttons, or sends non-read-only HTTP methods from the browser.
- Does not persist scan results.

## Important limitations
This is an MVP, not a complete QA platform. It checks visible browser-side constraints only. It cannot prove server-side acceptance, complete checkout flows, authenticated pages, or every custom JavaScript validation rule. Only test websites you own or are explicitly authorized to assess.

## Deploy on Render
Create a Docker web service with repository `https://github.com/mostafa2025aden-png/mustafa-ai`, root directory `formpassport`, branch `main`, and health check `/healthz`. Dockerfile is included.

## Local run
`docker build -t formpassport . && docker run -p 10000:10000 formpassport`
