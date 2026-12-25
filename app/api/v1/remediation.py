from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.models.control import Control
from app.models.evidence import Evidence
from app.models.finding import Finding
from app.models.remediation import Remediation
from app.services.audit_service import AuditService
from pydantic import BaseModel, ConfigDict
from typing import Literal
from app.repositories.finding_repository import FindingRepository
from app.services.remediation_service import RemediationService

router = APIRouter()


class TaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["OPEN", "IN_PROGRESS", "COMPLETED"]


@router.get("/remediation/tasks")
def list_tasks(db: Session = Depends(get_db)):
    rows = db.query(Remediation).join(Finding, Finding.id == Remediation.finding_id).all()
    return [{"id": task.id, "finding_id": task.finding_id, "status": task.status,
             "explanation": task.explanation, "recommended_steps": task.recommended_steps} for task in rows]


@router.patch("/remediation/tasks/{task_id}")
def update_task(task_id: str, payload: TaskUpdate, db: Session = Depends(get_db)):
    task = db.query(Remediation).filter(Remediation.id == task_id).first()
    if task is None:
        raise HTTPException(404, "Remediation task not found")
    # User-scoped Finding queries are additionally restricted to assignments.
    finding = db.query(Finding).filter(Finding.id == task.finding_id).first()
    if finding is None:
        raise HTTPException(404, "Remediation task not found")
    task.status = payload.status
    db.commit()
    AuditService(db).log_event("REMEDIATION_STATUS_CHANGED", "REMEDIATION", task.id, {"status": task.status})
    return {"id": task.id, "status": task.status}


@router.post("/remediation/findings/{finding_id}")
def generate_grounded_remediation(finding_id: str, db: Session = Depends(get_db)):
    finding = FindingRepository(db).get_by_id(finding_id)
    if not finding:
        raise HTTPException(status_code=404, detail="Finding not found")
    control = db.query(Control).filter(Control.control_id == finding.control_id).first()
    evidence = db.query(Evidence).filter(Evidence.asset_identifier == finding.asset_identifier).order_by(Evidence.collected_at.desc()).first()
    if control is None:
        raise HTTPException(status_code=404, detail="Control not found")
    result = RemediationService(db).generate_grounded_remediation(finding, control, evidence)
    return {"finding_id": finding_id, "remediation": result}


@router.post("/remediation/actions/{finding_id}")
def execute_action(finding_id: str, payload: dict, db: Session = Depends(get_db)):
    finding = FindingRepository(db).get_by_id(finding_id)
    if not finding:
        raise HTTPException(status_code=404, detail="Finding not found")
    action = payload.get("action")
    if not action:
        raise HTTPException(status_code=400, detail="Action is required")
    result = RemediationService(db).execute_allowlisted_action(finding, action)
    return result
