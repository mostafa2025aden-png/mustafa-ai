def mcp_status():
    try:
        import mcp
        return {"mcp": "installed"}
    except Exception as e:
        return {"mcp": "not_installed", "error": str(e)}
