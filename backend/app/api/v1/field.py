"""Field PWA multipart report submission endpoint."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from backend.app.core.security import require_roles
from backend.app.db.session import get_db
from backend.app.models.tables import Alert, AlertEvent, Disturbance, FieldReport, User
from backend.app.services.storage import get_storage

router = APIRouter(tags=["field"])


@router.post("/field/reports")
async def submit_field_report(
    alert_id: int = Form(...),
    verdict: str = Form(...),
    cause: str | None = Form(default=None),
    notes: str | None = Form(default=None),
    lat: float | None = Form(default=None),
    lon: float | None = Form(default=None),
    photo: Optional[UploadFile] = File(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "officer", "ranger")),
) -> dict[str, Any]:
    if verdict not in ("verified_true", "verified_false", "actioned", "closed"):
        raise HTTPException(status_code=400, detail="Invalid verdict")
    alert = db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    photos: list[str] = []
    if photo is not None:
        raw = await photo.read()
        key = f"field_photos/alert_{alert_id}/{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}_{photo.filename or 'photo.jpg'}"
        uri = get_storage().put_bytes(key, raw)
        photos.append(uri)

    now = datetime.now(timezone.utc)
    alert.status = verdict
    if not alert.acknowledged_at:
        alert.acknowledged_at = now
    alert.updated_at = now

    if alert.ref_table == "disturbances":
        dist = db.get(Disturbance, alert.ref_id)
        if dist:
            dist.status = verdict
            if cause:
                dist.cause = cause

    report = FieldReport(
        alert_id=alert.id,
        user_id=user.id,
        verdict=verdict,
        cause=cause,
        notes=notes,
        photos=photos,
        lat=lat,
        lon=lon,
        created_at=now,
    )
    db.add(report)
    db.add(
        AlertEvent(
            alert_id=alert.id,
            at=now,
            actor=user.email,
            action=f"field_report_{verdict}",
            detail={"cause": cause, "notes": notes, "photos": photos, "lat": lat, "lon": lon},
        )
    )
    db.commit()
    db.refresh(report)
    return {"report_id": report.id, "alert_id": alert.id, "status": alert.status, "photos": photos}
