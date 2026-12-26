"""Create a Langflow API key for the local scripts and save it in .env (never printed)."""
import json
import urllib.parse
import urllib.request
from pathlib import Path

ENV = Path(__file__).resolve().parent.parent / ".env"
BASE = "http://127.0.0.1:7870/api/v1"


def main():
    env = dict(l.split("=", 1) for l in ENV.read_text().splitlines() if l and not l.startswith("#"))
    if env.get("LANGFLOW_API_KEY"):
        req = urllib.request.Request(f"{BASE}/flows/?header_flows=true", headers={"x-api-key": env["LANGFLOW_API_KEY"]})
        try:
            urllib.request.urlopen(req, timeout=20)
            print("LANGFLOW_API_KEY already works")
            return
        except urllib.error.HTTPError:
            raise SystemExit("LANGFLOW_API_KEY in .env was rejected; remove that line and re-run")
    form = urllib.parse.urlencode({"username": env["LANGFLOW_SUPERUSER"], "password": env["LANGFLOW_SUPERUSER_PASSWORD"]})
    token = json.load(urllib.request.urlopen(f"{BASE}/login", form.encode(), timeout=20))["access_token"]
    req = urllib.request.Request(f"{BASE}/api_key/", json.dumps({"name": "agent-workspace"}).encode(),
                                 {"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    key = json.load(urllib.request.urlopen(req, timeout=20))["api_key"]
    with ENV.open("a") as f:
        f.write(f"LANGFLOW_API_KEY={key}\n")
    print("Saved LANGFLOW_API_KEY to .env")


if __name__ == "__main__":
    main()
