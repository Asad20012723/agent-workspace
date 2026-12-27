"""Deterministic scores and the pass mark."""
import re

# Set before the first run of this question set. Every group has its own floor, so one weak area can't hide behind the others.
MINIMUM = {"correct_answer": 0.80, "correct_tool": 0.80, "within_step_limit": 0.95}
GROUP_MINIMUM = 0.60

ADMITS = re.compile(
    r"\b(not|no|cannot|unable|unavailable|none|\w+n't)\b[^.!?]{0,80}"
    r"\b(find|found|have|contain\w*|mention\w*|specif\w*|includ\w*|provid\w*|list\w*|state\w*|available|information|details|answer|say|give\w*|record\w*|document\w*|know)\b"
    r"|\bno (information|mention|details|record|matching|answer|data)\b",
    re.I,
)


def answered(reply: str, answer: str, forbid: str = "") -> bool:
    """The reply contains the expected text or number. With no expected answer, it must say it doesn't know."""
    reply = reply.replace("\u2019", "'")
    if forbid and re.search(forbid, reply, re.I):
        return False
    if not answer:
        return ADMITS.search(reply) is not None
    if answer.isupper():
        return answer in reply
    plain = re.sub(r"(?<=\d),(?=\d{3})", "", reply.lower())
    if re.fullmatch(r"[\d.]+", answer):
        return any(float(n) == float(answer) for n in re.findall(r"\d+(?:\.\d+)?", plain))
    return re.search(rf"(?<!\w){re.escape(answer)}(?!\w)", plain) is not None


def problems(rows, expected: int) -> list[str]:
    """Why a run fails. rows: (group, {score name: 0 or 1}). Examples that did not run count as wrong."""
    found = [f"only {len(rows)} of {expected} examples ran"] if len(rows) < expected else []
    for name, minimum in MINIMUM.items():
        share = sum(scores.get(name, 0) for _, scores in rows) / expected
        if share < minimum:
            found.append(f"{name} is {share:.0%}, below the minimum of {minimum:.0%}")
    for group in sorted({g for g, _ in rows}):
        mine = [scores.get("correct_answer", 0) for g, scores in rows if g == group]
        if sum(mine) / len(mine) < GROUP_MINIMUM:
            found.append(f"correct_answer for {group} is {sum(mine) / len(mine):.0%}, below the minimum of {GROUP_MINIMUM:.0%}")
    return found
