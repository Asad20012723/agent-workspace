import pytest
from fakes import ScriptedModel, call
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver

from agents.sample.graph import PROMPT, build
from agents.sample.tools import TOOLS
from workspace.history import MessageTooLong, fit, size, tokens
from workspace.tracing import run_agent

LIMIT = 3072


def total(messages):
    return sum(map(size, messages)) + tokens(PROMPT)


def test_long_conversation_stays_inside_the_context(monkeypatch):
    monkeypatch.setattr("workspace.history.input_limit", lambda: LIMIT)
    model = ScriptedModel(replies=[AIMessage("b" * 3000)])
    agent = build(model, InMemorySaver())
    for i in range(30):
        run_agent(agent, f"question {i} " + "a" * 4000, session_id="s")
    for i, sent in enumerate(model.seen):
        assert total(sent[1:]) <= LIMIT and sent[1].type == "human" and sent[-1].content.startswith(f"question {i} ")


def test_short_conversation_is_sent_whole():
    messages = [HumanMessage("one"), AIMessage("two"), HumanMessage("three")]
    assert fit(messages, PROMPT, TOOLS, LIMIT) == messages


def test_tool_calls_and_results_are_never_separated():
    old = [HumanMessage("x" * 3000), call("calculator", expression="1+1"), ToolMessage("2", tool_call_id="call-0"), AIMessage("y" * 3000)]
    new = [HumanMessage("next"), call("search_docs", 1, query="q"), ToolMessage("found", tool_call_id="call-1")]
    assert fit([*old, *new], PROMPT, TOOLS, 1500) == new


def test_large_tool_results_are_shortened_oldest_first():
    turn = [HumanMessage("q")]
    for i in range(6):
        turn += [call("search_docs", i, query="q"), ToolMessage(f"result {i} " + "z" * 2400, tool_call_id=f"call-{i}")]
    sent = fit(turn, PROMPT, TOOLS, LIMIT)
    assert total(sent) <= LIMIT and len(sent) == len(turn)
    assert "shortened" in sent[2].content and sent[-1] == turn[-1] and "shortened" not in turn[2].content


def test_message_that_can_never_fit_is_refused():
    with pytest.raises(MessageTooLong):
        fit([HumanMessage("\u4f60" * 8000)], PROMPT, TOOLS, LIMIT)
    assert fit([HumanMessage("a" * 7900)], PROMPT, TOOLS, LIMIT)
