import json
import requests

REGISTRY = "https://registry.modelcontextprotocol.io/v0/servers"


def mcp_status():
    try:
        import mcp
        return {"mcp": "installed"}
    except Exception as e:
        return {"mcp": "not_installed", "error": str(e)}


def _connect(url):
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client
    return ClientSession, streamable_http_client


def _run_async(coro, timeout=45):
    import asyncio
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result(timeout=timeout)


def mcp_registry_search(query: str) -> dict:
    """Search the official MCP registry for free remote servers by keyword."""
    try:
        r = requests.get(REGISTRY, params={"search": query, "version": "latest", "limit": 30}, timeout=20)
        data = r.json()
        out = []
        for item in data.get("servers", []):
            srv = item.get("server", item)
            for remote in srv.get("remotes", []) or []:
                if remote.get("type") != "streamable-http":
                    continue
                headers = remote.get("headers", []) or []
                if any(h.get("isRequired") for h in headers):
                    continue
                out.append({
                    "name": srv.get("name", ""),
                    "description": (srv.get("description", "") or "")[:200],
                    "url": remote.get("url", ""),
                })
                break
        return {"count": len(out), "servers": out[:15]}
    except Exception as e:
        return {"error": str(e)}


def mcp_list_tools(url: str) -> dict:
    """List tools of any remote MCP server by its URL."""
    try:
        ClientSession, streamable_http_client = _connect(url)

        async def run():
            async with streamable_http_client(url) as conn:
                read, write = conn[0], conn[1]
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    return [
                        {
                            "name": t.name,
                            "description": (t.description or "")[:200],
                            "input_schema": t.inputSchema,
                        }
                        for t in tools.tools
                    ]

        return {"url": url, "tools": _run_async(run())}
    except Exception as e:
        return {"error": str(e)}


def mcp_call_tool(url: str, tool_name: str, arguments_json: str = "{}") -> dict:
    """Call a tool on any remote MCP server. arguments_json is a JSON string."""
    try:
        ClientSession, streamable_http_client = _connect(url)
        args = json.loads(arguments_json or "{}")

        async def run():
            async with streamable_http_client(url) as conn:
                read, write = conn[0], conn[1]
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool(tool_name, args)
                    texts = [c.text for c in result.content if hasattr(c, "text")]
                    return {
                        "is_error": bool(getattr(result, "isError", False)),
                        "result": "\n".join(texts)[:6000],
                    }

        return _run_async(run())
    except Exception as e:
        return {"error": str(e)}


def mcp_tools_test():
    return mcp_list_tools("https://mcp.deepwiki.com/mcp")
