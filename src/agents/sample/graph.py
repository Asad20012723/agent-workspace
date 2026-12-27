"""Sample tool-calling agent with typed state, a step limit and tool error handling."""
from typing import Annotated, Literal, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, SystemMessage, ToolMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode

from agents.sample.tools import TOOLS
from workspace.history import fit
from workspace.models import chat_model
from workspace.tracing import traced

MAX_STEPS = 6  # model calls per question
PROMPT = (
    "You are a helpful assistant for this workspace. Use the calculator for all arithmetic. "
    "Use search_docs for questions about the workspace, and name the file you used. "
    "If the tools don't have the answer, say so. Keep answers short."
)


class State(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    steps: int


def build(model=None, checkpointer=None):
    def call_model(state: State):
        bound = (model or chat_model()).bind_tools(TOOLS)
        reply = bound.invoke([SystemMessage(PROMPT), *fit(state["messages"], PROMPT, TOOLS)])
        return {"messages": [reply], "steps": state.get("steps", 0) + 1}

    def stop_at_limit(state: State):
        # Answer the pending tool calls so the saved conversation stays valid.
        pending = [ToolMessage("Skipped: step limit reached.", tool_call_id=c["id"]) for c in state["messages"][-1].tool_calls]
        return {"messages": [*pending, AIMessage(f"I stopped after {MAX_STEPS} steps without finishing. Try a simpler question.")]}

    def route(state: State) -> Literal["tools", "limit", "__end__"]:
        if not state["messages"][-1].tool_calls:
            return END
        return "limit" if state["steps"] >= MAX_STEPS else "tools"

    builder = StateGraph(State)
    builder.add_node("model", call_model)
    builder.add_node("tools", ToolNode(TOOLS, handle_tool_errors=lambda e: f"Tool error: {e}"))
    builder.add_node("limit", stop_at_limit)
    builder.add_edge(START, "model")
    builder.add_conditional_edges("model", route)
    builder.add_edge("tools", "model")
    builder.add_edge("limit", END)
    return traced(builder.compile(checkpointer=checkpointer, name="sample"), "sample")


graph = build()
