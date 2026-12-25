from fastapi import APIRouter
from fastapi import Depends
from app.core.auth import authorize_route

from app.api.v1 import (
    analytics,
    assets,
    audit,
    controls,
    demo,
    drift,
    evidence,
    evaluations,
    findings,
    frameworks,
    health,
    jobs,
    mappings,
    remediation,
    auth,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, tags=["authentication"])
for subrouter, name in [(assets.router, "assets"), (frameworks.router, "frameworks"), (controls.router, "controls"),
                        (evidence.router, "evidence"), (evaluations.router, "evaluations"), (findings.router, "findings"),
                        (drift.router, "drift"), (mappings.router, "mappings"), (remediation.router, "remediation"),
                        (analytics.router, "analytics"), (audit.router, "audit"), (jobs.router, "jobs")]:
    api_router.include_router(subrouter, tags=[name], dependencies=[Depends(authorize_route)])
api_router.include_router(demo.router, prefix="/demo", tags=["demo"], dependencies=[Depends(authorize_route)])
