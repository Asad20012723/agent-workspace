"""Langflow features: flows, projects, runs, memory, files, components."""
import json
import urllib.request
import uuid

import lf
import pytest


def test_flow_create_edit_and_delete(ava, temp_flow):
    path = f"/api/v1/flows/{temp_flow['id']}"
    assert lf.call(path, {"description": "edited"}, "PATCH", key=ava["key"])["description"] == "edited"
    assert lf.call(path, key=ava["key"])["description"] == "edited"
    lf.call(path, method="DELETE", key=ava["key"])
    with pytest.raises(RuntimeError, match="404"):
        lf.call(path, key=ava["key"])


def test_project_create_and_delete(ava):
    name = f"tmp-{uuid.uuid4().hex[:8]}"
    made = lf.call("/api/v1/projects/", {"name": name}, key=ava["key"])
    assert name in [p["name"] for p in lf.call("/api/v1/projects/", key=ava["key"])]
    lf.call(f"/api/v1/projects/{made['id']}", method="DELETE", key=ava["key"])
    assert name not in [p["name"] for p in lf.call("/api/v1/projects/", key=ava["key"])]


def test_simple_chat(ava, sid):
    assert "paris" in lf.run("starter-simple-chat", "What is the capital of France?", sid, key=ava["key"]).lower()


@pytest.mark.parametrize(("question", "answer"), [("What is 1234*77?", "95018"), ("What is 144/12?", "12")])
def test_tool_agent_calculates(ava, sid, question, answer):
    assert answer in lf.run("starter-tool-agent", question, sid, key=ava["key"]).replace(",", "")


def test_tool_agent_knows_the_date(ava, sid):
    from datetime import datetime, timezone

    assert str(datetime.now(timezone.utc).year) in lf.run("starter-tool-agent", "What is today's date, including the year?", sid, key=ava["key"])


@pytest.fixture
def document(ava, tmp_path):
    file = tmp_path / f"policy-{uuid.uuid4().hex[:6]}.txt"
    file.write_text("Refund policy.\nCustomers can return items within 45 days.\nThe support desk is in Lisbon.\n")
    path = lf.upload(file, key=ava["key"])
    yield file.stem, {"File-doc1": {"path": [path]}}
    for f in lf.call("/api/v2/files/", key=ava["key"]):
        if f["path"] == path:
            lf.call(f"/api/v2/files/{f['id']}", method="DELETE", key=ava["key"])


def test_document_answers_show_their_source(ava, sid, document):
    name, tweaks = document
    reply = lf.run("starter-document-qa", "How many days do customers have to return items?", sid, tweaks, ava["key"])
    assert "45" in reply.split("Sources:")[0] and name in reply.split("Sources:")[1]


def test_document_does_not_invent_answers(ava, sid, document):
    reply = lf.run("starter-document-qa", "What is the CEO's name?", sid, document[1], ava["key"]).split("Sources:")[0].lower()
    assert any(w in reply for w in ("don't know", "do not know", "not ", "no information"))


def test_langgraph_agent_component(ava, sid):
    assert "225" in lf.run("example-langgraph-agent", "What is 15*15?", sid, key=ava["key"])


def test_openai_compatible_endpoint(ava):
    r = lf.call("/api/v1/responses", {"model": "starter-simple-chat", "input": "Reply with the word hello", "stream": False}, key=ava["key"])
    assert r["status"] == "completed" and "hello" in json.dumps(r["output"]).lower()


def test_streaming_run(ava):
    body = json.dumps({"input_value": "Say hello", "input_type": "chat", "output_type": "chat"}).encode()
    req = urllib.request.Request(lf.BASE + "/api/v1/run/starter-simple-chat?stream=true", body, {"x-api-key": ava["key"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        events = [json.loads(line)["event"] for line in r if line.strip()]
    assert events[-1] == "end" and len(events) > 1


def test_messages_are_saved_and_private(ava, ben, sid):
    lf.run("starter-simple-chat", "Remember the word tangerine", sid, key=ava["key"])
    saved = lf.call(f"/api/v1/monitor/messages?session_id={sid}", key=ava["key"])
    assert {m["sender"] for m in saved} == {"User", "Machine"} and "tangerine" in saved[0]["text"] + saved[-1]["text"]
    assert lf.call(f"/api/v1/monitor/messages?session_id={sid}", key=ben["key"]) == []


def test_unknown_flow_is_a_clear_error(ava):
    with pytest.raises(RuntimeError, match="404"):
        lf.run("no-such-flow", "hi", key=ava["key"])


def test_code_check_catches_syntax_errors_and_is_admin_only(ava):
    broken = {"code": "def x(:\n pass"}
    assert lf.call("/api/v1/validate/code", broken)["function"]["errors"]
    with pytest.raises(RuntimeError, match="403"):
        lf.call("/api/v1/validate/code", broken, key=ava["key"])


@pytest.mark.parametrize("filename", ["local_chat_model.py", "local_vector_search.py", "langgraph_agent.py"])
def test_custom_components_load(ava, filename):
    code = (lf.ROOT / "infra/langflow/components/workspace" / filename).read_text()
    assert lf.call("/api/v1/custom_component", {"code": code}, key=ava["key"])["data"]["outputs"]
