"""A scripted chat model, so tests never call a real one."""
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult


def call(name, n=0, **args):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": f"call-{n}"}])


class ScriptedModel(BaseChatModel):
    replies: list
    seen: list = []

    @property
    def _llm_type(self):
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.seen.append(messages)
        reply = self.replies[min(len(self.seen) - 1, len(self.replies) - 1)]
        return ChatResult(generations=[ChatGeneration(message=reply.model_copy(update={"id": None}))])
