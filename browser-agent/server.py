import asyncio
from contextlib import asynccontextmanager
import ipaddress
import os
import socket
from urllib.parse import urlparse

import uvicorn
from fastmcp import FastMCP
from fastmcp.utilities.types import Image
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route
from playwright.async_api import async_playwright

AUTH_MODE = os.environ.get("BROWSER_AUTH_MODE", "test").lower()

if AUTH_MODE == "oauth":
    oauth_client_id = os.environ.get("BROWSER_OAUTH_CLIENT_ID", "")
    oauth_client_secret = os.environ.get("BROWSER_OAUTH_CLIENT_SECRET", "")
    if not oauth_client_id or not oauth_client_secret:
        raise RuntimeError("OAuth mode requires BROWSER_OAUTH_CLIENT_ID and BROWSER_OAUTH_CLIENT_SECRET.")
    from fastmcp.server.auth.providers.google import GoogleProvider
    oauth_auth = GoogleProvider(
        client_id=oauth_client_id,
        client_secret=oauth_client_secret,
        base_url="https://mustafa-ai-browser.onrender.com",
    )
elif AUTH_MODE == "test":
    oauth_auth = None
else:
    raise RuntimeError("BROWSER_AUTH_MODE must be test or oauth.")

mcp = FastMCP("Mustafa AI Browser", auth=oauth_auth)
_playwright = _browser = _context = _page = None
_lock = asyncio.Lock()

def validate_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Only public http/https URLs are allowed.")
    host = parsed.hostname.lower()
    # Browser access is open to public websites; private/internal network targets remain blocked below.
    if host in ("localhost", "localhost.localdomain") or host.endswith((".local", ".internal")):
        raise ValueError("Local and internal hosts are blocked.")
    try:
        addresses = [ipaddress.ip_address(host)]
    except ValueError:
        try:
            addresses = [ipaddress.ip_address(item[4][0]) for item in socket.getaddrinfo(host, None)]
        except Exception as exc:
            raise ValueError("Could not safely resolve this hostname.") from exc
    if any(a.is_private or a.is_loopback or a.is_link_local or a.is_reserved or a.is_multicast or a.is_unspecified for a in addresses):
        raise ValueError("Private or reserved network destinations are blocked.")
    return url

async def ensure_page():
    global _playwright, _browser, _context, _page
    if _page is not None and not _page.is_closed():
        return _page
    _playwright = await async_playwright().start()
    _browser = await _playwright.chromium.launch(headless=True, args=["--no-sandbox"])
    _context = await _browser.new_context(viewport={"width": 1365, "height": 900}, locale="ar")
    _page = await _context.new_page()
    _page.set_default_timeout(12000)
    async def guard_request(route):
        try:
            validate_url(route.request.url)
            await route.continue_()
        except Exception:
            await route.abort("blockedbyclient")
    await _page.route("**/*", guard_request)
    return _page

@mcp.tool()
async def browser_open(url: str) -> str:
    """Open a public website and return its title and final URL."""
    url = validate_url(url)
    async with _lock:
        page = await ensure_page()
        await page.goto(url, wait_until="domcontentloaded", timeout=45000)
        return f"Title: {await page.title()}\nURL: {page.url}"

@mcp.tool()
async def browser_read() -> str:
    """Read visible text from the current page."""
    async with _lock:
        page = await ensure_page()
        return (await page.locator("body").inner_text(timeout=12000))[:24000]

@mcp.tool()
async def browser_screenshot() -> Image:
    """Return a screenshot image of the current browser viewport."""
    async with _lock:
        page = await ensure_page()
        return Image(data=await page.screenshot(full_page=False, type="png"), format="png")

@mcp.tool()
async def browser_click_link(link_text: str) -> str:
    """Click a visible link by exact accessible name; buttons and form submission are excluded."""
    async with _lock:
        page = await ensure_page()
        link = page.get_by_role("link", name=link_text, exact=True)
        await link.first.click()
        await page.wait_for_load_state("domcontentloaded", timeout=15000)
        return f"Title: {await page.title()}\nURL: {page.url}"

