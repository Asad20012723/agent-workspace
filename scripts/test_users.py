"""Create or remove 10 Langflow test accounts, each with its own API key and flows.

python3 scripts/test_users.py create|remove
Logins are saved in .test-users.json (gitignored, readable only by you).
"""
import json
import os
import secrets
import sys
import time

import lf

FILE = lf.ROOT / ".test-users.json"
NAMES = ["ava", "ben", "chloe", "dev", "elena", "farid", "grace", "hugo", "isla", "jonas"]


def load():
    return json.loads(FILE.read_text()) if FILE.exists() else {}


def store(users):
    fd = os.open(FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(users, f, indent=1)


def login(name, password):
    """Log in, waiting when Langflow's login rate limit asks us to."""
    for _ in range(3):
        try:
            return lf.login(name, password)
        except RuntimeError as e:
            if "429" not in str(e):
                raise
            print("login limit reached, waiting a minute", flush=True)
            time.sleep(62)
    raise SystemExit("Langflow is still limiting logins; try again later")


def create():
    users = load()
    existing = {u["username"] for u in lf.call("/api/v1/users/?skip=0&limit=200")["users"]}
    for name in (f"test_{n}" for n in NAMES):
        if name not in users:
            if name in existing:
                raise SystemExit(f"{name} exists but isn't in {FILE.name}; delete it in Langflow first")
            password = secrets.token_urlsafe(18)
            user = lf.call("/api/v1/users/", {"username": name, "password": password})
            users[name] = {"id": user["id"], "password": password}
            store(users)
        me = users[name]
        if "key" not in me:
            lf.call(f"/api/v1/users/{me['id']}", {"is_active": True}, "PATCH")
            me["key"] = lf.call("/api/v1/api_key/", {"name": "test"}, token=login(name, me["password"]))["api_key"]
            store(users)
        for path in sorted((lf.ROOT / "flows").glob("*.json")):
            lf.save(json.loads(path.read_text()), key=me["key"])
        print("ready", name)


def remove():
    users = load()
    for name, me in list(users.items()):
        lf.call(f"/api/v1/users/{me['id']}", method="DELETE")
        del users[name]
        store(users)
        print("removed", name)
    FILE.unlink(missing_ok=True)


if __name__ == "__main__":
    actions = {"create": create, "remove": remove}
    if len(sys.argv) != 2 or sys.argv[1] not in actions:
        raise SystemExit(__doc__)
    actions[sys.argv[1]]()
