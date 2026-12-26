"""Why does Hermes use so many tokens? python3 scripts/hermes_tokens.py [number of calls]

Reads recent model calls from Langfuse and the fixed prompt size from Hermes. Sends no messages and shows no conversation text.
"""
import json
import subprocess
import sys

import fuse

limit = int(sys.argv[1]) if len(sys.argv) > 1 else 15
only_llm = json.dumps([{"column": "type", "operator": "=", "type": "string", "value": "GENERATION"}])
calls = fuse.call("hermes", "/api/public/v2/observations", limit=limit, fields="core,basic,usage,metadata", filter=only_llm)["data"]

print(f"{'UTC time':10}{'conversation':16}{'step':12}{'prompt':>8}{'reused':>8}{'new':>8}{'reply':>7}{'seconds':>9}")
for c in sorted(calls, key=lambda c: c["startTime"]):
    use = c.get("usageDetails") or {}
    new, reused = use.get("input", 0), use.get("cache_read_input_tokens", 0)
    seconds = float((c.get("metadata") or {}).get("api_duration_s") or 0)
    status = "  failed" if c.get("level") == "ERROR" else "  prompt re-read" if new > 4000 else ""
    print(f"{c['startTime'][11:19]:10}{(c.get('sessionId') or '')[:14]:16}{c['name']:12}{new + reused:>8}{reused:>8}{new:>8}{use.get('output', 0):>7}{seconds:>9.1f}{status}")

try:
    raw = subprocess.run(["hermes", "prompt-size", "--json"], capture_output=True, text=True, timeout=60, check=True).stdout
    size = json.loads(raw[raw.index("{"):])
except (OSError, ValueError, subprocess.SubprocessError) as e:
    sys.exit(f"\nCould not read the prompt size from Hermes: {type(e).__name__}")
tools, system = size["tools"], size["system_prompt"]["bytes"]
print(f"\nSent with every message: {tools['count']} tool definitions {tools['json_bytes']:,} bytes ({tools['json_bytes'] / (tools['json_bytes'] + system):.0%}), instructions {system:,} bytes")
