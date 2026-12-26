"""Stop if staged changes contain a private file or any secret from .env or the test accounts."""
import subprocess
import sys

import lf
from test_users import load

WORDS = ("KEY", "PASSWORD", "SECRET", "SALT", "AUTH", "DATABASE_URL")
PRIVATE = (".env", ".test-users.json")

secrets = {k: v for k, v in lf.env().items() if len(v) >= 16 and k != "NEXTAUTH_URL" and any(w in k for w in WORDS)}
for name, me in load().items():
    secrets.update({f"{name} {k}": me[k] for k in ("password", "key") if k in me})
git = lambda *a: subprocess.run(["git", *a], cwd=lf.ROOT, capture_output=True, text=True, errors="replace", check=True).stdout
files = git("diff", "--cached", "--name-only").splitlines()
diff = git("diff", "--cached", "--text")
problems = [f"private file: {f}" for f in files if f.split("/")[-1] in PRIVATE or f.startswith("backups/")]
problems += [f"value of {k}" for k, v in secrets.items() if v in diff]
if problems:
    sys.exit("Not safe to commit:\n  " + "\n  ".join(problems))
print(f"No secrets in {len(files)} changed files ({len(secrets)} values checked)")
