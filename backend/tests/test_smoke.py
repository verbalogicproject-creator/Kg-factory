"""Smoke tests proving the pytest harness boots the FastAPI app
against a temp DB and that basic endpoints respond.
"""


def test_health_endpoint(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200


def test_stats_endpoint(client):
    resp = client.get("/api/stats")
    assert resp.status_code == 200
    assert isinstance(resp.json(), dict)
