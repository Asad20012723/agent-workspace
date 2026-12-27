"""Scaffold a traced LangGraph agent: python3 scripts/new_agent.py <name>"""
import json
import keyword
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = '''"""__NAME__ agent. Try it: uv run python -m agents.__NAME__.graph "your question" """
import sys
from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage, SystemMessage
from langchain_core.tools import tool
from langgraph.graph import START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition

from workspace.history import fit
from workspace.models import chat_model
from workspace.tracing import flush, run_agent, traced


class State(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    steps: int


@tool
def word_count(text: str) -> int:
    """Count the words in a text."""
    return len(text.split())


TOOLS = [word_count]
PROMPT = "You are a helpful assistant."


def build(model=None):
    def call_model(state: State):
        reply = (model or chat_model()).bind_tools(TOOLS).invoke([SystemMessage(PROMPT), *fit(state["messages"], PROMPT, TOOLS)])
        return {"messages": [reply], "steps": state.get("steps", 0) + 1}

    builder = StateGraph(State)
    builder.add_node("model", call_model)
    builder.add_node("tools", ToolNode(TOOLS, handle_tool_errors=lambda e: f"Tool error: {e}"))
    builder.add_edge(START, "model")
    builder.add_conditional_edges("model", tools_condition)
    builder.add_edge("tools", "model")
    return traced(builder.compile(name="__NAME__").with_config(recursion_limit=15), "__NAME__")


graph = build()

if __name__ == "__main__":
    result = run_agent(graph, " ".join(sys.argv[1:]) or "Hello", tags=["cli"])
    print(result.reply, result.trace_url or "(not traced)", sep="\\n")
    flush()
'''


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    name = sys.argv[1]
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,39}", name) or keyword.iskeyword(name):
        raise SystemExit("Use lowercase letters, digits and underscores, starting with a letter.")
    folder, config_path = ROOT / "src/agents" / name, ROOT / "langgraph.json"
    config = json.loads(config_path.read_text())
    if folder.exists() or name in config["graphs"]:
        raise SystemExit(f"{name} already exists")
    folder.mkdir()
    (folder / "__init__.py").touch()
    (folder / "graph.py").write_text(TEMPLATE.replace("__NAME__", name))
    config["graphs"][name] = f"./src/agents/{name}/graph.py:graph"
    config_path.write_text(json.dumps(config, indent=2) + "\n")
    print(f"Created src/agents/{name}/graph.py and registered it in langgraph.json")


if __name__ == "__main__":
    main()
