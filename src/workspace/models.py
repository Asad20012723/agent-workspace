"""Chat model chosen by MODEL_PROVIDER in .env."""
from workspace.config import settings


class ModelNotConfigured(RuntimeError):
    pass


def chat_model():
    s = settings()
    if s.model_provider == "anthropic":
        if not s.anthropic_api_key.get_secret_value():
            raise ModelNotConfigured("Add ANTHROPIC_API_KEY to .env, or set MODEL_PROVIDER=ollama.")
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(model=s.anthropic_model, api_key=s.anthropic_api_key, max_tokens=1024, timeout=60, max_retries=2)
    if s.model_provider == "ollama":
        from langchain_ollama import ChatOllama

        # Thinking off and an output limit: without them short answers took 20+ seconds and could run away.
        return ChatOllama(model=s.ollama_model, base_url=s.ollama_base_url, num_ctx=4096, num_predict=1024, reasoning=False, client_kwargs={"timeout": 120})
    raise ModelNotConfigured(f"Unknown MODEL_PROVIDER {s.model_provider!r}; use anthropic or ollama.")
