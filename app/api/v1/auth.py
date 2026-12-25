from __future__ import annotations

from datetime import datetime, timezone
import re
import jwt

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auth import (Principal, _dummy_hash, auth_db, current_principal, hash_password, hash_token,
                           issue_tokens, limit_auth, require_admin, secret_key, verify_password)
from app.models.audit_log import AuditLog
from app.models.identity import Membership, Organization, RefreshSession, User
from app.models.control import Control
from app.core.constants import CONTROL_SEED

router = APIRouter()


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("email")
    @classmethod
    def valid_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Invalid email")
        return value


class Registration(Credentials):
    organization_name: str = Field(min_length=1, max_length=255)


class UserCreate(Credentials):
    role: str = Field(pattern="^(admin|user)$", default="user")


class RefreshRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    refresh_token: str = Field(min_length=32, max_length=2048)


class RoleChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: str = Field(pattern="^(admin|user)$")


class MemberStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")
    active: bool


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str
    expires_in: int


class CurrentUserResponse(BaseModel):
    id: str
    email: str
    organization_id: str
    role: str


def audit(db: Session, action: str, *, organization_id: str | None = None, user_id: str | None = None, details: dict | None = None):
    db.add(AuditLog(organization_id=organization_id, event_type=action, entity_type="AUTH", entity_id=user_id or "unknown", details=details or {}))


@router.post("/auth/register", status_code=status.HTTP_201_CREATED, response_model=TokenResponse, dependencies=[Depends(limit_auth)])
def register(data: Registration, db: Session = Depends(auth_db)):
    secret_key()
    organization_name = data.organization_name.strip()
    if not organization_name:
        raise HTTPException(422, "Organization name is required")
    organization = Organization(name=organization_name)
    user = User(email=data.email, password_hash=hash_password(data.password))
    db.add_all([organization, user])
    try:
        db.flush()
        membership = Membership(user_id=user.id, organization_id=organization.id, role="admin")
        db.add(membership)
        db.info["seed_organization_id"] = organization.id
        db.add_all([Control(**definition, organization_id=organization.id, active=True) for definition in CONTROL_SEED])
        db.flush()
        tokens = issue_tokens(db, user, membership)
        audit(db, "ORGANIZATION_REGISTERED", organization_id=organization.id, user_id=user.id)
        db.commit()
        return tokens
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Account already exists")


@router.post("/auth/login", response_model=TokenResponse, dependencies=[Depends(limit_auth)])
def login(data: Credentials, db: Session = Depends(auth_db)):
    secret_key()
    user = db.query(User).filter_by(email=data.email, active=True).first()
    valid = verify_password(data.password, user.password_hash if user else _dummy_hash)
    if not user or not valid:
        audit(db, "LOGIN_FAILED")
        db.commit()
        raise HTTPException(401, "Invalid credentials")
    membership = db.query(Membership).filter_by(user_id=user.id, active=True).first()
    if not membership:
        audit(db, "LOGIN_FAILED", user_id=user.id)
        db.commit()
        raise HTTPException(401, "Invalid credentials")
    tokens = issue_tokens(db, user, membership)
    audit(db, "LOGIN_SUCCESS", organization_id=membership.organization_id, user_id=user.id)
    db.commit()
    return tokens


@router.post("/auth/refresh", response_model=TokenResponse, dependencies=[Depends(limit_auth)])
def refresh(data: RefreshRequest, db: Session = Depends(auth_db)):
    secret_key()
    try:
        claims = jwt.decode(data.refresh_token, secret_key(), algorithms=["HS256"],
                            options={"require": ["exp", "iat", "sub", "org", "sid", "jti", "type"]})
        if claims["type"] != "refresh":
            raise jwt.InvalidTokenError("Invalid token type")
    except jwt.PyJWTError:
        audit(db, "TOKEN_REFRESH_FAILED")
        db.commit()
        raise HTTPException(401, "Invalid or expired refresh token")
    record = db.query(RefreshSession).filter_by(token_hash=hash_token(data.refresh_token)).first()
    now = datetime.now(timezone.utc)
    expiry = record.expires_at.replace(tzinfo=timezone.utc) if record and record.expires_at.tzinfo is None else (record.expires_at if record else None)
    if not record or record.id != claims["sid"] or record.user_id != claims["sub"] or record.organization_id != claims["org"] or record.revoked_at or not expiry or expiry <= now:
        audit(db, "TOKEN_REFRESH_FAILED")
        db.commit()
        raise HTTPException(401, "Invalid or expired refresh token")
    user = db.query(User).filter_by(id=record.user_id, active=True).first()
    member = db.query(Membership).filter_by(user_id=record.user_id, organization_id=record.organization_id, active=True).first()
    if not user or not member:
        raise HTTPException(401, "Invalid or expired refresh token")
    result = db.execute(update(RefreshSession).where(RefreshSession.id == record.id, RefreshSession.revoked_at.is_(None)).values(revoked_at=now))
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(401, "Refresh token already used")
    tokens = issue_tokens(db, user, member)
    audit(db, "TOKEN_REFRESHED", organization_id=member.organization_id, user_id=user.id)
    db.commit()
    return tokens


