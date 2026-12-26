import os

import pytest

os.environ["LANGFUSE_INIT_PROJECT_PUBLIC_KEY"] = "pk-lf-test"
os.environ["LANGFUSE_INIT_PROJECT_SECRET_KEY"] = "sk-lf-test"
os.environ["NEXTAUTH_URL"] = "http://127.0.0.1:9"  # nothing listens here: tests also cover "Langfuse is down"
os.environ["MODEL_PROVIDER"] = "anthropic"  # with no key, so a test can never reach a real model
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["OTEL_SDK_DISABLED"] = "true"


@pytest.fixture(autouse=True)
def fresh_health():
    from workspace import tracing

    tracing._health.update(checked=0.0, ok=False)
