from fastapi.testclient import TestClient

from app.main import app


def test_cors_allows_only_configured_origins():
    client = TestClient(app)
    headers = {"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"}
    allowed = client.options("/api/v1/health", headers=headers)
    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == headers["Origin"]
    rejected = client.options("/api/v1/health", headers={**headers, "Origin": "https://untrusted.example"})
    assert rejected.status_code == 400
    assert "access-control-allow-origin" not in rejected.headers
