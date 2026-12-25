import uuid
import json
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.auth import _attempts, hash_token, verify_password
from app.core.config import settings
from app.db.session import SessionLocal
from app.main import app
from app.models.evidence import Evidence
from app.models.finding import Finding
from app.models.identity import User
from app.models.remediation import Remediation
from app.models.evaluation import Evaluation
from app.models.drift import Drift


@pytest.fixture(autouse=True)
def clear_limiter():
    _attempts.clear()
    yield
    _attempts.clear()


def register(client, suffix):
    email = f"{suffix}-{uuid.uuid4().hex}@example.test"
    result = client.post("/api/v1/auth/register", json={"email": email, "password": "a-strong-password", "organization_name": suffix})
    assert result.status_code == 201, result.text
    return email, result.json()


def headers(tokens):
    return {"Authorization": "Bearer " + tokens["access_token"]}


def test_login_password_hash_token_rotation_and_logout():
    client = TestClient(app)
    email, registered = register(client, "login")
    with SessionLocal() as db:
        user = db.query(User).filter_by(email=email).one()
        assert user.password_hash != "a-strong-password"
        assert verify_password("a-strong-password", user.password_hash)
    assert client.post("/api/v1/auth/login", json={"email":email, "password":"wrong-password-value"}).status_code == 401
    login = client.post("/api/v1/auth/login", json={"email":email, "password":"a-strong-password"})
    assert login.status_code == 200
    tokens = login.json()
    assert client.get("/api/v1/auth/me", headers=headers(tokens)).json()["role"] == "admin"
    rotated = client.post("/api/v1/auth/refresh", json={"refresh_token":tokens["refresh_token"]})
    assert rotated.status_code == 200
    assert client.post("/api/v1/auth/refresh", json={"refresh_token":tokens["refresh_token"]}).status_code == 401
    assert client.get("/api/v1/auth/me", headers=headers(tokens)).status_code == 401
    assert client.post("/api/v1/auth/logout", headers=headers(rotated.json())).status_code == 204
    assert client.get("/api/v1/auth/me", headers=headers(rotated.json())).status_code == 401
    assert client.post("/api/v1/auth/refresh", json={"refresh_token":rotated.json()["refresh_token"]}).status_code == 401
    assert hash_token(registered["refresh_token"]) != registered["refresh_token"]


def test_missing_invalid_and_expired_tokens():
    client = TestClient(app)
    _, tokens = register(client, "expiry")
    assert client.get("/api/v1/controls").status_code == 401
    assert client.get("/api/v1/controls", headers={"Authorization":"Bearer bad"}).status_code == 401
    claims = jwt.decode(tokens["access_token"], settings.jwt_secret_key, algorithms=["HS256"])
    claims["exp"] = datetime.now(timezone.utc) - timedelta(seconds=1)
    expired = jwt.encode(claims, settings.jwt_secret_key, algorithm="HS256")
    assert client.get("/api/v1/controls", headers={"Authorization":f"Bearer {expired}"}).status_code == 401
    refresh_claims = jwt.decode(tokens["refresh_token"], settings.jwt_secret_key, algorithms=["HS256"])
    refresh_claims["exp"] = datetime.now(timezone.utc) - timedelta(seconds=1)
    expired_refresh = jwt.encode(refresh_claims, settings.jwt_secret_key, algorithm="HS256")
    assert client.post("/api/v1/auth/refresh", json={"refresh_token":expired_refresh}).status_code == 401
    for path in ("/assets", "/controls", "/frameworks", "/evidence", "/evaluations", "/findings", "/drift", "/audit/logs", "/analytics/dashboard", "/jobs"):
        assert client.get("/api/v1" + path).status_code == 401
    assert client.get("/api/v1/health").status_code == 200
    with SessionLocal() as db:
        with pytest.raises(RuntimeError):
            db.query(Evidence).all()
        db.add(Evidence(source_type="USER", source_name="test", asset_identifier="host", evidence_type="test", raw_data={}, evidence_hash="test"))
        with pytest.raises(RuntimeError):
            db.flush()


def test_application_starts_with_migrated_test_database():
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200


