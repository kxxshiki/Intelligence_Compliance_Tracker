"""Authentication primitives and membership-backed authorization."""
from __future__ import annotations

import hashlib
import secrets
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError, VerificationError
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.identity import Membership, RefreshSession, User
from app.models.audit_log import AuditLog

hasher = PasswordHasher()
_dummy_hash = hasher.hash(secrets.token_urlsafe(32))
bearer = HTTPBearer(auto_error=False)
_attempts: dict[str, deque[float]] = defaultdict(deque)
_lock = threading.Lock()


def auth_db():
    db = SessionLocal()
    db.info["identity_scope"] = True
    try:
        yield db
    finally:
        db.close()


def secret_key() -> str:
    if len(settings.jwt_secret_key.encode("utf-8")) < 32:
        raise HTTPException(503, "Authentication is not configured")
    return settings.jwt_secret_key


def limit_auth(request: Request):
    now = time.monotonic()
    client = request.client.host if request.client else "unknown"
    with _lock:
        # A bounded, process-local limiter. Deployments need a shared store.
        if len(_attempts) > 10000:
            for key in list(_attempts):
                if not _attempts[key] or _attempts[key][-1] <= now - 60:
                    del _attempts[key]
        events = _attempts[client]
        while events and events[0] <= now - 60:
            events.popleft()
        if len(events) >= 10:
            raise HTTPException(429, "Too many authentication attempts", headers={"Retry-After": "60"})
        events.append(now)


def hash_password(password: str) -> str:
    return hasher.hash(password)


def verify_password(password: str, encoded: str) -> bool:
    try:
        return hasher.verify(encoded, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue_tokens(db: Session, user: User, membership: Membership) -> dict:
    now = datetime.now(timezone.utc)
    record = RefreshSession(user_id=user.id, organization_id=membership.organization_id,
                            token_hash=hash_token(secrets.token_urlsafe(48)), expires_at=now + timedelta(days=settings.refresh_token_days))
    db.add(record)
    db.flush()
    refresh = jwt.encode({"sub": user.id, "org": membership.organization_id, "sid": record.id,
                          "jti": secrets.token_urlsafe(32), "type": "refresh", "iat": now,
                          "exp": now + timedelta(days=settings.refresh_token_days)}, secret_key(), algorithm="HS256")
    record.token_hash = hash_token(refresh)
    access = jwt.encode({"sub": user.id, "org": membership.organization_id, "sid": record.id,
                         "type": "access", "iat": now, "exp": now + timedelta(minutes=settings.access_token_minutes)},
                        secret_key(), algorithm="HS256")
    return {"access_token": access, "refresh_token": refresh, "token_type": "bearer",
            "expires_in": settings.access_token_minutes * 60}


@dataclass(frozen=True)
class Principal:
    user_id: str
    organization_id: str
    role: str
    session_id: str


def reject_access(db: Session, reason: str):
    db.add(AuditLog(event_type="ACCESS_AUTH_FAILED", entity_type="AUTH", entity_id="unknown", details={"reason": reason}))
    db.commit()
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or missing access token", headers={"WWW-Authenticate": "Bearer"})


def current_principal(credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(auth_db)) -> Principal:
    if not credentials or credentials.scheme.lower() != "bearer":
        reject_access(db, "missing_credentials")
    try:
        claims = jwt.decode(credentials.credentials, secret_key(), algorithms=["HS256"],
                            options={"require": ["exp", "iat", "sub", "org", "sid", "type"]})
        if claims["type"] != "access" or not all(isinstance(claims[key], str) for key in ("sub", "org", "sid")):
            raise jwt.InvalidTokenError("Invalid claims")
    except jwt.PyJWTError:
        reject_access(db, "invalid_or_expired")
    user = db.query(User).filter_by(id=claims["sub"], active=True).first()
    membership = db.query(Membership).filter_by(user_id=claims["sub"], organization_id=claims["org"], active=True).first()
    session = db.query(RefreshSession).filter_by(id=claims["sid"], user_id=claims["sub"], organization_id=claims["org"], revoked_at=None).first()
    if not user or not membership or not session or membership.role not in {"admin", "user"}:
        reject_access(db, "invalid_or_revoked")
    expiry = session.expires_at.replace(tzinfo=timezone.utc) if session.expires_at.tzinfo is None else session.expires_at
    if expiry <= datetime.now(timezone.utc):
        reject_access(db, "expired_session")
    return Principal(user.id, membership.organization_id, membership.role, session.id)


def require_admin(principal: Principal = Depends(current_principal)) -> Principal:
    if principal.role != "admin":
        raise HTTPException(403, "Administrator permission required")
    return principal


def authorize_route(request: Request, principal: Principal = Depends(current_principal)) -> Principal:
    if request.url.path.startswith("/api/v1/demo") and settings.app_env.lower() != "development":
        raise HTTPException(404, "Not found")
    if principal.role == "admin":
        return principal
    path = request.url.path
    safe_read = request.method == "GET" and (any(path == f"/api/v1/{name}" or path.startswith(f"/api/v1/{name}/") for name in ("controls", "frameworks", "framework-definitions", "evidence", "findings")) or path == "/api/v1/remediation/tasks")
    evidence_upload = request.method == "POST" and path == "/api/v1/evidence"
    task_update = request.method == "PATCH" and path.startswith("/api/v1/remediation/tasks/")
    if not (safe_read or evidence_upload or task_update):
        raise HTTPException(403, "Insufficient permissions")
    return principal
