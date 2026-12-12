"""Degradation & illegal felling endpoints."""
from __future__ import annotations

from datetime import date
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.api.v1.alerts import _coarse_geom
from backend.app.core.security import get_current_user_optional
from backend.app.db.session import get_db
from backend.app.models.tables import Alert, Disturbance, User
from backend.pipelines.alerts.evidence import generate_evidence_pack

router = APIRouter(tags=["degradation"])


@router.get("/degradation")
def list_degradation(
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    conf: str | None = None,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
) -> dict[str, Any]:
    q = db.query(Disturbance)
    if from_date:
        q = q.filter(Disturbance.last_confirmed >= from_date)
    if to_date:
        q = q.filter(Disturbance.first_detected <= to_date)
    if conf:
        q = q.filter(Disturbance.confidence == conf)

    is_viewer_only = user is None or user.role == "viewer"
    rows = q.order_by(Disturbance.last_confirmed.desc()).all()
    items = []
    for r in rows:
        redact = is_viewer_only and r.status in ("candidate", "new", "assigned")
        items.append(
            {
                "id": r.id,
                "first_detected": r.first_detected.isoformat(),
                "last_confirmed": r.last_confirmed.isoformat(),
                "area_ha": r.area_ha,
                "confidence": r.confidence,
                "conf_score": r.conf_score,
                "sources": r.sources,
                "cause": r.cause,
                "cause_probs": r.cause_probs,
                "uncertainty": r.uncertainty,
                "scene_ids": r.scene_ids,
                "status": r.status,
                "location_redacted": redact,
                "geom": _coarse_geom(r.geom) if redact else r.geom,
            }
        )
    return {"items": items, "count": len(items)}


@router.get("/degradation/{dist_id}/evidence")
def get_degradation_evidence(dist_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    dist = db.get(Disturbance, dist_id)
    if not dist:
        raise HTTPException(status_code=404, detail="Disturbance not found")
    alert = db.query(Alert).filter(Alert.ref_table == "disturbances", Alert.ref_id == dist_id).first()
    if alert and not alert.evidence_sha256:
        generate_evidence_pack(db, alert)
    return {
        "disturbance_id": dist.id,
        "alert_id": alert.id if alert else None,
        "scene_ids": dist.scene_ids or [],
        "evidence": dist.evidence or {},
        "evidence_urls": alert.evidence_urls if alert else [],
        "evidence_sha256": alert.evidence_sha256 if alert else None,
    }
