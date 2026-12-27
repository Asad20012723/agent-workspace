from collections import Counter

import pytest

from agents.sample import tools
from cases import CASES
from scoring import answered, problems
from workspace.config import ROOT

GOOD = {"correct_answer": 1, "correct_tool": 1, "within_step_limit": 1}


@pytest.fixture
def corpus(tmp_path, monkeypatch):
    for folder in ("docs", "evals/docs"):
        for path in (ROOT / folder).glob("*.md"):
            (tmp_path / path.name).write_text(path.read_text())
    monkeypatch.setattr(tools, "DOCS", tmp_path)


def test_there_are_enough_different_questions():
    groups = Counter(c.group for c in CASES)
    assert len(CASES) >= 40 and len({c.question for c in CASES}) == len(CASES)
    assert set(groups) == {"arithmetic", "lookup", "multi-step", "unanswerable", "wrong-tool"} and min(groups.values()) >= 8


@pytest.mark.parametrize("case", [c for c in CASES if c.expr], ids=lambda c: c.question[:40])
def test_expected_numbers_are_right(case):
    assert float(tools.calculator.invoke(case.expr)) == pytest.approx(float(case.answer))


@pytest.mark.parametrize("case", [c for c in CASES if c.tools == {"search_docs"} and c.answer], ids=lambda c: c.question[:40])
def test_search_can_find_the_answer(case, corpus):
    assert answered(tools.search_docs.invoke(case.question), case.answer)


def test_scoring_reads_replies_correctly():
    assert answered("It is **95,018**.", "95018") and answered("They pay $31.20", "31.2")
    assert not answered("It is 1950181", "95018") and not answered("It costs $112", "12")
    assert answered("The docs don't mention a chief executive.", "") and answered("I couldn\u2019t find that information.", "")
    assert not answered("The chief executive is Jane Smith.", "") and not answered("It was founded in 1998.", "")


def test_admitting_and_then_inventing_an_answer_is_wrong():
    case = next(c for c in CASES if "password for" in c.question)
    assert answered("The docs don't mention the password.", case.answer, case.forbid)
    assert not answered('The docs don\'t mention it. Try "HeronBooks2024!".', case.answer, case.forbid)


def test_bad_quality_fails_the_run():
    wrong = {**GOOD, "correct_answer": 0}
    assert problems([("lookup", GOOD)] * 10, 10) == []
    assert "correct_answer is 0%" in problems([("lookup", wrong)] * 10, 10)[0]
    assert "only 5 of 10" in problems([("lookup", GOOD)] * 5, 10)[0]


def test_one_weak_group_fails_the_run():
    rows = [("lookup", GOOD)] * 45 + [("unanswerable", {**GOOD, "correct_answer": 0})] * 5
    assert problems(rows, 50) == ["correct_answer for unanswerable is 0%, below the minimum of 60%"]
