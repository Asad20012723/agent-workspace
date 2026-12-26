#!/bin/sh
# Export flows, test, check for secrets, commit and push. Usage: make publish m="What changed"
set -e
cd "$(dirname "$0")/.."
[ -n "$1" ] || { echo 'Describe the change: make publish m="What changed"'; exit 1; }
if curl -sf -o /dev/null -m 5 http://127.0.0.1:7870/health; then
  python3 scripts/flows.py export
else
  echo "Langflow is not running, so its flows were not exported"
fi
uv run pytest -q
git add -A
python3 scripts/check_secrets.py
git diff --cached --quiet && { echo "Nothing new to commit"; git push; exit 0; }
git status --short
git commit -qm "$1"
git push
