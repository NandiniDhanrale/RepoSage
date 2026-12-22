"""API-layer tests that run fully offline (no database, no LLM).

Endpoints that require a database are not exercised here; they run in the
compose-based integration suite instead.
"""

from fastapi.testclient import TestClient

from backend.app.main import create_app


def test_health_endpoint():
    client = TestClient(create_app())
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_connect_repository_validation():
    """Invalid owner/repo format is rejected with 422 before any DB work."""
    client = TestClient(create_app())
    resp = client.post("/api/v1/repositories", json={"full_name": "no-slash"})
    assert resp.status_code == 422


def test_webhook_rejects_missing_signature():
    client = TestClient(create_app())
    resp = client.post(
        "/api/v1/webhooks/github",
        json={"action": "opened", "issue": {}, "repository": {}},
        headers={"X-GitHub-Event": "issues"},
    )
    assert resp.status_code == 401


def test_correlation_id_echoed():
    client = TestClient(create_app())
    resp = client.get("/health", headers={"x-correlation-id": "test-corr-1"})
    assert resp.headers["x-correlation-id"] == "test-corr-1"
