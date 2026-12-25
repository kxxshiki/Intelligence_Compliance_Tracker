from typing import Generator

from sqlalchemy.orm import Session

from fastapi import Depends, Request

from app.db.session import SessionLocal
from app.core.auth import Principal, authorize_route
from app.models.audit_log import AuditLog


def get_db(request: Request, principal: Principal = Depends(authorize_route)) -> Generator[Session, None, None]:
    db = SessionLocal()
    db.info.update(tenant_scoped=True, organization_id=principal.organization_id, user_id=principal.user_id, role=principal.role)
    try:
        db.add(AuditLog(event_type="API_ACCESS", entity_type="API", entity_id=principal.user_id,
                        details={"method": request.method, "route": getattr(request.scope.get("route"), "path", "unknown")}))
        db.commit()
        yield db
    finally:
        db.close()
