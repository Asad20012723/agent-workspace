"""Run the sample agent on a 10-example Langfuse dataset with deterministic scores."""
import re
import sys
from datetime import datetime

from langfuse import Evaluation

from agents.sample.graph import MAX_STEPS, graph
from workspace.models import ModelNotConfigured, chat_model
from workspace.tracing import client, langfuse_up, run_agent

DATASET = "sample-agent-basics"
EXAMPLES = [  # question, text the answer must contain, expected tool
    ("What is 1234 * 77?", "95018", "calculator"),
    ("What is (15 + 27) * 3?", "126", "calculator"),
    ("What is 2 to the power of 16?", "65536", "calculator"),
    ("Divide 1001 by 7.", "143", "calculator"),
    ("What is 5000 - 1234?", "3766", "calculator"),
    ("What is the name of the workspace mascot?", "bluebill", "search_docs"),
    ("According to the docs, which day is recommended for backups?", "friday", "search_docs"),
    ("According to the docs, which tool is the visual builder?", "langflow", "search_docs"),
    ("According to the docs, which tool is for coded agents?", "langgraph", "search_docs"),
    ("According to the docs, where are traces stored?", "langfuse", "search_docs"),
]


def task(*, item, **_):
    return run_agent(graph, item.input["question"], session_id=f"eval-{item.id}", user_id="eval", tags=["eval"]).model_dump()


def correct_answer(*, output, expected_output, **_):
    found = re.sub(r"(?<=\d),(?=\d{3})", "", output["reply"].lower())
    return Evaluation(name="correct_answer", value=float(re.search(rf"(?<!\w){re.escape(expected_output['contains'])}(?!\w)", found) is not None))


def correct_tool(*, output, expected_output, **_):
    return Evaluation(name="correct_tool", value=float(expected_output["tool"] in output["tools"]), comment=", ".join(output["tools"]) or "none")


def within_step_limit(*, output, **_):
    done = output["steps"] <= MAX_STEPS and "I stopped after" not in output["reply"]
    return Evaluation(name="within_step_limit", value=float(done), comment=f"{output['steps']} steps")


def main():
    if not langfuse_up():
        sys.exit("Langfuse is not running. Start it with: make up")
    try:
        chat_model()
    except ModelNotConfigured as e:
        sys.exit(str(e))
    lf = client()
    lf.create_dataset(name=DATASET, description="Arithmetic and docs questions for the sample agent")
    for i, (question, contains, tool) in enumerate(EXAMPLES, 1):  # fixed ids: re-runs update, never duplicate
        lf.create_dataset_item(dataset_name=DATASET, id=f"{DATASET}-{i:02}", input={"question": question}, expected_output={"contains": contains, "tool": tool})
    result = lf.get_dataset(DATASET).run_experiment(
        name="sample-agent", run_name=f"sample-agent {datetime.now():%Y-%m-%d %H:%M:%S}", task=task,
        evaluators=[correct_answer, correct_tool, within_step_limit], max_concurrency=2,
    )
    lf.flush()
    totals = {}
    for r in result.item_results:
        scores = {e.name: e.value for e in r.evaluations}
        print(" ".join(f"{n}={v:.0f}" for n, v in scores.items()), "|", r.item.input["question"])
        for n, v in scores.items():
            totals.setdefault(n, []).append(v)
    print(f"\nCompleted {len(result.item_results)}/{len(EXAMPLES)}")
    for n, v in totals.items():
        print(f"{n}: {sum(v):.0f}/{len(EXAMPLES)}")
    if len(result.item_results) < len(EXAMPLES):
        sys.exit("Some examples failed to run")


if __name__ == "__main__":
    main()
