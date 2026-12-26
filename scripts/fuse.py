"""Small standard-library client for the local Langfuse API."""
import base64
import json
import time
import urllib.error
import urllib.parse
import urllib.request

import lf
from test_users import load

BASE = "http://127.0.0.1:3100"
KEYS = {
    "langflow": ("LANGFLOW_LANGFUSE_PUBLIC_KEY", "LANGFLOW_LANGFUSE_SECRET_KEY"),
    "langgraph": ("LANGFUSE_INIT_PROJECT_PUBLIC_KEY", "LANGFUSE_INIT_PROJECT_SECRET_KEY"),
    "hermes": ("HERMES_LANGFUSE_PUBLIC_KEY", "HERMES_LANGFUSE_SECRET_KEY"),
}


def call(project, path, body=None, method=None, **query):
    env = lf.env()
    token = base64.b64encode(":".join(env[k] for k in KEYS[project]).encode()).decode()
    url = BASE + path + ("?" + urllib.parse.urlencode(query) if query else "")
    req = urllib.request.Request(url, json.dumps(body).encode() if body is not None else None, {"Authorization": f"Basic {token}", "Content-Type": "application/json"}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            text = r.read()
            return json.loads(text) if text else None
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Langfuse {path} -> {e.code}: {e.read().decode()[:600]}") from None


def metrics(project, metrics, dimensions=(), filters=(), days=30):
    """Totals over the last days, largest first. metrics: list of (measure, aggregation)."""
    now = time.time()
    stamp = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    query = {
        "view": "observations", "metrics": [{"measure": m, "aggregation": a} for m, a in metrics],
        "dimensions": [{"field": d} for d in dimensions], "filters": list(filters),
        "fromTimestamp": stamp(now - days * 86400), "toTimestamp": stamp(now + 60), "config": {"row_limit": 200},
    }
    if dimensions:
        query["orderBy"] = [{"field": f"{metrics[0][1]}_{metrics[0][0]}", "direction": "desc"}]
    return call(project, "/api/public/v2/metrics", query=json.dumps(query))["data"]


def session(project, session_id, ready=lambda rows: rows, wait=30):
    """Every step recorded for a session, waiting for ingestion."""
    end = time.time() + wait
    while True:
        rows = call(project, "/api/public/v2/observations", limit=100, fields="core,basic,usage,io,trace_context", filter=json.dumps([{"column": "sessionId", "operator": "=", "type": "string", "value": session_id}]))["data"]
        if ready(rows) or time.time() > end:
            return rows
        time.sleep(2)


def names():
    """Langflow user IDs mapped to readable names."""
    people = {u["id"]: u["username"] for u in lf.call("/api/v1/users/?skip=0&limit=200")["users"]}
    return {**people, **{me["id"]: name for name, me in load().items()}}
