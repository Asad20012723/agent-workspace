"""Create .env from .env.example with random secrets. Never overwrites or prints values."""
import os, re, secrets
from pathlib import Path

root = Path(__file__).resolve().parent.parent
target = root / ".env"
if target.exists():
    raise SystemExit(".env already exists; left unchanged")
values, out = {}, []
for line in (root / ".env.example").read_text().splitlines():
    if line and not line.startswith("#"):
        key, val = line.split("=", 1)
        val = re.sub(r"<hex(\d+)>", lambda m: secrets.token_hex(int(m[1])), val)
        val = re.sub(r"<same:(\w+)>", lambda m: values[m[1]], val)
        values[key] = val
        line = f"{key}={val}"
    out.append(line)
fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "w") as f:
    f.write("\n".join(out) + "\n")
print(f"Created .env with {len(values)} settings")
