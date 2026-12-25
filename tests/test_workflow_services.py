from datetime import datetime, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models.control import Control
from app.models.evidence import Evidence
from app.models.evaluation import Evaluation
from app.models.mapping import EvidenceControlMapping
from app.services.drift_service import DriftService
from app.services.finding_service import FindingService
from app.services.mapping_service import MappingService


def test_structured_mapping_evaluation_finding_and_drift():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        control = Control(control_id="T-1", name="MFA", description="MFA", framework="NIST", category="USER", severity="high", rule_definition={"field":"mfa", "operator":"equals", "expected":True}, active=True)
        evidence = Evidence(source_type="USER", source_name="test", asset_identifier="alice", evidence_type="USER_SECURITY_CONFIGURATION", raw_data={"mfa":False}, normalized_data={"subject_type":"USER", "attributes":{"mfa":False}}, evidence_hash="test", processing_status="PENDING")
        db.add_all([control, evidence]); db.commit()
        mapping = MappingService(db)
        assert len(mapping.persist_mappings(evidence, [control])) == 1
        assert len(mapping.persist_mappings(evidence, [control])) == 1
        assert db.query(EvidenceControlMapping).count() == 1
        assert mapping.get_mapped_controls(evidence.id) == [control]
        old = Evaluation(control_id="T-1", evidence_id=evidence.id, asset_identifier="alice", status="PASS", reason="ok", evaluation_snapshot={}, evaluated_at=datetime.utcnow()-timedelta(minutes=1))
        new = Evaluation(control_id="T-1", evidence_id=evidence.id, asset_identifier="alice", status="FAIL", reason="failed", evaluation_snapshot={}, evaluated_at=datetime.utcnow())
        db.add_all([old, new]); db.commit()
        findings = FindingService(db)
        first = findings.create_or_update_for_evaluation(new)
        assert first.severity == "high"
        assert findings.create_or_update_for_evaluation(new).id == first.id
        drift = DriftService(db)
        assert drift.detect(new).id == drift.detect(new).id
    engine.dispose()
