from fakes import ScriptedModel
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from agents.sample.graph import build
from workspace import api

http = TestClient(api.app, base_url="http://localhost")


def test_chat(monkeypatch):
    monkeypatch.setattr(api, "agent", build(ScriptedModel(replies=[AIMessage("hello")])))
    body = http.post("/chat", json={"message": "hi", "session_id": "s1"}).json()
    assert body["reply"] == "hello" and body["session_id"] == "s1"


def test_missing_model_key_is_explained(monkeypatch):
    monkeypatch.setattr(api, "agent", build())
    response = http.post("/chat", json={"message": "hi"})
    assert response.status_code == 503 and "ANTHROPIC_API_KEY" in response.json()["detail"]


def test_validation_health_and_pages():
    assert http.post("/chat", json={"message": ""}).status_code == 422
    assert http.get("/health").json() == {"status": "ok", "langfuse": "down"}
    assert "Langflow" in http.get("/").text and "View trace" in http.get("/chat").text


def test_other_host_names_are_refused():
    assert http.get("/health", headers={"host": "evil.example"}).status_code == 400


def test_users_with_the_same_session_id_do_not_share_messages(monkeypatch):
    model = ScriptedModel(replies=[AIMessage("ok")])
    monkeypatch.setattr(api, "agent", build(model, InMemorySaver()))
    for user, message in (("alice", "my secret is heron"), ("bob", "what did I say?"), ("alice", "and me?")):
        assert http.post("/chat", json={"message": message, "session_id": "s1", "user_id": user}).json()["session_id"] == "s1"
    texts = [" ".join(m.content for m in sent[1:]) for sent in model.seen]
    assert "heron" not in texts[1] and "heron" in texts[2] and "what did I say?" not in texts[2]


def test_message_too_long_for_the_model_is_explained(monkeypatch):
    monkeypatch.setattr("workspace.history.input_limit", lambda: 500)
    monkeypatch.setattr(api, "agent", build(ScriptedModel(replies=[AIMessage("ok")])))
    response = http.post("/chat", json={"message": "a" * 8000})
    assert response.status_code == 413 and "too long" in response.json()["detail"]
