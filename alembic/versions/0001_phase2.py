"""Add identity and quarantine legacy tenant-owned records.

Revision ID: 0001_phase2
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_phase2"
down_revision = None
branch_labels = None
depends_on = None

TENANT_TABLES = ("assets", "audit_logs", "controls", "drift", "evaluations", "evidence", "findings", "frameworks", "framework_controls", "jobs", "mappings", "remediations")


def upgrade():
    from app.db.base import Base
    import app.models  # noqa: F401
    bind = op.get_bind()
    # First create new identity tables and any tables absent from an old database.
    Base.metadata.create_all(bind=bind)
    inspector = sa.inspect(bind)
    for table in TENANT_TABLES:
        columns = {item["name"] for item in inspector.get_columns(table)}
        if "organization_id" not in columns:
            # NULL is intentional: records remain inaccessible until an operator
            # explicitly establishes ownership in a separate audited process.
            op.add_column(table, sa.Column("organization_id", sa.String(36), nullable=True))
            op.create_index(f"ix_{table}_organization_id", table, ["organization_id"])
    columns = {item["name"] for item in sa.inspect(bind).get_columns("findings")}
    if "assigned_user_id" not in columns:
        op.add_column("findings", sa.Column("assigned_user_id", sa.String(36), nullable=True))
        op.create_index("ix_findings_assigned_user_id", "findings", ["assigned_user_id"])
    columns = {item["name"] for item in sa.inspect(bind).get_columns("remediations")}
    if "status" not in columns:
        op.add_column("remediations", sa.Column("status", sa.String(32), nullable=False, server_default="OPEN"))
    indexes = sa.inspect(bind).get_indexes("controls")
    for index in indexes:
        if index.get("unique") and index.get("column_names") == ["control_id"]:
            op.drop_index(index["name"], table_name="controls")
    indexes = sa.inspect(bind).get_indexes("controls")
    if not any(index.get("column_names") == ["control_id"] for index in indexes):
        op.create_index("ix_controls_control_id", "controls", ["control_id"])
    if not any(index.get("name") == "ux_control_org_code" for index in sa.inspect(bind).get_indexes("controls")):
        op.create_index("ux_control_org_code", "controls", ["organization_id", "control_id"], unique=True)


def downgrade():
    raise RuntimeError("Downgrade is not supported: restore a verified backup to avoid data loss")
