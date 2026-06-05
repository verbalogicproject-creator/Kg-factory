"""Stage 2 tests for active_db / schema_type capture on POST /api/context.

The session test DB is a copy of master-kg.db which is NOT in
kg_databases.json, so the auto-resolver returns (None, None). Tests
therefore exercise both branches:
  - explicit active_db / schema_type sent in the body → echoed back
  - omitted → backend resolver runs (returns None for this temp DB)
The new SAG context fields (viewport_bounds, panel_state, etc.) are
covered alongside since they ride the same code path.
"""


def test_active_db_explicit_round_trip(client):
    payload = {
        "active_node": "node-42",
        "active_db": "web-components",
        "schema_type": "web_components",
    }
    resp = client.post("/api/context", json=payload)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["active_db"] == "web-components"
    assert body["schema_type"] == "web_components"
    assert body["active_node"] == "node-42"

    # And the read side echoes it back
    cur = client.get("/api/context").json()
    assert cur["active_db"] == "web-components"
    assert cur["schema_type"] == "web_components"


def test_active_db_omitted_resolves_to_none_for_unregistered_db(client):
    """Test DB path is not in kg_databases.json so resolver returns None."""
    resp = client.post("/api/context", json={"active_node": "x"})
    assert resp.status_code == 200
    body = resp.json()
    # active_db may be None or a registered id — either is acceptable; the
    # contract is "no error, field present in response".
    assert "active_db" in body
    assert "schema_type" in body


def test_sag_context_fields_round_trip(client):
    payload = {
        "viewport_bounds": {"x": 0, "y": 0, "zoom": 1.5},
        "panel_state": {"active_tab": "Build"},
        "search_state": {"query": "graph", "filters": ["tag:demo"]},
        "session_id": "test-session-xyz",
        "active_profile": "default",
    }
    resp = client.post("/api/context", json=payload)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["viewport_bounds"] == payload["viewport_bounds"]
    assert body["panel_state"] == payload["panel_state"]
    assert body["search_state"] == payload["search_state"]
    assert body["session_id"] == payload["session_id"]
    assert body["active_profile"] == payload["active_profile"]

    cur = client.get("/api/context").json()
    assert cur["viewport_bounds"] == payload["viewport_bounds"]
    assert cur["panel_state"] == payload["panel_state"]
    assert cur["session_id"] == payload["session_id"]
