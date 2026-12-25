from __future__ import annotations

from app.db.session import SessionLocal
from app.repositories.control_repository import ControlRepository


def seed_default_controls(organization_id: str):
    if not organization_id:
        raise ValueError("Organization is required")
    db = SessionLocal()
    db.info.update(tenant_scoped=True, organization_id=organization_id, role="admin")
    try:
        repo = ControlRepository(db)
        created = repo.seed_defaults()
        return repo.list() if created else repo.list()
    finally:
        db.close()
