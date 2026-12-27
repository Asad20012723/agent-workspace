"""Chat model chosen by MODEL_PROVIDER in .env."""
from workspace.config import settings


OLLAMA_CONTEXT, MAX_REPLY = 4096, 1024  # tokens


class ModelNotConfigured(RuntimeError):
    pass


def input_limit() -> int:
    """Most tokens to send. Claude accepts far more; the lower limit keeps long chats affordable."""
    return OLLAMA_CONTEXT - MAX_REPLY if settings().model_provider == "ollama" else 32_000


def chat_model():
    s = settings()
    if s.model_provider == "anthropic":
        if not s.anthropic_api_key.get_secret_value():
            raise ModelNotConfigured("Add ANTHROPIC_API_KEY to .env, or set MODEL_PROVIDER=ollama.")
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(model=s.anthropic_model, api_key=s.anthropic_api_key, max_tokens=MAX_REPLY, timeout=60, max_retries=2)
    if s.model_provider == "ollama":
        from langchain_ollama import ChatOllama

        # Thinking off and an output limit: without them short answers took 20+ seconds and could run away.
        return ChatOllama(model=s.ollama_model, base_url=s.ollama_base_url, num_ctx=OLLAMA_CONTEXT, num_predict=MAX_REPLY, reasoning=False, client_kwargs={"timeout": 120})
    raise ModelNotConfigured(f"Unknown MODEL_PROVIDER {s.model_provider!r}; use anthropic or ollama.")
