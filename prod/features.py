"""Adds limits, backup model, guardrails, memory and tool choice around your agents.
Your agents.py is not edited: install() wraps it while the app is running."""
import asyncio
import logging
import re
from collections import Counter

from langchain_core.messages import AIMessage
from langgraph.config import get_config

from . import memory
from .settings import env

log = logging.getLogger("prod")
calls = Counter()
SECRET = re.compile(r"gsk_\w{20,}|tvly-[\w-]{20,}|sk-[\w-]{30,}|postgres(?:ql)?://\S+:\S+@\S+|\b(?:\d{4}[ -]){3}\d{4}\b")
INJECTION = re.compile(r"ignore (?:all |your )?(?:previous|prior) instructions", re.I)


def limit(kind, maximum):
    """Counts model or tool calls for one chat."""
    try:
        chat = get_config()["configurable"].get("thread_id", "local")
    except RuntimeError:
        chat = "local"
    calls[(chat, kind)] += 1
    if calls[(chat, kind)] > int(env(f"MAX_{kind.upper()}_CALLS", str(maximum))):
        raise RuntimeError(f"{kind} call limit reached for this chat")


class SafeModel:
    def __init__(self, main, backup=None):
        self.main, self.backup = main, backup

    def invoke(self, messages, *args, **kwargs):
        limit("model", 15)
        try:
            out = self.main.invoke(messages, *args, **kwargs)
        except Exception:
            if not self.backup:
                raise
            log.exception("main model failed, using the backup model")
            out = self.backup.invoke(messages, *args, **kwargs)
        if isinstance(out.content, str):
            out = out.model_copy(update={"content": SECRET.sub("[hidden]", out.content)})
        return out


def safe_tool(function):
    def call(*args):
        limit("tool", 15)
        if any(len(str(a)) > 3000 or SECRET.search(str(a)) for a in args):
            raise ValueError("Tool call blocked")

        async def run():
            result = await function(*args)
            text = str(result)
            if SECRET.search(text) or INJECTION.search(text):
                return INJECTION.sub("[removed]", SECRET.sub("[hidden]", text))
            return result

        return run()

    return call


def user_of(state):
    try:
        import streamlit as st
        if "user" in st.session_state:
            return st.session_state.user
    except Exception:
        pass
    return state.get("user_id") or "local"


def with_memory(supervisor):
    """Say "remember: we are vegetarian" once and later trips use it."""
    def run(state):
        user = user_of(state)
        for fact in re.findall(r"remember(?: that)?[:,]? +([^.\n]+)", state["user_query"], re.I):
            if not SECRET.search(fact) and not INJECTION.search(fact):
                memory.save_fact(user, fact.strip())
        saved = memory.facts(user)
        if not saved:
            return supervisor(state)
        query = f"{state['user_query']}\nSaved preferences: {'; '.join(saved)}"
        return {**supervisor({**state, "user_query": query}), "user_query": query}

    return run


def choosing(agents, original, key, job, names):
    """Optional: the agent decides which of its tools to call."""
    def run(state):
        from langchain.agents import create_agent
        from langchain_core.tools import StructuredTool

        async def airports():
            """List airports."""
            return str(await agents.aviation_mcp_call("list_airports"))[:2000]

        async def airlines():
            """List airlines."""
            return str(await agents.aviation_mcp_call("list_airlines"))[:2000]

        async def hotels(query: str):
            """Search the web for hotels."""
            return str(await agents.tavily_mcp_search(query))[:3000]

        async def current_weather(city: str):
            """Current weather of a city."""
            return str(await agents.weather_mcp_search(city))

        async def forecast(city: str):
            """Weather forecast of a city."""
            return str(await agents.forcast_mcp_search(city))

        every = {f.__name__: f for f in (airports, airlines, hotels, current_weather, forecast)}
        try:
            limit("model", 15)
            model = agents.llm.main
            agent = create_agent(model, [StructuredTool.from_function(coroutine=every[n]) for n in names],
                                 system_prompt=f"{job} Use only the tools you need. Never invent prices.")
            question = f"{state['user_query']}\nTrip details: {state.get('trip_constraints', {})}"
            out = asyncio.run(agent.ainvoke({"messages": [("user", question)]}, {"recursion_limit": 8}))
            text = SECRET.sub("[hidden]", out["messages"][-1].content)
        except Exception:
            log.exception("tool choice failed, using your original agent")
            return original(state)
        return {key: text, "messages": [AIMessage(content=f"{job} Done.")],
                "llm_calls": state.get("llm_calls", 0) + 1}

    return run


def install():
    """Call this BEFORE importing graph."""
    import agents
    import psycopg
    from psycopg.rows import dict_row
    if getattr(agents, "_prod_installed", False):
        return
    # LangGraph's PostgreSQL saver needs these settings; graph.py does not pass them.
    connect = psycopg.connect
    psycopg.connect = lambda *a, **k: connect(*a, **{"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row, **k})
    backup = None
    if env("GROQ_API_KEY") not in ("", "test"):
        from langchain_groq import ChatGroq
        backup = ChatGroq(model=env("BACKUP_MODEL", "openai/gpt-oss-20b"), temperature=0, max_tokens=3500)
    agents.llm = SafeModel(agents.llm, backup)
    if hasattr(agents, "revision_llm"):
        agents.revision_llm = SafeModel(agents.revision_llm, backup)
    for name in ("weather_mcp_search", "forcast_mcp_search", "tavily_mcp_search", "aviation_mcp_call"):
        setattr(agents, name, safe_tool(getattr(agents, name)))
    agents.supervisor_agent = with_memory(agents.supervisor_agent)
    if env("AGENT_TOOLS").lower() == "true":
        for name, key, job, tools in (
                ("flight_agent", "flight_results", "You research flights.", ["airports", "airlines"]),
                ("hotel_agent", "hotel_results", "You research hotels.", ["hotels"]),
                ("weather_agent", "weather_results", "You report the weather.", ["current_weather", "forecast"])):
            setattr(agents, name, choosing(agents, getattr(agents, name), key, job, tools))
    agents._prod_installed = True
