import sys

from workspace.config import ROOT

sys.path.insert(0, str(ROOT / "scripts"))
import hermes_tokens  # noqa: E402
import ollama_memory_test as memory  # noqa: E402


def c(second, new, reused, chat="a", level="DEFAULT"):
    return {"startTime": f"2026-12-26T00:00:{second:02}", "sessionId": chat, "level": level, "usageDetails": {"input": new, "cache_read_input_tokens": reused}}


def statuses(*calls):
    return [status for _, status in hermes_tokens.label(calls)]


def test_reported_normal_calls_are_not_flagged():
    assert statuses(c(1, 12016, 0), c(2, 19, 12012), c(3, 5206, 0, "b"), c(4, 19, 5202, "b")) == ["", "", "", ""]


def test_lost_prompt_is_flagged():
    assert statuses(c(1, 12016, 0), c(2, 12100, 0), c(3, 19, 12100)) == ["", "prompt re-read", ""]


def test_large_new_content_is_not_a_reread():
    assert statuses(c(1, 12016, 0), c(2, 6000, 12016)) == ["", ""]


def test_failed_first_call_and_missing_conversation():
    assert statuses(c(1, 0, 0, level="ERROR"), c(2, 12016, 0)) == ["failed", ""]
    assert statuses(c(1, 12016, 0, None), c(2, 12016, 0, None)) == ["", ""]


def test_memory_test_limits():
    assert memory.amount(9000) == memory.MOST_MB and memory.amount(1800) == 500 and memory.amount(900) == 0
    assert memory.unsafe(0, 0, 1, 27) == "" and "critical" in memory.unsafe(0, 0, 4, 27)
    assert "swap" in memory.unsafe(5000, 5000, 1, 27) and "growing" in memory.unsafe(400, 0, 1, 27) and "disk" in memory.unsafe(0, 0, 1, 5)


def test_memory_readings():
    text = "Mach Virtual Memory Statistics: (page size of 16384 bytes)\nPages free:   64000.\nPages purgeable:  640.\nFile-backed pages:   6400.\n"
    assert memory.available_mb(text) == 1110 and memory.swap_mb("total = 7168.00M  used = 5761.56M  free = 1M") == 5761.56
