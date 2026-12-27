"""Run the sample agent on 50 questions with deterministic scores. Exits with an error when quality is below the minimum.

    uv run python evals/run.py           # save the run and its scores to Langfuse
    uv run python evals/run.py --local   # only the model is needed, so Docker can stay off
"""
import argparse
import os
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
args.add_argument("--local", action="store_true", help="don't use Langfuse")
args.add_argument("--save", type=Path, help="also write every answer to this CSV file")
args = args.parse_args()
if args.local:
    os.environ["LANGFUSE_INIT_PROJECT_PUBLIC_KEY"] = ""  # overrides .env, so nothing is traced
    os.environ["LANGFUSE_INIT_PROJECT_SECRET_KEY"] = ""

from cases import CASES  # noqa: E402
from scoring import answered, problems  # noqa: E402

from agents.sample import tools  # noqa: E402
from agents.sample.graph import MAX_STEPS, graph  # noqa: E402
from workspace.config import ROOT  # noqa: E402
from workspace.models import ModelNotConfigured, chat_model  # noqa: E402
from workspace.tracing import client, langfuse_up, run_agent  # noqa: E402

DATASET = "sample-agent-v2"


def score(output, expected):
    done = output["steps"] <= MAX_STEPS and "I stopped after" not in output["reply"]
    return {
        "correct_answer": float(answered(output["reply"], expected["answer"], expected["forbid"])),
        "correct_tool": float(set(output["tools"]) == set(expected["tools"])),
        "within_step_limit": float(done),
    }


def ask(question, number):
    return run_agent(graph, question, session_id=f"eval-{number}", user_id="eval", tags=["eval"]).model_dump()


def expected(case):
    return {"answer": case.answer, "tools": sorted(case.tools), "group": case.group, "forbid": case.forbid}


def run_local():
    for i, case in enumerate(CASES, 1):
        try:
            output = ask(case.question, i)
        except Exception as e:
            print(f"example {i} failed to run: {type(e).__name__}: {e}")
            continue
        yield case.group, case.question, output, score(output, expected(case))


def run_langfuse():
    from langfuse import Evaluation

    lf = client()
    lf.create_dataset(name=DATASET, description="Arithmetic, lookup, multi-step, unanswerable and wrong-tool questions")
    for i, case in enumerate(CASES, 1):  # fixed ids: re-runs update, never duplicate
        lf.create_dataset_item(dataset_name=DATASET, id=f"{DATASET}-{i:02}", input={"question": case.question}, expected_output=expected(case))

    def evaluate(*, output, expected_output, **_):
        return [Evaluation(name=n, value=v, comment=", ".join(output["tools"]) or "no tools") for n, v in score(output, expected_output).items()]

    result = lf.get_dataset(DATASET).run_experiment(
        name="sample-agent", run_name=f"sample-agent {datetime.now():%Y-%m-%d %H:%M:%S}",
        task=lambda *, item, **_: ask(item.input["question"], item.id), evaluators=[evaluate], max_concurrency=1,
    )
    lf.flush()
    for r in result.item_results:
        yield r.item.expected_output["group"], r.item.input["question"], r.output, {e.name: e.value for e in r.evaluations}


def main():
    if not args.local and not langfuse_up():
        sys.exit("Langfuse is not running. Start it with: make up, or run: make eval-local")
    try:
        chat_model()
    except ModelNotConfigured as e:
        sys.exit(str(e))
    rows = []
    with tempfile.TemporaryDirectory() as folder:
        for source in (ROOT / "docs", ROOT / "evals/docs"):
            shutil.copytree(source, folder, dirs_exist_ok=True)
        tools.DOCS = Path(folder)
        for group, question, output, scores in run_local() if args.local else run_langfuse():
            rows.append((group, question, output, scores))
            marks = " ".join("ok  " if v else "MISS" for v in scores.values())
            print(f"{marks} {group:13}{question}" + ("" if all(scores.values()) else f"\n     -> {output['tools']} {output['reply'][:200]!r}"), flush=True)
    if args.save:
        import csv

        with args.save.open("w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["group", "question", "tools", "steps", "correct_answer", "correct_tool", "within_step_limit", "reply"])
            w.writerows([g, q, " ".join(o["tools"]), o["steps"], *(int(v) for v in s.values()), o["reply"]] for g, q, o, s in rows)

    print(f"\n{'':15}{'answer':>8}{'tool':>8}{'steps':>8}")
    for group in [*dict.fromkeys(c.group for c in CASES), "all"]:
        mine = [s for g, _, _, s in rows if group in (g, "all")]
        size = sum(group in (c.group, "all") for c in CASES)
        print(f"{group:15}" + "".join(f"{f'{sum(s[n] for s in mine):.0f}/{size}':>8}" for n in ("correct_answer", "correct_tool", "within_step_limit")))
    if found := problems([(g, s) for g, _, _, s in rows], len(CASES)):
        sys.exit("\nFAILED\n- " + "\n- ".join(found))
    print("\nPASSED")


if __name__ == "__main__":
    main()
