"""Langfuse tracing for every agent.

    graph = traced(builder.compile(), "my_agent")     # traced everywhere, including Studio
    result = run_agent(graph, "hello", session_id="s1", user_id="me", tags=["demo"])
"""
import json
import logging
import time
import urllib.request
import uuid
from contextlib import nullcontext
from functools import lru_cache

from pydantic import BaseModel

from workspace.config import settings

log = logging.getLogger("workspace.tracing")
_health = {"checked": 0.0, "ok": False}


class AgentResult(BaseModel):
    reply: str
    session_id: str
    trace_id: str | None = None
    trace_url: str | None = None
    tools: list[str] = []
    steps: int = 0


@lru_cache
def client():
    """The shared Langfuse client, or None when keys are missing."""
    s = settings()
    if not (s.langfuse_public_key and s.langfuse_secret_key.get_secret_value()):
        log.warning("Langfuse keys are missing; runs will not be traced")
        return None
    from langfuse import Langfuse

    return Langfuse(public_key=s.langfuse_public_key, secret_key=s.langfuse_secret_key.get_secret_value(), base_url=s.langfuse_url, timeout=5)


def langfuse_up() -> bool:
    """Check Langfuse at most every 15 seconds; log a warning when it is unreachable."""
    if time.monotonic() - _health["checked"] < 15 and _health["checked"]:
        return _health["ok"]
    try:
        with urllib.request.urlopen(f"{settings().langfuse_url}/api/public/health", timeout=2) as r:
            _health["ok"] = r.status == 200
    except OSError as e:
        _health["ok"] = False
        log.warning("Langfuse is unreachable (%s); continuing without tracing", e)
    _health["checked"] = time.monotonic()
    return _health["ok"]


def traced(graph, name: str):
    """Attach Langfuse to a compiled graph."""
    if client() is None:
        return graph
    from langfuse.langchain import CallbackHandler

    handler = CallbackHandler(public_key=settings().langfuse_public_key)
    return graph.with_config(callbacks=[handler], run_name=name, metadata={"langfuse_tags": [name]})


def run_agent(graph, message: str, *, session_id: str | None = None, user_id: str = "local", tags: list[str] | None = None) -> AgentResult:
    """Run a message through a graph and return the reply with its trace link.

    Memory belongs to a user and session together, so two users with the same session_id never share it.
    user_id is taken on trust: before hosting this, set it from a login, never from the request.
    """
    session_id = session_id or uuid.uuid4().hex
    tracer = client() if langfuse_up() else None
    trace_id, observation, attributes = None, nullcontext(), nullcontext()
    if tracer:
        from langfuse import propagate_attributes
        from opentelemetry.trace import get_current_span

        # Join the surrounding trace if there is one (an eval run), otherwise start our own.
        trace_id = tracer.get_current_trace_id() if get_current_span().get_span_context().is_valid else None
        context = None if trace_id else {"trace_id": (trace_id := tracer.create_trace_id())}
        observation = tracer.start_as_current_observation(name=graph.name or "agent", as_type="agent", input=message, trace_context=context)
        attributes = propagate_attributes(session_id=session_id, user_id=user_id, tags=tags or [])
    with observation as span, attributes:
        state = graph.invoke({"messages": [("user", message)], "steps": 0}, {"configurable": {"thread_id": json.dumps([user_id, session_id])}})
        messages = state["messages"]
        reply = messages[-1].text
        if span:
            span.update(output=reply)
    last_user = max(i for i, m in enumerate(messages) if m.type == "human")
    tools = [c["name"] for m in messages[last_user:] if m.type == "ai" for c in m.tool_calls]
    s = settings()
    url = f"{s.langfuse_url}/project/{s.langfuse_project}/traces/{trace_id}" if trace_id else None
    return AgentResult(reply=reply, session_id=session_id, trace_id=trace_id, trace_url=url, tools=tools, steps=state.get("steps", 0))


def flush():
    if client() and langfuse_up():
        client().flush()
