"""Keep a conversation inside the model's context window."""
import json

from langchain_core.messages import AnyMessage, ToolMessage
from langchain_core.utils.function_calling import convert_to_openai_tool

from workspace.models import input_limit

CUT = " [shortened to fit]"


class MessageTooLong(ValueError):
    pass


def tokens(text: str) -> int:
    """A deliberately high estimate: 3 bytes per token (English is nearer 4), so real prompts come out smaller."""
    return len(text.encode()) // 3 + 1


def size(message: AnyMessage) -> int:
    content = message.content if isinstance(message.content, str) else json.dumps(message.content, ensure_ascii=False)
    calls = json.dumps(getattr(message, "tool_calls", None) or "", ensure_ascii=False)
    return tokens(content) + tokens(calls) + 8  # 8 for the role markers


def fit(messages: list[AnyMessage], system: str, tools=(), limit: int | None = None) -> list[AnyMessage]:
    """The newest whole turns that fit. A turn is a user message and everything that answers it.

    The current turn is always kept. If it is too big by itself, its tool results are shortened, oldest first.
    """
    limit = limit or input_limit()
    room = limit - tokens(system) - tokens(json.dumps([convert_to_openai_tool(t) for t in tools])) - 16
    starts = [i for i, m in enumerate(messages) if m.type == "human"] or [0]
    current = messages[starts[-1]:]
    used = sum(map(size, current))
    if used > room:
        return _shorten(current, room)
    first = starts[-1]
    for start in reversed(starts[:-1]):
        used += sum(map(size, messages[start:first]))
        if used > room:
            break
        first = start
    return messages[first:]


def _shorten(turn, room):
    turn = list(turn)
    if turn and size(turn[0]) > room:
        raise MessageTooLong("That message is too long for this model. Send a shorter one.")
    for i, m in enumerate(turn):
        over = sum(map(size, turn)) - room
        if over <= 0:
            break
        if isinstance(m, ToolMessage) and isinstance(m.content, str):
            keep = max(0, len(m.content.encode()) - over * 3 - len(CUT) - 6)
            shorter = m.content.encode()[:keep].decode(errors="ignore") + CUT
            if len(shorter.encode()) < len(m.content.encode()):
                turn[i] = m.model_copy(update={"content": shorter})
    return turn
