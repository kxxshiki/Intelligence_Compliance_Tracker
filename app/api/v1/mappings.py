from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.models.evidence import Evidence
from app.models.control import Control
from app.models.mapping import EvidenceControlMapping

router = APIRouter()


@router.get("/mappings/evidence/{evidence_id}")
def list_mappings_for_evidence(evidence_id: str, db: Session = Depends(get_db)):
    evidence = db.query(Evidence).filter(Evidence.id == evidence_id).first()
    if evidence is None:
        raise HTTPException(status_code=404, detail="Evidence not found")
    rows = (db.query(EvidenceControlMapping, Control)
            .join(Control, Control.id == EvidenceControlMapping.control_id)
            .filter(EvidenceControlMapping.evidence_id == evidence_id).all())
    return [{
        "control_id": control.control_id,
        "name": control.name,
        "category": control.category,
        "description": control.description,
        "status": mapping.mapping_status,
    } for mapping, control in rows]
