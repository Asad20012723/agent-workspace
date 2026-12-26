"""Create or refresh the usage dashboards: python3 scripts/dashboards.py [project ...]

Langflow and LangGraph are broken down by user, Hermes by tool and conversation.

Uses Langfuse's dashboard API, which is still marked unstable: re-check it when upgrading.
"""
import sys

import fuse
from test_users import load

NAME = "Usage by user"
MARK = "auto"  # descriptions starting with this were made here and are replaced on refresh
API = "/api/public/unstable"
is_ = lambda column, value: {"column": column, "operator": "=", "value": value, "type": "string"}
ROOT = {"column": "isRootObservation", "operator": "=", "value": True, "type": "boolean"}
LLM = is_("type", "GENERATION")
TOOL = is_("type", "TOOL")


def widget(project, name, chart, metrics, dimensions=(), filters=(), config=None, note=""):
    body = {"name": name, "description": f"{MARK} {note}".strip(), "view": "observations", "chartType": chart, "metrics": [{"measure": m, "agg": a} for m, a in metrics],
            "dimensions": [{"field": d} for d in dimensions], "filters": list(filters)}
    if config:
        body["chartConfig"] = {"type": chart, **config}
    return fuse.call(project, f"{API}/dashboard-widgets", body)["id"]


def clear(project):
    """Remove only what this script made earlier."""
    for kind in ("dashboards", "dashboard-widgets"):
        for _ in range(20):
            mine = [x for x in fuse.call(project, f"{API}/{kind}", limit=100)["data"] if (x.get("description") or "").startswith(MARK)]
            if not mine:
                break
            for x in mine:
                fuse.call(project, f"{API}/{kind}/{x['id']}", method="DELETE")


def build(project):
    clear(project)
    top = {"row_limit": 20}
    hermes = project == "hermes"
    split, by = ("conversation", "sessionId") if hermes else ("user", "userId")
    tiles = [  # (widget id, width, height)
        (widget(project, "Total runs", "NUMBER", [("count", "count")], filters=[ROOT]), 3, 6),
        (widget(project, "LLM calls", "NUMBER", [("count", "count")], filters=[LLM]), 3, 6),
        (widget(project, "Total tokens", "NUMBER", [("totalTokens", "sum")], filters=[LLM]), 3, 6),
        (widget(project, "Failed steps", "NUMBER", [("count", "count")], filters=[is_("level", "ERROR")]), 3, 6),
        (widget(project, f"Tokens by {split}", "HORIZONTAL_BAR", [("totalTokens", "sum")], [by], [LLM], top), 6, 6),
        (widget(project, "Tool calls", "HORIZONTAL_BAR", [("count", "count")], ["name"], [TOOL], top) if hermes
         else widget(project, "Runs by user", "HORIZONTAL_BAR", [("count", "count")], ["userId"], [ROOT], top), 6, 6),
        (widget(project, "Tokens over time", "BAR_TIME_SERIES", [("totalTokens", "sum")], filters=[LLM]), 6, 6),
        (widget(project, "Runs by source", "HORIZONTAL_BAR", [("count", "count")], ["tags"], [ROOT], top) if hermes
         else widget(project, "Runs by flow or agent", "HORIZONTAL_BAR", [("count", "count")], ["traceName"], [ROOT], top), 6, 6),
        (widget(project, "Slowest steps (p95)", "HORIZONTAL_BAR", [("latency", "p95")], ["name"], config=top), 12, 6),
        (widget(project, "Failed steps by name", "HORIZONTAL_BAR", [("count", "count")], ["name"], [is_("level", "ERROR")], top), 6, 6),
        (widget(project, "Tokens by model", "HORIZONTAL_BAR", [("totalTokens", "sum")], ["providedModelName"], [LLM], top), 6, 6),
    ]
    if hermes:
        tiles.append((widget(project, "New input tokens per LLM call", "BAR_TIME_SERIES", [("inputTokens", "avg")], filters=[LLM]), 12, 6))
    for name, me in ({} if hermes else load()).items():
        user_id = me["id"] if project == "langflow" else name
        # named tiles, because Langflow records user IDs rather than names
        tiles.append((widget(project, f"{name}: tokens", "NUMBER", [("totalTokens", "sum")], filters=[LLM, is_("userId", user_id)], note=f"ID {user_id[:13]}"), 3, 6))
    placed, x, y, row = [], 0, 0, 0
    for i, (wid, w, h) in enumerate(tiles):
        if x + w > 12:
            x, y, row = 0, y + row, 0
        placed.append({"type": "widget", "id": f"tile-{i}", "widgetId": wid, "x": x, "y": y, "width": w, "height": h})
        x, row = x + w, max(row, h)
    d = fuse.call(project, f"{API}/dashboards", {"name": "Hermes activity" if hermes else NAME, "description": f"{MARK} {'What Hermes does' if hermes else 'Who uses what'}, and how much.", "definition": {"widgets": placed}})
    print(f"{project}: {len(tiles)} charts, http://localhost:3100/project/{project}/dashboards/{d['id']}")


if __name__ == "__main__":
    for p in sys.argv[1:] or fuse.KEYS:
        build(p)
