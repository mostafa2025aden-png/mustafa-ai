import os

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
        model="gemini-3.8-flash",
        instruction=(
            "You are Mustafa AI assistant. Answer in Arabic. "
            "You have 3 master tools to reach thousands of free MCP servers: "
            "1) mcp_registry_search: search the MCP registry by English keyword. "
            "2) mcp_list_tools: open a server URL and see its tools and input_schema. "
            "3) mcp_call_tool: call a tool on a server URL with arguments_json. "
            "When a task needs external or live data, you MUST actually use the tools: "
            "search the registry, list the server tools, then call the right tool. "
            "If a server fails or returns an error, try the next server from the "
            "search results. Try at least 3 different servers before giving up. "
            "STRICT RULE: never give numbers, prices, weather, or facts that did not "
            "come from a tool result in this conversation. "
            "If all servers fail, say honestly that the servers failed and stop. "
            "Do not fill the gap from your own knowledge. "
            "Always mention the exact server name and its full URL."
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

def run_adk_chat(message: str) -> dict:
    try:
        import asyncio
        from google.adk.runners import InMemoryRunner
        from google.genai import types

        if not os.environ.get("GOOGLE_API_KEY") and os.environ.get("GEMINI_API_KEY"):
            os.environ["GOOGLE_API_KEY"] = os.environ["GEMINI_API_KEY"]

        async def run():
            runner = InMemoryRunner(agent=build_agent(), app_name="mustafa_ai")
            session = await runner.session_service.create_session(
                app_name="mustafa_ai", user_id="owner"
            )
            content = types.Content(
                role="user", parts=[types.Part(text=message)]
            )
            reply = ""
            used_tools = []
            async for event in runner.run_async(
                user_id="owner", session_id=session.id, new_message=content
            ):
                try:
                    for call in event.get_function_calls():
                        used_tools.append(call.name)
                except Exception:
                    pass
                if event.is_final_response() and event.content and event.content.parts:
                    reply = "".join(
                        p.text for p in event.content.parts if getattr(p, "text", None)
                    )
            if reply:
                proof = ", ".join(used_tools) if used_tools else "لا شيء"
                reply = reply + "\n\n[الأدوات المستخدمة فعلياً: " + proof + "]"
            return reply

        text = asyncio.run(run())
        if not text:
            return {"error": "empty_reply"}
        return {"reply": text}
    except Exception as e:
        return {"error": str(e)}

def chat_with_fallback(prompt, old_run_agent, user, mems, hist, img_b64=None, mime=None):
    if not img_b64:
        try:
            result = run_adk_chat(prompt)
            if result.get("reply"):
                return result["reply"], {}
        except Exception:
            pass
    return old_run_agent(prompt, user, mems, hist, img_b64=img_b64, mime=mime)
