import json
import requests

REGISTRY = "https://registry.modelcontextprotocol.io/v0/servers"


def mcp_status():
    try:
        import mcp
        return {"mcp": "installed"}
    except Exception as e:
        return {"mcp": "not_installed", "error": str(e)}


def _parse_mcp_response(resp):
    ctype = (resp.headers.get("Content-Type") or "").lower()
    raw = (resp.text or "").strip()
    if not raw:
        return {}
    if "text/event-stream" in ctype or raw.startswith("event:") or raw.startswith("data:"):
        last_json = None
        for line in raw.splitlines():
            line = line.strip()
            if line.startswith("data:"):
                payload = line[5:].strip()
                if payload and payload != "[DONE]":
                    try:
                        obj = json.loads(payload)
                        if isinstance(obj, dict) and ("result" in obj or "error" in obj):
                            return obj
                        last_json = obj
                    except Exception:
                        continue
        if last_json is not None:
            return last_json
        return {"raw": raw[:1000]}
    return resp.json()


def _mcp_rpc(url, method, params=None, session_id="", req_id=1, timeout=25):
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "User-Agent": "MustafaAI-MCP/1.0",
    }
    if session_id:
        headers["Mcp-Session-Id"] = session_id
    body = {"jsonrpc": "2.0", "id": req_id, "method": method}
    if params is not None:
        body["params"] = params
    resp = requests.post(url, headers=headers, json=body, timeout=timeout)
    new_sid = resp.headers.get("Mcp-Session-Id") or resp.headers.get("mcp-session-id") or session_id
    if resp.status_code >= 400:
        raise RuntimeError(f"HTTP {resp.status_code}: {(resp.text or '')[:300]}")
    data = _parse_mcp_response(resp)
    if isinstance(data, dict) and data.get("error"):
        raise RuntimeError(f"MCP error: {str(data['error'])[:300]}")
    return data, new_sid


def _mcp_init(url, timeout=25):
    data, sid = _mcp_rpc(
        url,
        "initialize",
        {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "mustafa-ai", "version": "1.0"},
        },
        req_id=1,
        timeout=timeout,
    )
    try:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if sid:
            headers["Mcp-Session-Id"] = sid
        requests.post(
            url,
            headers=headers,
            json={"jsonrpc": "2.0", "method": "notifications/initialized"},
            timeout=8,
        )
    except Exception:
        pass
    return sid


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
        sid = _mcp_init(url, timeout=20)
        data, _ = _mcp_rpc(url, "tools/list", {}, session_id=sid, req_id=2, timeout=20)
        raw_tools = (data.get("result") or {}).get("tools") or []
        tools = [
            {
                "name": t.get("name", ""),
                "description": (t.get("description") or "")[:200],
                "input_schema": t.get("inputSchema") or {},
            }
            for t in raw_tools
        ]
        return {"url": url, "tools": tools}
    except Exception as e:
        return {"error": str(e)}


def mcp_call_tool(url: str, tool_name: str, arguments_json: str = "{}") -> dict:
    """Call a tool on any remote MCP server. arguments_json is a JSON string."""
    try:
        args = json.loads(arguments_json or "{}")
        sid = _mcp_init(url, timeout=20)
        data, _ = _mcp_rpc(
            url,
            "tools/call",
            {"name": tool_name, "arguments": args},
            session_id=sid,
            req_id=3,
            timeout=30,
        )
        res = data.get("result") or {}
        content = res.get("content") or []
        texts = []
        for c in content:
            if isinstance(c, dict) and c.get("text"):
                texts.append(str(c["text"]))
        return {
            "is_error": bool(res.get("isError", False)),
            "result": ("\n".join(texts) if texts else json.dumps(res, ensure_ascii=False))[:6000],
        }
    except Exception as e:
        return {"error": str(e)}


def mcp_tools_test():
    return mcp_list_tools("https://mcp.deepwiki.com/mcp")
