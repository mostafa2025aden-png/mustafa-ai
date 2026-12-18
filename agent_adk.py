def adk_status():
    try:
        import google.adk
        return {"adk": "installed"}
    except Exception as e:
        return {"adk": "not_installed", "error": str(e)}
def adk_agent_test():
    try:
        from google.adk.agents import LlmAgent

        def ping_tool(text: str) -> dict:
            """Echo tool for testing."""
            return {"echo": text}

        agent = LlmAgent(
            name="mustafa_agent",
            model="gemini-2.5-flash",
            instruction="You are Mustafa AI assistant. Answer in Arabic.",
            tools=[ping_tool],
        )
        return {"agent": agent.name, "tools": len(agent.tools)}
    except Exception as e:
        return {"error": str(e)}
