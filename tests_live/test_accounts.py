"""Accounts, permissions and separation between users."""
import uuid

import lf
import pytest


def test_no_key_or_wrong_key_is_refused():
    for key in ("", "sk-wrong"):
        with pytest.raises(RuntimeError, match="403|401"):
            lf.call("/api/v1/flows/", key=key or "none")


def test_login_works_and_wrong_password_fails(users):
    name = "test_ava"
    assert lf.call("/api/v1/users/whoami", token=lf.login(name, users[name]["password"]))["username"] == name
    with pytest.raises(RuntimeError, match="401"):
        lf.login(name, "wrong-password")


def test_new_signup_cannot_log_in_until_activated():
    name = f"test_tmp_{uuid.uuid4().hex[:8]}"
    user = lf.call("/api/v1/users/", {"username": name, "password": "Temp-pass-123456"})
    try:
        assert user["is_active"] is False
        with pytest.raises(RuntimeError, match="400|401|403"):
            lf.login(name, "Temp-pass-123456")
    finally:
        lf.call(f"/api/v1/users/{user['id']}", method="DELETE")


def test_all_ten_users_are_active_and_not_admins(users):
    for name, me in users.items():
        who = lf.call("/api/v1/users/whoami", key=me["key"])
        assert (who["username"], who["is_active"], who["is_superuser"]) == (name, True, False)


def test_normal_user_cannot_list_users_or_become_admin(ava):
    with pytest.raises(RuntimeError, match="40[0134]"):
        lf.call("/api/v1/users/?skip=0&limit=5", key=ava["key"])
    try:
        lf.call(f"/api/v1/users/{ava['id']}", {"is_superuser": True}, "PATCH", key=ava["key"])
    except RuntimeError:
        pass
    assert lf.call("/api/v1/users/whoami", key=ava["key"])["is_superuser"] is False


def test_each_user_sees_only_their_own_flows(users):
    seen = [{f["id"] for f in lf.flows(me["key"]).values()} for me in users.values()]
    assert all(seen) and sum(map(len, seen)) == len(set().union(*seen))


def test_user_cannot_read_change_run_or_delete_another_users_flow(ava, ben):
    flow = lf.flows(ava["key"])["starter-simple-chat"]
    path = f"/api/v1/flows/{flow['id']}"
    for body, method in ((None, "GET"), ({"name": "hacked"}, "PATCH"), (None, "DELETE")):
        with pytest.raises(RuntimeError, match="40[34]"):
            lf.call(path, body, method, key=ben["key"])
    with pytest.raises(RuntimeError, match="40[34]"):
        lf.run(flow["id"], "hi", key=ben["key"])
    assert lf.call(path, key=ava["key"])["name"] == flow["name"]


def test_files_are_private(ava, ben):
    path = lf.upload(lf.ROOT / "docs/workspace.md", key=ava["key"])
    mine = [f for f in lf.call("/api/v2/files/", key=ava["key"]) if f["path"] == path]
    try:
        assert mine and path not in [f["path"] for f in lf.call("/api/v2/files/", key=ben["key"])]
        with pytest.raises(RuntimeError):
            lf.run("starter-document-qa", "mascot?", tweaks={"File-doc1": {"path": [path]}}, key=ben["key"])
    finally:
        lf.call(f"/api/v2/files/{mine[0]['id']}", method="DELETE", key=ava["key"])


def test_revoked_api_key_stops_working(ava):
    made = lf.call("/api/v1/api_key/", {"name": "revoke-me"}, key=ava["key"])
    lf.call("/api/v1/users/whoami", key=made["api_key"])
    lf.call(f"/api/v1/api_key/{made['id']}", method="DELETE", key=ava["key"])
    with pytest.raises(RuntimeError, match="40[13]"):
        lf.call("/api/v1/users/whoami", key=made["api_key"])


def test_saved_credentials_are_private_and_never_returned(ava, ben):
    name = f"secret_{uuid.uuid4().hex[:8]}"
    made = lf.call("/api/v1/variables/", {"name": name, "value": "top-secret-value", "type": "Credential", "default_fields": []}, key=ava["key"])
    try:
        assert "top-secret-value" not in str(lf.call("/api/v1/variables/", key=ava["key"]))
        assert name not in str(lf.call("/api/v1/variables/", key=ben["key"]))
    finally:
        lf.call(f"/api/v1/variables/{made['id']}", method="DELETE", key=ava["key"])
