"""Small standard-library client for the local Langflow API."""
import json
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:7870"


def env():
    lines = (ROOT / ".env").read_text().splitlines()
    return dict(l.split("=", 1) for l in lines if l and not l.startswith("#"))


def call(path, body=None, method=None, raw=None, content_type="application/json", timeout=180, key=None, token=None):
    """Call Langflow as the admin, or as another user when key or token is given."""
    headers = {"Content-Type": content_type}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    else:
        headers["x-api-key"] = key or env()["LANGFLOW_API_KEY"]
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(BASE + path, data, headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            text = r.read()
            return json.loads(text) if text else None
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method or 'request'} {path} -> {e.code}: {e.read().decode()[:600]}") from None


def upload(path, key=None):
    path, boundary = Path(path), uuid.uuid4().hex
    head = f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{path.name}"\r\nContent-Type: application/octet-stream\r\n\r\n'
    raw = head.encode() + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    return call("/api/v2/files/", raw=raw, content_type=f"multipart/form-data; boundary={boundary}", key=key)["path"]


def run(endpoint, message, session_id=None, tweaks=None, key=None):
    body = {"input_value": message, "input_type": "chat", "output_type": "chat", "tweaks": tweaks or {}}
    if session_id:
        body["session_id"] = session_id
    result = call(f"/api/v1/run/{endpoint}?stream=false", body, key=key)
    return result["outputs"][0]["outputs"][0]["results"]["message"]["text"]


def login(username, password):
    form = urllib.parse.urlencode({"username": username, "password": password}).encode()
    return call("/api/v1/login", raw=form, content_type="application/x-www-form-urlencoded", key="none")["access_token"]


def flows(key=None):
    return {f["endpoint_name"]: f for f in call("/api/v1/flows/?get_all=true&header_flows=false", key=key) if f.get("endpoint_name")}


def save(flow, key=None):
    """Create the flow, or update the one with the same endpoint name."""
    old = flows(key).get(flow["endpoint_name"])
    body = {k: flow.get(k) for k in ("name", "description", "data", "endpoint_name")}
    if old:
        call(f"/api/v1/flows/{old['id']}", body, "PATCH", key=key)
        return "updated"
    call("/api/v1/flows/", body, "POST", key=key)
    return "created"
