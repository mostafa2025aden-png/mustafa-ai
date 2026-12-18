from mcp_client import mcp_registry_search, mcp_list_tools, mcp_call_tool

def adk_status():
    try:
        import google.adk
        return {"adk": "installed"}
    except Exception as e:
        return {"adk": "not_installed", "error": str(e)}

def build_agent():
    from google.adk.agents import LlmAgent

    return LlmAgent(
        name="mustafa_agent",
        model="gemini-2.5-flash",
        instruction=(
            "You are Mustafa AI assistant. Answer in Arabic. "
            "You have 3 master tools to reach thousands of free MCP servers: "
            "1) mcp_registry_search: search the MCP registry by English keyword. "
            "2) mcp_list_tools: open a server URL and see its tools and input_schema. "
            "3) mcp_call_tool: call a tool on a server URL with arguments_json. "
            "When a task needs an external capability, search the registry first, "
            "pick a free server, list its tools, then call the right tool. "
            "Never invent results. If a server fails, try another one. "
            "If nothing works, say so honestly."
        ),
        tools=[mcp_registry_search, mcp_list_tools, mcp_call_tool],
    )

def adk_agent_test():
    try:
        agent = build_agent()
        return {"agent": agent.name, "tools": len(agent.tools)}
    except Exception as e:
        return {"error": str(e)}

def adk_mcp_test():
    try:
        agent = build_agent()
        return {
            "agent": agent.name,
            "master_tools": [t.__name__ for t in agent.tools],
        }
    except Exception as e:
        return {"error": str(e)}