@router.post("/auth/logout", status_code=204)
def logout(principal: Principal = Depends(current_principal), db: Session = Depends(auth_db)):
    record = db.query(RefreshSession).filter_by(id=principal.session_id, user_id=principal.user_id).first()
    record.revoked_at = datetime.now(timezone.utc)
    audit(db, "LOGOUT", organization_id=principal.organization_id, user_id=principal.user_id)
    db.commit()


@router.get("/auth/me", response_model=CurrentUserResponse)
def me(principal: Principal = Depends(current_principal), db: Session = Depends(auth_db)):
    user = db.query(User).filter_by(id=principal.user_id).one()
    return {"id": user.id, "email": user.email, "organization_id": principal.organization_id, "role": principal.role}


@router.post("/organization/users", status_code=201)
def create_user(data: UserCreate, principal: Principal = Depends(require_admin), db: Session = Depends(auth_db)):
    user = User(email=data.email, password_hash=hash_password(data.password))
    db.add(user)
    try:
        db.flush()
        db.add(Membership(user_id=user.id, organization_id=principal.organization_id, role=data.role))
        audit(db, "USER_CREATED", organization_id=principal.organization_id, user_id=principal.user_id)
        db.commit()
        return {"id": user.id, "email": user.email, "role": data.role}
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Account already exists")


@router.get("/organization/users")
def list_users(principal: Principal = Depends(require_admin), db: Session = Depends(auth_db)):
    rows = db.query(User, Membership).join(Membership, Membership.user_id == User.id).filter(Membership.organization_id == principal.organization_id).all()
    return [{"id": user.id, "email": user.email, "role": member.role, "active": member.active} for user, member in rows]


@router.patch("/organization/users/{user_id}/role")
def change_role(user_id: str, data: RoleChange, principal: Principal = Depends(require_admin), db: Session = Depends(auth_db)):
    membership = db.query(Membership).filter_by(user_id=user_id, organization_id=principal.organization_id, active=True).first()
    if not membership:
        raise HTTPException(404, "Member not found")
    if membership.user_id == principal.user_id:
        raise HTTPException(400, "Administrators cannot change their own role")
    membership.role = data.role
    audit(db, "USER_ROLE_CHANGED", organization_id=principal.organization_id, user_id=principal.user_id,
          details={"target_user_id": user_id, "role": data.role})
    db.commit()
    return {"id": membership.user_id, "role": membership.role}


@router.patch("/organization/users/{user_id}/active")
def change_member_status(user_id: str, data: MemberStatus, principal: Principal = Depends(require_admin), db: Session = Depends(auth_db)):
    membership = db.query(Membership).filter_by(user_id=user_id, organization_id=principal.organization_id).first()
    if not membership:
        raise HTTPException(404, "Member not found")
    if membership.user_id == principal.user_id:
        raise HTTPException(400, "Administrators cannot disable their own membership")
    membership.active = data.active
    if not data.active:
        db.execute(update(RefreshSession).where(RefreshSession.user_id == user_id,
                   RefreshSession.organization_id == principal.organization_id,
                   RefreshSession.revoked_at.is_(None)).values(revoked_at=datetime.now(timezone.utc)))
    audit(db, "MEMBERSHIP_STATUS_CHANGED", organization_id=principal.organization_id, user_id=principal.user_id,
          details={"target_user_id": user_id, "active": data.active})
    db.commit()
    return {"id": membership.user_id, "active": membership.active}
