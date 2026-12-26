"""Settings from .env. Values are read, not exported, so unrelated secrets stay out of the process environment."""
import os
from functools import lru_cache
from pathlib import Path

from dotenv import dotenv_values
from pydantic import BaseModel, SecretStr

ROOT = Path(__file__).resolve().parents[2]
os.environ["LANGSMITH_TRACING"] = "false"  # never send traces to LangSmith


class Settings(BaseModel):
    model_provider: str = "anthropic"
    anthropic_model: str = "claude-haiku-5-5"
    anthropic_api_key: SecretStr = SecretStr("")
    ollama_model: str = "qwen3.5:4b"
    ollama_base_url: str = "http://127.0.0.1:11434"
    langfuse_url: str = "http://localhost:3100"
    langfuse_project: str = "langgraph"
    langfuse_public_key: str = ""
    langfuse_secret_key: SecretStr = SecretStr("")


@lru_cache
def settings() -> Settings:
    env = {**dotenv_values(ROOT / ".env"), **os.environ}
    names = {
        "model_provider": "MODEL_PROVIDER", "anthropic_model": "ANTHROPIC_MODEL", "anthropic_api_key": "ANTHROPIC_API_KEY",
        "ollama_model": "OLLAMA_MODEL", "ollama_base_url": "OLLAMA_BASE_URL", "langfuse_url": "NEXTAUTH_URL",
        "langfuse_project": "LANGFUSE_INIT_PROJECT_ID", "langfuse_public_key": "LANGFUSE_INIT_PROJECT_PUBLIC_KEY",
        "langfuse_secret_key": "LANGFUSE_INIT_PROJECT_SECRET_KEY",
    }
    return Settings(**{field: env[name] for field, name in names.items() if env.get(name)})
