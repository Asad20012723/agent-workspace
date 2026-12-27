"""Local chat service: POST /chat, GET /health, a chat page and a home page."""
import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from agents.sample.graph import build
from workspace.history import MessageTooLong
from workspace.models import ModelNotConfigured
from workspace.tracing import AgentResult, langfuse_up, run_agent

log = logging.getLogger("workspace.api")
PAGES = Path(__file__).parent / "pages"
app = FastAPI(title="Agent workspace")
# Refuse other host names, so a web page can't reach this service through DNS rebinding.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "host.docker.internal"])
agent = build(checkpointer=InMemorySaver())  # conversations last until the service restarts


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    session_id: str | None = Field(default=None, max_length=200)
    user_id: str = Field(default="local", max_length=200)
    tags: list[str] = Field(default=["chat"], max_length=10)


@app.post("/chat")
def chat(request: ChatRequest) -> AgentResult:
    try:
        return run_agent(agent, request.message, session_id=request.session_id, user_id=request.user_id, tags=request.tags)
    except ModelNotConfigured as e:
        raise HTTPException(503, str(e)) from e
    except MessageTooLong as e:
        raise HTTPException(413, str(e)) from e
    except Exception as e:
        log.exception("Agent run failed")
        raise HTTPException(502, f"The agent failed: {type(e).__name__}. See the service log.") from e


@app.get("/health")
def health():
    return {"status": "ok", "langfuse": "up" if langfuse_up() else "down"}


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(PAGES / "home.html")


@app.get("/chat", include_in_schema=False)
def chat_page():
    return FileResponse(PAGES / "chat.html")
