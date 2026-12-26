"""Create .env from .env.example, or append settings it lacks.

Fills placeholders with random secrets. Never changes existing values or prints any.
"""
import os
import re
import secrets
from pathlib import Path

root = Path(__file__).resolve().parent.parent
target = root / ".env"
old = target.read_text() if target.exists() else ""
values = dict(l.split("=", 1) for l in old.splitlines() if l and not l.startswith("#"))
added = []
for line in (root / ".env.example").read_text().splitlines():
    if not line or line.startswith("#"):
        continue
    key, val = line.split("=", 1)
    if key in values:
        continue
    val = re.sub(r"<hex(\d+)>", lambda m: secrets.token_hex(int(m[1])), val)
    val = val.replace("<urlsafe32>", secrets.token_urlsafe(32))
    val = re.sub(r"<same:(\w+)>", lambda m: values[m[1]], val)
    values[key] = val
    added.append(f"{key}={val}")
if added:
    if old and not old.endswith("\n"):
        added.insert(0, "")
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write("\n".join(added) + "\n")
print(f".env: added {len([a for a in added if a])} settings, kept existing ones")
