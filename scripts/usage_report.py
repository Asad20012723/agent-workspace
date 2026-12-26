"""Usage per user from Langfuse, with Langflow IDs shown as names: python3 scripts/usage_report.py [days]"""
import sys

import fuse

ROOT = {"column": "isRootObservation", "operator": "=", "value": True, "type": "boolean"}
LLM = {"column": "type", "operator": "=", "value": "GENERATION", "type": "string"}
ERROR = {"column": "level", "operator": "=", "value": "ERROR", "type": "string"}


def rows(project, days=30):
    who = "sessionId" if project == "hermes" else "userId"  # Hermes has one user, so split by conversation
    by = lambda metrics, *filters: {r[who]: r for r in fuse.metrics(project, metrics, [who], filters, days)}  # Langfuse flags failed steps, not whole runs
    num = lambda row, field: float((row or {}).get(field) or 0)
    runs = by([("count", "count"), ("latency", "avg")], ROOT)
    llm = by([("totalTokens", "sum"), ("inputTokens", "sum"), ("outputTokens", "sum"), ("count", "count")], LLM)
    errors = by([("count", "count")], LLM, ERROR)
    people = fuse.names()
    table = [{
        "user": people.get(u, u or "(none)"), "runs": int(num(runs.get(u), "count_count")), "llm_calls": int(num(llm.get(u), "count_count")),
        "input": int(num(llm.get(u), "sum_inputTokens")), "output": int(num(llm.get(u), "sum_outputTokens")), "tokens": int(num(llm.get(u), "sum_totalTokens")),
        "avg_s": round(num(runs.get(u), "avg_latency") / 1000, 1), "failed": int(num(errors.get(u), "count_count")),
    } for u in {**runs, **llm}]
    merged = {}  # one person can appear by name (chat) and by Langflow ID (flows)
    for r in table:
        m = merged.setdefault(r["user"], {**r, "runs": 0, "avg_s": 0, **dict.fromkeys(("llm_calls", "input", "output", "tokens", "failed"), 0)})
        total = m["runs"] + r["runs"]
        m["avg_s"] = round((m["avg_s"] * m["runs"] + r["avg_s"] * r["runs"]) / total, 1) if total else 0
        for k in ("runs", "llm_calls", "input", "output", "tokens", "failed"):
            m[k] += r[k]
    table = list(merged.values())
    return sorted(table, key=lambda r: -r["tokens"])


if __name__ == "__main__":
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    for project in fuse.KEYS:
        print(f"\n{project}, last {days} days")
        print(f"{'conversation' if project == 'hermes' else 'user':28}{'runs':>6}{'LLM calls':>11}{'input':>9}{'output':>9}{'tokens':>9}{'avg sec':>9}{'failed LLM':>12}")
        for r in rows(project, days):
            print(f"{r['user'][:27]:28}{r['runs']:>6}{r['llm_calls']:>11}{r['input']:>9}{r['output']:>9}{r['tokens']:>9}{r['avg_s']:>9}{r['failed']:>12}")
        if project == "hermes":
            tools = fuse.metrics(project, [("count", "count")], ["name"], [{"column": "type", "operator": "=", "value": "TOOL", "type": "string"}], days)
            print("tools: " + (", ".join(f"{t['name'].removeprefix('Tool: ')} {t['count_count']}" for t in tools) or "none"))
