"""Hermes traces must stay on this Mac. Reads Hermes's settings; never changes them or sends a message."""
import re
from pathlib import Path
from urllib.parse import urlparse

import fuse
import pytest

SETTINGS = Path.home() / ".hermes/.env"
pytestmark = pytest.mark.skipif(not SETTINGS.exists() or "HERMES_LANGFUSE_" not in SETTINGS.read_text(), reason="Hermes is not connected")


def test_hermes_sends_only_to_this_mac():
    url = re.findall(r"^HERMES_LANGFUSE_BASE_URL=(\S+)", SETTINGS.read_text(), re.M)
    assert url and urlparse(url[-1]).hostname in ("localhost", "127.0.0.1")


def test_hermes_project_is_separate():
    assert [p["name"] for p in fuse.call("hermes", "/api/public/projects")["data"]] == ["hermes"]
