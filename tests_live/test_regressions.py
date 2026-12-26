"""Problems already fixed once, plus what Langfuse must show for every run."""
import json
import time

import fuse
import lf
import pytest


def test_replies_stay_short_and_fast(ava, sid):
    """Hidden thinking once cost 571 tokens and 23 seconds for this question."""
    start = time.time()
    lf.run("starter-simple-chat", "Name three primary colours.", sid, key=ava["key"])
    assert time.time() - start < 20
    llm = [r for r in fuse.session("langflow", sid, lambda rows: any(r["type"] == "GENERATION" for r in rows)) if r["type"] == "GENERATION"]
    assert llm and llm[0]["usageDetails"]["output"] < 150


def test_long_answers_stop_at_the_limit(ava, sid):
    lf.run("starter-simple-chat", "Write a 3000 word story.", sid, {"Model-chat1": {"max_tokens": 40}}, ava["key"])
    llm = [r for r in fuse.session("langflow", sid, lambda rows: any(r["type"] == "GENERATION" for r in rows)) if r["type"] == "GENERATION"]
    assert llm[0]["usageDetails"]["output"] <= 40


def test_secret_key_can_encrypt():
    """Langflow once rejected its secret key, which broke saving credentials."""
    made = lf.call("/api/v1/variables/", {"name": "regression_probe", "value": "x", "type": "Credential", "default_fields": []})
    lf.call(f"/api/v1/variables/{made['id']}", method="DELETE")


def test_exported_flows_match_langflow_and_hold_no_keys():
    from flows import scrub

    for name, flow in lf.flows().items():
        file = lf.ROOT / "flows" / f"{name}.json"
        assert file.exists(), f"{name} is not exported; run make flow-export"
        assert json.loads(file.read_text())["data"] == scrub(flow)["data"], f"{name} changed; run make flow-export"
    secrets = [v for k, v in lf.env().items() if len(v) >= 16 and any(w in k for w in ("KEY", "PASSWORD", "SECRET", "SALT"))]
    text = "".join(p.read_text() for p in (lf.ROOT / "flows").glob("*.json"))
    assert not [s for s in secrets if s in text]


def test_trace_shows_user_steps_tokens_and_tools(ava, sid):
    lf.run("starter-tool-agent", "What is 21*2?", sid, key=ava["key"])
    rows = fuse.session("langflow", sid, lambda rows: {"GENERATION", "TOOL"} <= {r["type"] for r in rows} and any("Tool agent" in r["name"] for r in rows))
    assert {"GENERATION", "TOOL"} <= {r["type"] for r in rows}
    assert {r["userId"] for r in rows} == {ava["id"]}
    assert any((r.get("usageDetails") or {}).get("total") for r in rows)
    assert any(r["name"] == "Chat Output" for r in rows)


def test_failed_run_is_visible_as_an_error(ava, sid):
    with pytest.raises(RuntimeError):
        lf.run("starter-simple-chat", "hi", sid, {"Model-chat1": {"model_name": "no-such-model"}}, ava["key"])
    rows = fuse.session("langflow", sid, lambda rows: any(r["level"] == "ERROR" for r in rows))
    assert any(r["level"] == "ERROR" for r in rows)
    from usage_report import rows as report

    assert next(r for r in report("langflow") if r["user"] == "test_ava")["failed"] >= 1


def test_projects_do_not_share_traces(ava, sid):
    lf.run("starter-simple-chat", "hi", sid, key=ava["key"])
    assert fuse.session("langflow", sid) and not fuse.session("langgraph", sid, wait=0)


def test_usage_report_lists_every_user(users):
    from usage_report import rows

    report = {r["user"]: r for r in rows("langflow")}
    assert set(users) <= set(report)
    assert all(report[n]["runs"] and report[n]["tokens"] for n in users)
