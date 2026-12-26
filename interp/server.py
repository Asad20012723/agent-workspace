"""Inside Qwen: a local page showing how the model picks each word. Run with `make inside`, then open http://localhost:8110"""
import gc
import json
import logging
import threading
import time
import urllib.request
from contextlib import asynccontextmanager
from pathlib import Path

import mlx.core as mx
from dotenv import dotenv_values
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

import engine

HERE = Path(__file__).parent
IDLE = 300  # seconds before the model is unloaded to free about 3.5 GB
log = logging.getLogger("inside")
lock = threading.Lock()
state = {"model": None, "used": 0.0}
_tracer = {}


def model():
    """Call while holding the lock."""
    if state["model"] is None:
        state["model"] = engine.load()
    state["used"] = time.monotonic()
    return state["model"]


def unload_when_idle(stop):
    while not stop.wait(15):
        with lock:
            if state["model"] and time.monotonic() - state["used"] > IDLE:
                state["model"] = None
                gc.collect()
                mx.clear_cache()


@asynccontextmanager
async def lifespan(_):
    stop = threading.Event()
    threading.Thread(target=unload_when_idle, args=(stop,), daemon=True).start()
    yield
    stop.set()
    if _tracer.get("client"):
        _tracer["client"].shutdown()


app = FastAPI(title="Inside Qwen", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


def tracer():
    """The Langfuse client for the langgraph project, or None when Langfuse is off."""
    env = dotenv_values(HERE.parent / ".env")
    url = env.get("NEXTAUTH_URL") or "http://localhost:3100"
    try:
        with urllib.request.urlopen(f"{url}/api/public/health", timeout=2) as r:
            if r.status != 200:
                return None, url
    except OSError:
        return None, url
    if "client" not in _tracer and env.get("LANGFUSE_INIT_PROJECT_SECRET_KEY"):
        from langfuse import Langfuse

        _tracer["client"] = Langfuse(public_key=env["LANGFUSE_INIT_PROJECT_PUBLIC_KEY"], secret_key=env["LANGFUSE_INIT_PROJECT_SECRET_KEY"], base_url=url, timeout=5)
    return _tracer.get("client"), url


def summary(d):
    """The part worth keeping in Langfuse: small enough to read."""
    chosen = d["answer"][0]
    return {
        "chosen": chosen, "alternatives": d["answer"][1:],
        "best_guess_by_layer": {str(r["layer"]): f"{r['top'][0]['word']} ({r['top'][0]['p']:.0%})" for r in d["layers"] if r["top"][0]["p"] >= 0.01},
        "first_layer_leading": next((r["layer"] for r in d["layers"] if r["rank"] == 1), None),
        "words_that_mattered_most": [w["word"] for w in sorted(d["words"], key=lambda w: w["without"])[:3]],
    }


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=400)


class Pick(Question):
    written: list[int] = Field(default=[], max_length=30)
    trace_id: str | None = Field(default=None, pattern="^[0-9a-f]{32}$")


def record(name, question, output, trace_id=None, confidence=None, usage=None):
    """Save to Langfuse. A problem there never stops the page."""
    try:
        client, url = tracer()
        if not client:
            return None, None
        from langfuse import propagate_attributes

        trace_id = trace_id or client.create_trace_id()
        kind = {"as_type": "generation", "model": "qwen3.5:4b", "usage_details": usage} if usage else {"as_type": "span"}
        with propagate_attributes(user_id="local", tags=["inside-qwen"], trace_name="Inside Qwen"), client.start_as_current_observation(name=name, input=question, output=output, trace_context={"trace_id": trace_id}, **kind):
            pass
        if confidence is not None:
            client.create_score(trace_id=trace_id, name="least_sure_word", value=confidence, data_type="NUMERIC", comment="Lowest chance the model gave to a word it wrote. Confidence, not correctness.")
        return trace_id, f"{url}/project/langgraph/traces/{trace_id}"
    except Exception as e:
        log.warning("Not saved to Langfuse: %s", type(e).__name__)
        return None, None


@app.post("/api/answer")
def answer(q: Question):
    with lock:
        words = model().answer(q.question)
        prompt = len(model().encode(q.question))
    if not words:
        raise HTTPException(502, "The model gave an empty reply")
    text = "".join(w[0]["word"] for w in words)
    trace_id, url = record("answer", q.question, text, confidence=min(w[0]["p"] for w in words), usage={"input": prompt, "output": len(words)})
    return {"words": words, "trace_id": trace_id, "trace_url": url}


@app.post("/api/inspect")
def inspect(q: Pick):
    with lock:
        m = model()
        if any(not 0 <= i < m.m.args.vocab_size for i in q.written):
            raise HTTPException(422, "Unknown word")
        result = m.inspect(q.question, q.written)
    if q.trace_id:
        record("inside: " + json.dumps(result["answer"][0]["word"], ensure_ascii=False), q.question, summary(result), trace_id=q.trace_id)
    return result


@app.get("/")
def page():
    return FileResponse(HERE / "page.html")