def test_tenant_isolation_permissions_and_assignments(monkeypatch):
    client = TestClient(app)
    _, admin_a = register(client, "org-a")
    _, admin_b = register(client, "org-b")
    org_a = client.get("/api/v1/auth/me", headers=headers(admin_a)).json()["organization_id"]
    org_b = client.get("/api/v1/auth/me", headers=headers(admin_b)).json()["organization_id"]
    email = f"member-{uuid.uuid4().hex}@example.test"
    created = client.post("/api/v1/organization/users", headers=headers(admin_a), json={"email":email, "password":"a-strong-password", "role":"user"})
    assert created.status_code == 201
    member_id = created.json()["id"]
    member = client.post("/api/v1/auth/login", json={"email":email, "password":"a-strong-password"}).json()
    assert client.get("/api/v1/audit/logs", headers=headers(member)).status_code == 403
    assert client.get("/api/v1/framework-definitions", headers=headers(member)).status_code == 200
    assert client.patch(f"/api/v1/organization/users/{member_id}/role", headers=headers(member), json={"role":"admin"}).status_code == 403
    assert client.patch(f"/api/v1/organization/users/{member_id}/role", headers=headers(admin_a), json={"role":"admin"}).status_code == 200
    assert client.get("/api/v1/auth/me", headers=headers(member)).json()["role"] == "admin"
    assert client.patch(f"/api/v1/organization/users/{member_id}/role", headers=headers(admin_a), json={"role":"user"}).status_code == 200
    assert client.get("/api/v1/auth/me", headers=headers(member)).json()["role"] == "user"
    assert client.post("/api/v1/organization/users", headers=headers(member), json={"email":"x@example.test", "password":"a-strong-password", "role":"admin"}).status_code == 403
    assert client.post("/api/v1/auth/register", json={"email":"x@example.test", "password":"a-strong-password", "organization_name":"x", "role":"admin", "organization_id":org_a}).status_code == 422
    assert client.patch(f"/api/v1/organization/users/{member_id}/role", headers=headers(admin_b), json={"role":"admin"}).status_code == 404
    async def no_background(*args):
        return None
    monkeypatch.setattr("app.api.v1.evidence.process_evidence", no_background)
    created_evidence = client.post("/api/v1/evidence", headers=headers(member), json={"asset_identifier":"host-a", "raw_data":{"mfa_enabled":False}})
    assert created_evidence.status_code == 201, created_evidence.text
    evidence_id = created_evidence.json()["id"]
    assert client.get(f"/api/v1/evidence/{evidence_id}", headers=headers(admin_b)).status_code == 404
    assert client.get(f"/api/v1/mappings/evidence/{evidence_id}", headers=headers(admin_b)).status_code == 404
    assert client.post(f"/api/v1/evaluations/evidence/{evidence_id}", headers=headers(admin_b)).status_code == 404
    assert client.post("/api/v1/assets", headers=headers(admin_b), json={"name":"forged", "asset_type":"test", "organization_id":org_a}).status_code == 403
    assert evidence_id not in [item["id"] for item in client.get("/api/v1/evidence", headers=headers(admin_b)).json()]
    with SessionLocal() as db:
        db.info.update(tenant_scoped=True, organization_id=org_a, role="admin")
        finding = Finding(control_id="AC-001", evidence_id=evidence_id, asset_identifier="host-a", title="MFA", description="Failure", severity="high", status="OPEN")
        db.add(finding); db.flush()
        task = Remediation(finding_id=finding.id, control_id="AC-001", asset_identifier="host-a", action="MANUAL_REVIEW", explanation="Review", root_cause="Review", recommended_steps="Review")
        evaluation = Evaluation(control_id="AC-001", evidence_id=evidence_id, asset_identifier="host-a", status="FAIL", reason="failed", evaluation_snapshot={})
        drift = Drift(control_id="AC-001", asset_identifier="host-a", previous_status="PASS", current_status="FAIL", description="changed")
        db.add_all([task, evaluation, drift]); db.commit()
        finding_id, task_id = finding.id, task.id
    assert client.get(f"/api/v1/findings/{finding_id}", headers=headers(admin_b)).status_code == 404
    assert client.post(f"/api/v1/remediation/findings/{finding_id}", headers=headers(admin_b)).status_code == 404
    assert not any(row["asset_identifier"] == "host-a" for row in client.get("/api/v1/evaluations", headers=headers(admin_b)).json())
    assert not any(row["asset_identifier"] == "host-a" for row in client.get("/api/v1/drift", headers=headers(admin_b)).json())
    assert client.get(f"/api/v1/findings/{finding_id}", headers=headers(member)).status_code == 404
    assert client.patch(f"/api/v1/remediation/tasks/{task_id}", headers=headers(member), json={"status":"IN_PROGRESS"}).status_code == 404
    assert client.patch(f"/api/v1/findings/{finding_id}/assignee", headers=headers(admin_b), json={"user_id":member_id}).status_code == 404
    assert client.patch(f"/api/v1/findings/{finding_id}/assignee", headers=headers(admin_a), json={"user_id":member_id}).status_code == 200
    assert client.get(f"/api/v1/findings/{finding_id}", headers=headers(member)).status_code == 200
    assert task_id in [task["id"] for task in client.get("/api/v1/remediation/tasks", headers=headers(member)).json()]
    assert client.patch(f"/api/v1/remediation/tasks/{task_id}", headers=headers(member), json={"status":"IN_PROGRESS"}).status_code == 200
    assert client.patch(f"/api/v1/remediation/tasks/{task_id}", headers=headers(admin_b), json={"status":"COMPLETED"}).status_code == 404
    audit = client.get("/api/v1/audit/logs", headers=headers(admin_a))
    assert audit.status_code == 200
    audit_text = json.dumps(audit.json())
    assert tokens_not_in_text((admin_a["access_token"], admin_a["refresh_token"], "a-strong-password"), audit_text)
    assert client.patch(f"/api/v1/organization/users/{member_id}/active", headers=headers(admin_b), json={"active":False}).status_code == 404
    assert client.patch(f"/api/v1/organization/users/{member_id}/active", headers=headers(admin_a), json={"active":False}).status_code == 200
    assert client.get("/api/v1/auth/me", headers=headers(member)).status_code == 401
    assert client.patch(f"/api/v1/organization/users/{member_id}/active", headers=headers(admin_a), json={"active":True}).status_code == 200
    assert client.get("/api/v1/auth/me", headers=headers(member)).status_code == 401
    assert org_a != org_b


def tokens_not_in_text(values, text):
    return all(value not in text for value in values)


def test_auth_rate_limit_and_demo_disabled(monkeypatch):
    client = TestClient(app)
    _, tokens = register(client, "rate")
    monkeypatch.setattr(settings, "app_env", "production")
    assert client.post("/api/v1/demo/seed", headers=headers(tokens)).status_code == 404
    _attempts.clear()
    for _ in range(10):
        assert client.post("/api/v1/auth/refresh", json={"refresh_token":"x" * 40}).status_code == 401
    assert client.post("/api/v1/auth/refresh", json={"refresh_token":"x" * 40}).status_code == 429
