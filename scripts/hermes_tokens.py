"""Why does Hermes use so many tokens? python3 scripts/hermes_tokens.py [number of calls]

Reads recent model calls from Langfuse and the fixed prompt size from Hermes. Sends no messages and shows no conversation text.
"""
import json
import subprocess
import sys

REREAD = 4000  # new tokens; smaller amounts are normal follow-ups


def tokens(call):
    """New and reused prompt tokens."""
    use = call.get("usageDetails") or {}
    return use.get("input", 0), use.get("cache_read_input_tokens", 0)


def label(calls):
    """Calls in time order, each with its status.

    A prompt is "re-read" only when an earlier call in the same conversation already sent one and less than half of it
    was reused. The first call shown for a conversation is never flagged: there is nothing to compare it with.
    """
    largest, rows = {}, []
    for c in sorted(calls, key=lambda c: c["startTime"]):
        new, reused = tokens(c)
        chat = c.get("sessionId")
        before = largest.get(chat, 0) if chat else 0
        if c.get("level") == "ERROR":
            status = "failed"
        elif before and new > REREAD and reused < min(before, new + reused) / 2:
            status = "prompt re-read"
        else:
            status = ""
        largest[chat] = max(before, new + reused)
        rows.append((c, status))
    return rows


def main():
    import fuse

    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 15
    only_llm = json.dumps([{"column": "type", "operator": "=", "type": "string", "value": "GENERATION"}])
    # Read more calls than are shown, so the start of each conversation is usually known.
    calls = fuse.call("hermes", "/api/public/v2/observations", limit=max(limit, 100), fields="core,basic,usage,metadata", filter=only_llm)["data"]
    print(f"{'UTC time':10}{'conversation':16}{'step':12}{'prompt':>8}{'reused':>8}{'new':>8}{'reply':>7}{'seconds':>9}")
    for c, status in label(calls)[-limit:]:
        new, reused = tokens(c)
        seconds = float((c.get("metadata") or {}).get("api_duration_s") or 0)
        reply = (c.get("usageDetails") or {}).get("output", 0)
        print(f"{c['startTime'][11:19]:10}{(c.get('sessionId') or '')[:14]:16}{c['name']:12}{new + reused:>8}{reused:>8}{new:>8}{reply:>7}{seconds:>9.1f}  {status}".rstrip())

    try:
        raw = subprocess.run(["hermes", "prompt-size", "--json"], capture_output=True, text=True, timeout=60, check=True).stdout
        size = json.loads(raw[raw.index("{"):])
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        sys.exit(f"\nCould not read the prompt size from Hermes: {type(e).__name__}")
    tools, system = size["tools"], size["system_prompt"]["bytes"]
    print(f"\nSent with every message: {tools['count']} tool definitions {tools['json_bytes']:,} bytes ({tools['json_bytes'] / (tools['json_bytes'] + system):.0%}), instructions {system:,} bytes")


if __name__ == "__main__":
    main()
