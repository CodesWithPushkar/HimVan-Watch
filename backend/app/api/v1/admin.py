"""Admin endpoints: boundaries, threshold proposals, suppression zones, jobs, YAML config."""
from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from backend.app.core.config import get_config_hash, get_configs
from backend.app.core.security import require_roles
from backend.app.db.session import get_db
from backend.app.models.tables import AdminUnit, SuppressionZone, ThresholdProposal, User
from backend.app.schemas.common import ThresholdDecisionRequest
from backend.pipelines.registry import get_runner

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/config")
def view_config(user: User = Depends(require_roles("admin", "officer"))) -> dict[str, Any]:
    return {"config_hash": get_config_hash(), "configs": get_configs()}


@router.post("/boundaries")
async def upload_boundaries(
    file: UploadFile = File(...),
    level: str = "forest_division",
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "officer")),
) -> dict[str, Any]:
    raw = await file.read()
    try:
        payload = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid GeoJSON: {exc}")
    features = payload.get("features") if isinstance(payload, dict) else None
    if not isinstance(features, list):
        raise HTTPException(status_code=400, detail="Expected GeoJSON FeatureCollection")

    inserted = 0
    for feat in features:
        props = feat.get("properties") or {}
        geom = feat.get("geometry")
        name = str(props.get("name") or props.get("NAME") or f"{level}_{inserted + 1}")
        if geom:
            db.add(AdminUnit(level=level, name=name, geom=geom))
            inserted += 1
    db.commit()
    return {"inserted": inserted, "level": level}


@router.get("/threshold-proposals")
def list_threshold_proposals(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "officer")),
) -> dict[str, Any]:
    rows = db.query(ThresholdProposal).order_by(ThresholdProposal.id.desc()).all()
    return {
        "items": [
            {
                "id": r.id,
                "created_at": r.created_at.isoformat(),
                "params": r.params,
                "rationale": r.rationale,
                "status": r.status,
                "decided_by": r.decided_by,
            }
            for r in rows
        ]
    }


@router.post("/threshold-proposals/{proposal_id}")
def decide_threshold_proposal(
    proposal_id: int,
    payload: ThresholdDecisionRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    row = db.get(ThresholdProposal, proposal_id)
    if not row:
        raise HTTPException(status_code=404, detail="Proposal not found")
    row.status = payload.decision
    row.decided_by = user.id
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "status": row.status,
        "decided_by": row.decided_by,
        "params": row.params,
    }


@router.get("/suppression-zones")
def list_suppression_zones(db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = db.query(SuppressionZone).order_by(SuppressionZone.id.desc()).all()
    return {
        "items": [
            {
                "id": r.id,
                "reason": r.reason,
                "created_from_alert": r.created_from_alert,
                "approved_by": r.approved_by,
                "expires_at": r.expires_at.isoformat() if r.expires_at else None,
                "geom": r.geom,
            }
            for r in rows
        ]
    }


@router.post("/jobs/{name}/run")
def trigger_job(
    name: str,
    with_deps: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "officer")),
) -> dict[str, Any]:
    runner = get_runner()
    if name not in runner.jobs:
        raise HTTPException(status_code=404, detail=f"Unknown job: {name}")
    runs = runner.run_job(db, name, with_deps=with_deps)
    return {
        "runs": [
            {
                "id": r.id,
                "job": r.job,
                "status": r.status,
                "stats": r.stats,
                "started_at": r.started_at.isoformat(),
                "finished_at": r.finished_at.isoformat() if r.finished_at else None,
            }
            for r in runs
        ]
    }
