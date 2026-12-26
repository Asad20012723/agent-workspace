"""Call Langflow flows from Python.

python3 examples/call_langflow.py starter-simple-chat "What is a heron?"
python3 examples/call_langflow.py starter-document-qa "What is the mascot's name?" docs/workspace.md
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import lf  # noqa: E402

if len(sys.argv) < 3:
    raise SystemExit(__doc__)
flow, question, *files = sys.argv[1:]
tweaks = {"File-doc1": {"path": [lf.upload(f) for f in files]}} if files else None
print(lf.run(flow, question, session_id="python-example", tweaks=tweaks))
