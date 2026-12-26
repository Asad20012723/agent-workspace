"""Send realistic, uneven traffic from the test accounts through Langflow and the LangGraph chat.

python3 scripts/simulate_usage.py [first] [last]     # account positions, default 1 to 10
"""
import json
import sys
import time
import urllib.request

import lf
from test_users import load

CHAT = ["In one sentence, what is a heron?", "Name three primary colours.", "Give one tip for writing clear emails.", "What does CPU stand for?", "Suggest a name for a blue bird."]
MATH = ["What is 48*12?", "What is 1001/7?", "What is 19*23?"]
LOAD = [6, 5, 4, 3, 3, 2, 2, 1, 1, 1]  # chat runs per user: a few heavy users, several light ones


def agent_chat(user, message):
    body = json.dumps({"message": message, "user_id": user, "session_id": f"{user}-agent", "tags": ["simulated"]}).encode()
    req = urllib.request.Request("http://127.0.0.1:8100/chat", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=170) as r:
        return json.load(r)


def main():
    start, runs, failed = time.time(), 0, 0
    first, last = (int(a) for a in (sys.argv[1:] + ["1", "10"][len(sys.argv) - 1:]))
    for i, (name, me) in list(enumerate(load().items()))[first - 1:last]:
        jobs = [lambda q=CHAT[n % len(CHAT)], n=n: lf.run("starter-simple-chat", q, f"{name}-day{n // 3 + 1}", key=me["key"]) for n in range(LOAD[i])]
        if i % 3 == 0:
            jobs.append(lambda: lf.run("starter-tool-agent", MATH[i % 3], f"{name}-tools", key=me["key"]))
        if i % 2 == 0:
            jobs.append(lambda: agent_chat(name, MATH[(i // 2) % 3]))
        for job in jobs:
            runs += 1
            try:
                job()
            except Exception as e:
                failed += 1
                print(name, "failed:", str(e)[:300])
        print(f"{name}: {len(jobs)} runs", flush=True)
    print(f"{runs} runs, {failed} failed, {time.time() - start:.0f} s")


if __name__ == "__main__":
    main()
