"""Checks against the real model. Needs Ollama, `make inside` and Langfuse running: make test-inside"""
import json
import math
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import mlx.core as mx
import pytest

import engine

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
QUESTIONS = ["What is the capital of Australia? Answer with the city only.", "What is the capital of the state containing Dallas? One word only.", "What is 7 times 8? Number only."]


def post(url, body, **headers):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **headers})
    return json.load(urllib.request.urlopen(req, timeout=100))


@pytest.fixture(scope="module")
def ollama():
    """Ask Ollama first and let it unload, so two copies of the model don't fill the memory."""
    out = {}
    for q in QUESTIONS:
        out[q] = post("http://127.0.0.1:11434/api/chat", {"model": "qwen3.5:4b", "messages": [{"role": "user", "content": q}], "stream": False, "think": False, "logprobs": True, "top_logprobs": 3, "keep_alive": 0 if q == QUESTIONS[-1] else "1m", "options": {"num_predict": 1, "temperature": 0}})
    return out


@pytest.fixture(scope="module")
def m(ollama):
    return engine.load()


@pytest.mark.parametrize("question", QUESTIONS)
def test_same_answer_and_confidence_as_ollama(m, ollama, question):
    r = ollama[question]
    ids = m.encode(question)
    assert len(ids) == r["prompt_eval_count"]
    theirs = r["logprobs"][0]["top_logprobs"][0]
    mine = m.top(m.unembed(m.run(ids)[0, -1]), 1)[0]
    assert mine["word"] == theirs["token"] and abs(mine["p"] - math.exp(theirs["logprob"])) < 0.05


def test_our_layer_by_layer_pass_equals_the_library(m):
    ids = m.encode(QUESTIONS[0])
    assert mx.allclose(m.unembed(m.run(ids)[0]), m.m(mx.array([ids]))[0].astype(mx.float32), atol=0.2)


def test_attention_maps_rebuild_the_real_layer_output(m):
    _, states = m.run(m.encode(QUESTIONS[1]), keep=True)
    i = 23
    layer, x = m.layers[i], states[i - 1]
    a, h = layer.self_attn, layer.input_layernorm(x)
    v = mx.repeat(a.v_proj(h).reshape(1, h.shape[1], a.num_key_value_heads, -1).transpose(0, 2, 1, 3), a.num_attention_heads // a.num_key_value_heads, axis=1)
    weights = m.attention(layer, x)
    assert mx.allclose(weights.sum(axis=-1), mx.ones(a.num_attention_heads), atol=1e-3)
    gate = mx.split(a.q_proj(h).reshape(1, h.shape[1], a.num_attention_heads, -1), 2, axis=-1)[1][0, -1].reshape(-1)
    rebuilt = a.o_proj((weights[:, None] @ v[0].astype(mx.float32))[:, 0].reshape(-1) * mx.sigmoid(gate))
    real = a(h, mask="causal")[0, -1]
    assert (mx.linalg.norm(rebuilt - real) / mx.linalg.norm(real.astype(mx.float32))).item() < 0.05


def test_finds_the_hidden_step(m):
    d = m.inspect(QUESTIONS[1])
    assert d["answer"][0]["word"] == "Austin" and len(d["layers"]) == 32 and len(d["attention"]) == 8
    middle = [t["word"].strip() for r in d["layers"][20:29] for t in r["top"]]
    assert "Texas" in middle and "Texas" not in QUESTIONS[1]
    hurt = [w["word"].strip() for w in sorted(d["words"], key=lambda w: w["without"])[:2]]
    assert set(hurt) == {"capital", "Dallas"}
    assert abs(d["layers"][-1]["p"] - d["answer"][0]["p"]) < 1e-3


def test_page_saves_to_langfuse():
    import fuse

    a = post("http://127.0.0.1:8110/api/answer", {"question": QUESTIONS[2]})
    assert "".join(w[0]["word"] for w in a["words"]) == "56" and a["trace_url"]
    post("http://127.0.0.1:8110/api/inspect", {"question": QUESTIONS[2], "trace_id": a["trace_id"]})
    for _ in range(20):
        rows = fuse.call("langgraph", "/api/public/v2/observations", traceId=a["trace_id"], fields="core,basic,io")["data"]
        if len(rows) >= 2:
            break
        time.sleep(2)
    assert any(r["name"].startswith("inside:") and "best_guess_by_layer" in str(r["output"]) for r in rows)


@pytest.mark.parametrize("body,headers,code", [({"question": ""}, {}, 422), ({"question": "x" * 401}, {}, 422), ({"question": "hi"}, {"Host": "evil.example"}, 400)])
def test_page_refuses_bad_requests(body, headers, code):
    with pytest.raises(urllib.error.HTTPError) as e:
        post("http://127.0.0.1:8110/api/answer", body, **headers)
    assert e.value.code == code
