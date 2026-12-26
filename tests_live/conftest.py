import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import lf  # noqa: E402
from test_users import load  # noqa: E402


@pytest.fixture(scope="session")
def users():
    people = load()
    if len(people) < 10:
        pytest.exit("Create the test accounts first: python3 scripts/test_users.py create")
    return people


@pytest.fixture
def ava(users):
    return users["test_ava"]


@pytest.fixture
def ben(users):
    return users["test_ben"]


@pytest.fixture
def sid():
    return f"live-{uuid.uuid4().hex[:12]}"


@pytest.fixture
def temp_flow(ava):
    """A throwaway copy of the simple chat flow, owned by ava."""
    source = lf.flows(ava["key"])["starter-simple-chat"]
    name = f"tmp-{uuid.uuid4().hex[:8]}"
    flow = lf.call("/api/v1/flows/", {"name": name, "endpoint_name": name, "data": source["data"]}, key=ava["key"])
    yield flow
    if name in lf.flows(ava["key"]):
        lf.call(f"/api/v1/flows/{flow['id']}", method="DELETE", key=ava["key"])
