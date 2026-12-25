from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import Session, sessionmaker, with_loader_criteria
from fastapi import HTTPException

from app.core.config import settings
from app.db.base import Base

# Import all models before schema creation so SQLAlchemy registers every table.
from app.models import (
    asset,
    audit_log,
    control,
    drift,
    evaluation,
    evidence,
    finding,
    framework,
    job,
    mapping,
    remediation,
    identity,
)
from app.models.base import TenantMixin

engine = create_engine(settings.database_url, future=True, pool_pre_ping=True)
if settings.database_url.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def sqlite_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
class ApplicationSession(Session):
    pass


SessionLocal = sessionmaker(bind=engine, class_=ApplicationSession, autocommit=False, autoflush=False)


@event.listens_for(ApplicationSession, "do_orm_execute")
def scope_tenant_queries(execute_state):
    info = execute_state.session.info
    if not execute_state.is_orm_statement:
        raise RuntimeError("Raw SQL is not allowed in application sessions")
    if not info.get("tenant_scoped"):
        for description in getattr(execute_state.statement, "column_descriptions", []):
            entity = description.get("entity")
            if isinstance(entity, type) and issubclass(entity, TenantMixin):
                raise RuntimeError("Tenant-owned data requires a tenant-scoped session")
        return
    organization_id = info.get("organization_id")
    if not organization_id:
        raise RuntimeError("Tenant-scoped session requires an organization")
    if execute_state.is_update or execute_state.is_delete:
        raise RuntimeError("Bulk updates and deletes are not allowed in tenant sessions")
    if execute_state.is_select:
        execute_state.statement = execute_state.statement.options(
            with_loader_criteria(TenantMixin, lambda model: model.organization_id == organization_id, include_aliases=True)
        )
        if info.get("role") == "user":
            from app.models.finding import Finding
            user_id = info.get("user_id")
            execute_state.statement = execute_state.statement.options(
                with_loader_criteria(Finding, lambda model: model.assigned_user_id == user_id, include_aliases=True)
            )


@event.listens_for(ApplicationSession, "before_flush")
def enforce_tenant_writes(session, flush_context, instances):
    if not session.info.get("tenant_scoped"):
        from app.models.audit_log import AuditLog
        from app.models.control import Control
        for item in session.new.union(session.dirty).union(session.deleted):
            if isinstance(item, TenantMixin):
                identity_audit = session.info.get("identity_scope") and isinstance(item, AuditLog) and item in session.new
                identity_seed = (session.info.get("identity_scope") and isinstance(item, Control) and item in session.new
                                 and item.organization_id == session.info.get("seed_organization_id") and item.organization_id is not None)
                if not identity_audit and not identity_seed:
                    raise RuntimeError("Tenant-owned data requires a tenant-scoped session")
        return
    organization_id = session.info.get("organization_id")
    if not organization_id:
        raise RuntimeError("Tenant-scoped session requires an organization")
    for item in session.new:
        if isinstance(item, TenantMixin):
            if item.organization_id not in (None, organization_id):
                raise HTTPException(403, "Cross-organization write rejected")
            item.organization_id = organization_id
    for item in session.dirty.union(session.deleted):
        if isinstance(item, TenantMixin) and (item.organization_id != organization_id or inspect(item).attrs.organization_id.history.has_changes()):
            raise HTTPException(403, "Cross-organization write rejected")


def init_db():
    # Startup never creates or migrates tables in an existing database.
    inspector = inspect(engine)
    if not inspector.has_table("alembic_version"):
        raise RuntimeError("Database requires migration: run 'alembic upgrade head' after backing it up")
    with engine.connect() as conn:
        revision = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one_or_none()
    if revision != "0001_phase2":
        raise RuntimeError("Database schema is not at the required migration revision")


def get_db_session(organization_id: str):
    if not organization_id:
        raise ValueError("Organization is required")
    db = SessionLocal()
    db.info.update(tenant_scoped=True, organization_id=organization_id, role="admin")
    return db
