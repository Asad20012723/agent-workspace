from langchain_ollama import ChatOllama
from lfx.base.models.model import LCModelComponent
from lfx.field_typing import LanguageModel
from lfx.io import BoolInput, FloatInput, IntInput, StrInput


class LocalChatModel(LCModelComponent):
    display_name = "Local Chat Model"
    description = "Ollama chat model with thinking off and an output limit, so replies are fast and can't run away."
    icon = "Ollama"
    name = "LocalChatModel"

    inputs = [
        *LCModelComponent.get_base_inputs(),
        StrInput(name="base_url", display_name="Ollama URL", value="http://host.docker.internal:11434", advanced=True),
        StrInput(name="model_name", display_name="Model", value="qwen3.5:4b"),
        IntInput(name="max_tokens", display_name="Max output tokens", value=512, info="Hard limit for each reply."),
        BoolInput(name="thinking", display_name="Thinking", value=False, info="Slower, and thinking counts towards the output limit."),
        FloatInput(name="temperature", display_name="Temperature", value=0.1, advanced=True),
        IntInput(name="num_ctx", display_name="Context size", value=4096, advanced=True),
    ]

    def build_model(self) -> LanguageModel:
        return ChatOllama(
            base_url=self.base_url, model=self.model_name, num_predict=self.max_tokens, reasoning=self.thinking,
            temperature=self.temperature, num_ctx=self.num_ctx, client_kwargs={"timeout": 120},
        )
