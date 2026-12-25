import os
import sqlite3
import subprocess
import sys


def test_legacy_migration_preserves_and_quarantines_existing_records(tmp_path):
    database = tmp_path / "legacy.db"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE controls (id VARCHAR(36) PRIMARY KEY, control_id VARCHAR(64) NOT NULL)")
        connection.execute("CREATE UNIQUE INDEX ix_controls_control_id ON controls (control_id)")
        connection.execute("INSERT INTO controls (id, control_id) VALUES ('legacy-control', 'LEGACY-1')")
    env = {**os.environ, "DATABASE_URL": "sqlite:///" + database.as_posix(), "PYTHONDONTWRITEBYTECODE": "1"}
    result = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], env=env, capture_output=True, text=True, timeout=90)
    assert result.returncode == 0, result.stderr
    with sqlite3.connect(database) as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute("SELECT id, control_id, organization_id FROM controls").fetchall() == [("legacy-control", "LEGACY-1", None)]
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == "0001_phase2"
        assert connection.execute("SELECT count(*) FROM users").fetchone()[0] == 0
