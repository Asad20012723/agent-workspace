from fakes import ScriptedModel
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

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
