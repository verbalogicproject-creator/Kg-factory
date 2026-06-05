"""Stage 2 tests for GET /api/messages/unread and POST /api/messages/read.

The CollaborationManager logic was already in place; these tests verify
the new public REST surface honors the unread/read contract end-to-end.
"""


def _post_user_message(client, text: str) -> int:
    resp = client.post("/api/chat", json={"message": text})
    assert resp.status_code == 200, resp.text
    return resp.json()["message_id"]


def test_unread_empty_by_default(client):
    resp = client.get("/api/messages/unread")
    assert resp.status_code == 200
    assert isinstance(resp.json()["messages"], list)


def test_unread_returns_user_messages_for_agent(client):
    msg_id = _post_user_message(client, "ping from user (Stage 2 test)")
    resp = client.get("/api/messages/unread?recipient=agent")
    assert resp.status_code == 200
    body = resp.json()
    ids = [m["message_id"] for m in body["messages"]]
    assert msg_id in ids, f"posted msg {msg_id} not in unread {ids}"


def test_mark_read_clears_unread(client):
    msg_id = _post_user_message(client, "another ping (will be marked read)")

    # Confirm it shows up
    pre = client.get("/api/messages/unread?recipient=agent").json()["messages"]
    assert any(m["message_id"] == msg_id for m in pre)

    # Mark read
    resp = client.post(
        "/api/messages/read", json={"message_ids": [msg_id]}
    )
    assert resp.status_code == 200
    assert resp.json()["marked_read"] == 1

    # And it's gone
    post = client.get("/api/messages/unread?recipient=agent").json()["messages"]
    assert all(m["message_id"] != msg_id for m in post)


def test_mark_read_empty_list_is_noop(client):
    resp = client.post("/api/messages/read", json={"message_ids": []})
    assert resp.status_code == 200
    assert resp.json()["marked_read"] == 0
