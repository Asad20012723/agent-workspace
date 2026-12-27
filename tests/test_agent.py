import logging

import pytest
from fakes import ScriptedModel, call
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from agents.sample import tools
from agents.sample.graph import MAX_STEPS, build
from workspace.tracing import run_agent


def test_calculator():
    assert tools.calculator.invoke("(3 + 4) * 2 ** 3") == "56"


@pytest.mark.parametrize("bad", ["__import__('os')", "9**9**9", "a+1", "'x'*9", "1" * 300])
def test_calculator_rejects_unsafe_input(bad):
    with pytest.raises((ValueError, SyntaxError)):
        tools.calculator.func(bad)


def test_search_finds_the_right_file():
    assert "[workspace.md" in (found := tools.search_docs.invoke("mascot name")) and "Bluebill" in found
    assert tools.search_docs.invoke("zzzz") == "No matching passages found."


def test_search_ranks_rare_words_above_headings(tmp_path, monkeypatch):
    for name in ("a", "b", "c", "d"):
        (tmp_path / f"{name}.md").write_text(f"# Shop guide\n\nThe shop guide covers topic {name}.")
    (tmp_path / "z.md").write_text("# Shop guide\n\nThe depot is in Dayton.")
    monkeypatch.setattr(tools, "DOCS", tmp_path)
    assert tools.search_docs.invoke("shop guide depot").startswith("[z.md: Shop guide] The depot is in Dayton.")


def test_search_ignores_links_outside_docs(tmp_path, monkeypatch):
    (tmp_path / "secret.md").write_text("password hunter2")
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "link.md").symlink_to(tmp_path / "secret.md")
    monkeypatch.setattr(tools, "DOCS", docs)
    assert "hunter2" not in tools.search_docs.invoke("password")


def test_agent_uses_tool_then_answers():
    model = ScriptedModel(replies=[call("calculator", expression="6*7"), AIMessage("42")])
    result = run_agent(build(model), "6*7?")
    assert (result.reply, result.tools, result.steps) == ("42", ["calculator"], 2)
    assert model.seen[1][-1].content == "42"


def test_tool_errors_go_back_to_the_model():
    model = ScriptedModel(replies=[call("calculator", expression="1/0"), AIMessage("You can't divide by zero.")])
    assert "zero" in run_agent(build(model), "1/0?").reply
    assert "Tool error" in model.seen[1][-1].content


def test_step_limit():
    result = run_agent(build(ScriptedModel(replies=[call("calculator", expression="1+1")])), "loop")
    assert result.steps == MAX_STEPS and "stopped after" in result.reply


def test_works_and_warns_when_langfuse_is_down(caplog):
    with caplog.at_level(logging.WARNING, "workspace.tracing"):
        result = run_agent(build(ScriptedModel(replies=[AIMessage("hi")])), "hello")
    assert result.reply == "hi" and result.trace_url is None
    assert "Langfuse is unreachable" in caplog.text


def test_session_memory_resets_step_count():
    model = ScriptedModel(replies=[call("calculator", expression="1+1"), AIMessage("2"), AIMessage("again")])
    agent = build(model, InMemorySaver())
    run_agent(agent, "first", session_id="s")
    second = run_agent(agent, "second", session_id="s")
    assert second.steps == 1 and second.tools == [] and len(model.seen[2]) > 4
