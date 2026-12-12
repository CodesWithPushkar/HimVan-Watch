"""Phase 6 endpoints: edge camera smoke detections & drone missions."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.security import require_roles
from backend.app.db.session import get_db
from backend.app.models.tables import Alert, AlertEvent, CameraNode, DroneMission, User
from backend.app.schemas.common import CameraDetectionRequest, DroneMissionRequest

router = APIRouter(tags=["edge-drone"])


@router.post("/camera/detections")
def ingest_camera_detection(
    payload: CameraDetectionRequest,
    x_camera_key: str = Header(default=""),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    settings = get_settings()
    if x_camera_key != settings.camera_api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid camera API key")

    now = payload.detected_at or datetime.now(timezone.utc)
    cam = db.get(CameraNode, payload.camera_id) if payload.camera_id else None
    if cam is None:
        cam = CameraNode(
            name=payload.camera_name or "Edge Camera",
            lat=payload.lat,
            lon=payload.lon,
            heading_deg=0.0,
            fov_deg=60.0,
        )
        db.add(cam)
        db.commit()
        db.refresh(cam)

    cam.last_detection = {"label": payload.label, "confidence": payload.confidence, "at": now.isoformat()}
    alert = Alert(
        type="fire",
        ref_table="camera_nodes",
        ref_id=cam.id,
        priority_score=round(60.0 + payload.confidence * 30.0, 1),
        reasons=[f"Edge smoke camera '{cam.name}' ({payload.label} {round(payload.confidence * 100)}%)"],
        status="new",
        dedupe_key=f"camera:{cam.id}:{now.strftime('%Y%m%d%H')}",
        geom={"type": "Point", "coordinates": [cam.lon, cam.lat]},
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    db.add(AlertEvent(alert_id=alert.id, actor="edge/camera", action="smoke_detected", detail=cam.last_detection))
    db.commit()
    return {"camera_id": cam.id, "alert_id": alert.id, "status": "recorded"}


@router.post("/drone/missions")
def create_drone_mission(
    payload: DroneMissionRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "officer", "ranger")),
) -> dict[str, Any]:
    mission = DroneMission(
        alert_id=payload.alert_id,
        captured_at=payload.captured_at or datetime.now(timezone.utc),
        ortho_cog_url=payload.ortho_cog_url,
        dsm_cog_url=payload.dsm_cog_url,
        notes=payload.notes,
    )
    db.add(mission)
    db.commit()
    db.refresh(mission)
    return {"id": mission.id, "alert_id": mission.alert_id, "captured_at": mission.captured_at.isoformat()}