@mcp.tool()
async def browser_click_button(button_text: str) -> str:
    """Click a visible button by its exact accessible name. High-impact actions are blocked."""
    blocked_terms = (
        "delete", "remove", "purchase", "buy", "pay", "checkout",
        "publish", "post", "send", "transfer", "subscribe", "unsubscribe",
        "حذف", "شراء", "ادفع", "الدفع", "نشر", "إرسال", "تحويل", "اشتراك"
    )
    normalized = button_text.strip().casefold()
    if not normalized:
        raise ValueError("A non-empty exact button name is required.")
    if any(term in normalized for term in blocked_terms):
        raise ValueError("This button action is blocked because it may be destructive or financially consequential.")
    async with _lock:
        page = await ensure_page()
        button = page.get_by_role("button", name=button_text, exact=True)
        if await button.count() == 0:
            raise ValueError("No button found with that exact accessible name.")
        await button.first.click()
        try:
            await page.wait_for_load_state("domcontentloaded", timeout=15000)
        except Exception:
            pass
        return f"Clicked button: {button_text}\\nTitle: {await page.title()}\\nURL: {page.url}"

@mcp.tool()
async def browser_fill(label_or_placeholder: str, value: str) -> str:
    """Fill a field by exact label or placeholder. Never submits the form."""
    async with _lock:
        page = await ensure_page()
        field = page.get_by_label(label_or_placeholder, exact=True)
        if await field.count() == 0:
            field = page.get_by_placeholder(label_or_placeholder, exact=True)
        if await field.count() == 0:
            raise ValueError("No field found with that exact label or placeholder.")
        await field.first.fill(value)
        return "Field filled. Form was not submitted."

@mcp.tool()
async def browser_back() -> str:
    """Go back one page in the current browser tab."""
    async with _lock:
        page = await ensure_page()
        await page.go_back(wait_until="domcontentloaded", timeout=15000)
        return f"Title: {await page.title()}\nURL: {page.url}"

@mcp.tool()
async def browser_close() -> str:
    """Close the browser session and clear its in-memory page state."""
    global _playwright, _browser, _context, _page
    async with _lock:
        if _browser:
            await _browser.close()
        if _playwright:
            await _playwright.stop()
        _playwright = _browser = _context = _page = None
    return "Browser session closed."

_browser_smoke_test = "pending"

async def startup_smoke_test():
    global _browser_smoke_test
    test_browser = None
    test_playwright = None
    try:
        # Test Playwright directly: decorated FastMCP tools are FunctionTool objects,
        # not ordinary Python callables.
        test_playwright = await async_playwright().start()
        test_browser = await test_playwright.chromium.launch(headless=True, args=["--no-sandbox"])
        test_page = await test_browser.new_page()
        await test_page.goto("https://example.com", wait_until="domcontentloaded", timeout=45000)
        page_text = await test_page.locator("body").inner_text(timeout=12000)
        screenshot = await test_page.screenshot(full_page=False, type="png")
        page_title = await test_page.title()
        print(f"BROWSER_SMOKE_TITLE={page_title!r}")
        print(f"BROWSER_SMOKE_TEXT={page_text[:500]!r}")
        print(f"BROWSER_SMOKE_SCREENSHOT_BYTES={len(screenshot)}")
        if page_title != "Example Domain" or not page_text.strip() or len(screenshot) < 100:
            raise RuntimeError(f"Browser smoke test incomplete: title={page_title!r}, text_length={len(page_text)}, screenshot_bytes={len(screenshot)}")
        _browser_smoke_test = "passed"
        print("BROWSER_SMOKE_TEST=passed")
    except Exception as exc:
        _browser_smoke_test = "failed"
        print(f"BROWSER_SMOKE_TEST=failed: {type(exc).__name__}: {exc}")
    finally:
        if test_browser:
            await test_browser.close()
        if test_playwright:
            await test_playwright.stop()

async def health(_request):
    return JSONResponse({
        "status": "ok",
        "service": "mustafa-ai-browser",
        "browser_smoke_test": _browser_smoke_test,
        "auth_mode": AUTH_MODE,
    })

mcp_app = mcp.http_app(path="/mcp", transport="streamable-http")

@asynccontextmanager
async def lifespan(parent_app):
    # FastMCP requires its own lifespan to initialize the Streamable HTTP task group.
    async with mcp_app.lifespan(parent_app):
        smoke_task = asyncio.create_task(startup_smoke_test())
        try:
            yield
        finally:
            if not smoke_task.done():
                smoke_task.cancel()
                try:
                    await smoke_task
                except asyncio.CancelledError:
                    pass

app = Starlette(
    routes=[
        Route("/health", health, methods=["GET"]),
        Mount("/", app=mcp_app),
    ],
    lifespan=lifespan,
)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "10000")))
