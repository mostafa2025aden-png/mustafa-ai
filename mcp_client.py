def mcp_status():
    try:
        import mcp
        return {"mcp": "installed"}
    except Exception as e:
        return {"mcp": "not_installed", "error": str(e)}

def mcp_tools_test():
    try:
        import asyncio
        from mcp import ClientSession
        from mcp.client.streamable_http import streamable_http_client as streamablehttp_client

        async def run():
            async with streamablehttp_client("https://mcp.deepwiki.com/mcp") as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    return [t.name for t in tools.tools]

        return {"server": "deepwiki", "tools": asyncio.run(run())}
    except Exception as e:
        return {"error": str(e)}
