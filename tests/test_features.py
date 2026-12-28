import asyncio
import os
import tempfile

import pytest
from langchain_core.messages import AIMessage

from prod import features


class Model:
    def __init__(self, text=None):
        self.text = text

    def invoke(self, messages):
        if self.text is None:
            raise RuntimeError("down")
        return AIMessage(self.text)


def test_backup_model_and_output_guardrail():
    model = features.SafeModel(Model(), Model("key gsk_" + "a" * 30))
    assert model.invoke([]).content == "key [hidden]"


def test_tool_guardrail_and_limit(monkeypatch):
    async def echo(x):
        return x

    features.calls.clear()
    monkeypatch.setenv("MAX_TOOL_CALLS", "2")
    tool = features.safe_tool(echo)
    assert asyncio.run(tool("goa")) == "goa"
    with pytest.raises(ValueError):
        tool("x" * 4000)
    with pytest.raises(RuntimeError):
        tool("goa")


def test_memory_is_used_later(monkeypatch):
    monkeypatch.setenv("MEMORY_DB", os.path.join(tempfile.mkdtemp(), "m.db"))
    supervisor = features.with_memory(lambda state: {})
    supervisor({"user_query": "remember: we are vegetarian", "user_id": "asha"})
    later = supervisor({"user_query": "Plan Goa", "user_id": "asha"})
    assert "vegetarian" in later["user_query"]


def test_agent_chooses_its_tool():
    from types import SimpleNamespace
    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel

    class ToolModel(GenericFakeChatModel):
        def bind_tools(self, tools, **kwargs):
            return self

    async def search(query):
        return "Hotel A"

    model = ToolModel(messages=iter([
        AIMessage("", tool_calls=[{"name": "hotels", "args": {"query": "Goa"}, "id": "1"}]),
        AIMessage("Hotel A is an option")]))
    agents = SimpleNamespace(llm=SimpleNamespace(main=model), tavily_mcp_search=search)
    agent = features.choosing(agents, None, "hotel_results", "You research hotels.", ["hotels"])
    assert agent({"user_query": "Goa trip"})["hotel_results"] == "Hotel A is an option"
