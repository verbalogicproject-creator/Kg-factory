"""Stage 6 tests: Context Visibility Profiles loading, filtering, and
the activate-profile HTTP surface."""

import sys
from pathlib import Path

import pytest
import yaml

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

import sag_profiles  # noqa: E402


# ─── Loader ──────────────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def reload_profiles():
    """Re-load the production YAML before each test so module-level
    state does not bleed between tests."""
    sag_profiles.load_profiles(BACKEND_DIR / "sag_profiles.yaml")
    yield


def test_load_profiles_populates_registry():
    names = {p["name"] for p in sag_profiles.list_profiles()}
    assert "default" in names
    assert "schema_focus" in names
    assert "chat_only" in names
    assert "minimal" in names
    assert "full_telemetry" in names


def test_load_profiles_raises_on_missing_default(tmp_path):
    bad = tmp_path / "no_default.yaml"
    bad.write_text(
        yaml.safe_dump({"profiles": {"foo": {"visible_fields": "*"}}}),
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError):
        sag_profiles.load_profiles(bad)


def test_load_profiles_raises_on_missing_file(tmp_path):
    missing = tmp_path / "nope.yaml"
    with pytest.raises(FileNotFoundError):
        sag_profiles.load_profiles(missing)


# ─── Active profile state ────────────────────────────────────────────


def test_active_profile_defaults_to_default():
    assert sag_profiles.get_active_profile() == "default"


def test_set_active_profile_switches():
    sag_profiles.set_active_profile("schema_focus")
    assert sag_profiles.get_active_profile() == "schema_focus"


def test_set_active_profile_unknown_raises():
    with pytest.raises(KeyError):
        sag_profiles.set_active_profile("bogus")


# ─── filter_payload semantics ────────────────────────────────────────


def test_filter_context_updated_with_chat_only_strips_graph_fields():
    full_context = {
        "active_node": "n42",
        "selected_nodes": ["n1", "n2"],
        "view_mode": "graph",
        "user_message": "hello",
        "active_db": "integrated",
    }
    payload = {"context": full_context}
    filtered = sag_profiles.filter_payload(
        "chat_only", "context_updated", payload
    )
    assert filtered["context"] == {"user_message": "hello"}
    # Input not mutated
    assert payload["context"] == full_context


def test_filter_context_updated_with_default_is_passthrough():
    payload = {"context": {"active_node": "n1", "user_message": "hi"}}
    filtered = sag_profiles.filter_payload(
        "default", "context_updated", payload
    )
    assert filtered == payload


def test_filter_non_context_events_pass_through():
    payload = {"message": "hello world"}
    filtered = sag_profiles.filter_payload(
        "chat_only", "claude_response", payload
    )
    assert filtered == payload


def test_filter_unknown_profile_falls_back_to_default():
    payload = {"context": {"active_node": "x", "user_message": "y"}}
    filtered = sag_profiles.filter_payload(
        "bogus_profile", "context_updated", payload
    )
    # default has visible_fields="*"
    assert filtered == payload


# ─── is_command_allowed semantics ────────────────────────────────────


def test_chat_only_blocks_every_command():
    # Stage 8 aligned profile names to the executor (create_*/delete_*)
    assert sag_profiles.is_command_allowed("chat_only", "create_node") is False
    assert sag_profiles.is_command_allowed("chat_only", "delete_node") is False


def test_default_allows_safe_commands():
    assert sag_profiles.is_command_allowed("default", "create_node") is True
    assert sag_profiles.is_command_allowed("default", "create_edge") is True
    # default excludes destructive ops
    assert sag_profiles.is_command_allowed("default", "delete_node") is False


def test_full_telemetry_allows_destructive():
    assert sag_profiles.is_command_allowed("full_telemetry", "delete_node") is True
    assert sag_profiles.is_command_allowed("full_telemetry", "delete_edge") is True


# ─── HTTP surface ────────────────────────────────────────────────────


def test_get_profiles_lists_active_and_available(client):
    resp = client.get("/api/profiles")
    assert resp.status_code == 200
    body = resp.json()
    assert "active_profile" in body
    assert "available_profiles" in body
    names = {p["name"] for p in body["available_profiles"]}
    assert {"default", "chat_only", "schema_focus"}.issubset(names)


def test_post_profile_activate_switches(client):
    resp = client.post("/api/profile/activate", json={"profile_name": "chat_only"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["active_profile"] == "chat_only"
    assert body["previous"] in ("default", "chat_only")
    # Confirm via fetch
    follow = client.get("/api/profiles").json()
    assert follow["active_profile"] == "chat_only"
    # Restore for downstream tests
    client.post("/api/profile/activate", json={"profile_name": "default"})


def test_post_profile_activate_404_on_unknown(client):
    resp = client.post(
        "/api/profile/activate", json={"profile_name": "no_such_profile"}
    )
    assert resp.status_code == 404


def test_context_updated_envelope_is_filtered_under_chat_only(client):
    """End-to-end: activate chat_only, POST context with several fields,
    confirm the broadcast envelope payload only retains user_message."""
    with client.websocket_connect("/ws/collaboration") as ws:
        _ = ws.receive_json()  # initial context snapshot

        # Activate chat_only — emits legacy + envelope profile_changed,
        # so drain those before the test action.
        client.post("/api/profile/activate", json={"profile_name": "chat_only"})
        _ = ws.receive_json()
        _ = ws.receive_json()

        client.post(
            "/api/context",
            json={
                "active_node": "should-be-stripped",
                "user_message": "should-be-kept",
                "panel_state": {"active_tab": "Build"},
            },
        )
        legacy = ws.receive_json()
        envelope = ws.receive_json()

        # Legacy frame stays unfiltered (it predates profile machinery).
        assert legacy["type"] == "context_updated"

        # Envelope payload is filtered.
        assert envelope["event_type"] == "context_updated"
        assert envelope["active_profile"] == "chat_only"
        ctx = envelope["payload"]["context"]
        assert "user_message" in ctx
        assert ctx["user_message"] == "should-be-kept"
        assert "active_node" not in ctx
        assert "panel_state" not in ctx

        # Restore default for downstream tests
        client.post("/api/profile/activate", json={"profile_name": "default"})
