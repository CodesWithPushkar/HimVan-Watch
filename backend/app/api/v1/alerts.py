"""Alerts workflow, audit timeline, evidence access, and viewer redaction."""
from __future__ import annotations

from datetime import datetime, timezone
import html
from typing import Any, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from pydantic import BaseModel
from backend.app.core.config import get_settings
from backend.app.core.security import get_current_user, get_current_user_optional, require_roles
from backend.app.db.session import get_db
from backend.app.models.tables import Alert, AlertEvent, Disturbance, FieldReport, FireEvent, NotificationLog, User
from backend.app.schemas.common import AssignRequest, VerifyRequest
from backend.app.services.storage import get_storage


class DispatchActionRequest(BaseModel):
    mode: str  # "alert" | "call"
    recipient_name: str
    recipient_phone: str
    message: str

router = APIRouter(tags=["alerts"])


def _coarse_geom(geom: dict[str, Any] | None) -> dict[str, Any] | None:
    """Coarsen unverified felling coordinates (~5 km) for viewer role per spec §18."""
    if not geom:
        return None
    gtype = geom.get("type")
    coords = geom.get("coordinates")
    if gtype == "Point" and isinstance(coords, list) and len(coords) >= 2:
        return {"type": "Point", "coordinates": [round(float(coords[0]) * 20) / 20, round(float(coords[1]) * 20) / 20]}
    # Collapse polygons to coarse centroid point
    pts: list[tuple[float, float]] = []

    def _collect(node: Any) -> None:
        if isinstance(node, list) and len(node) >= 2 and isinstance(node[0], (int, float)):
            pts.append((float(node[0]), float(node[1])))
        elif isinstance(node, list):
            for child in node:
                _collect(child)

    _collect(coords)
    if not pts:
        return None
    lon = sum(p[0] for p in pts) / len(pts)
    lat = sum(p[1] for p in pts) / len(pts)
    return {"type": "Point", "coordinates": [round(lon * 20) / 20, round(lat * 20) / 20]}


def _serialize_alert(alert: Alert, user: User | None, db: Session | None = None) -> dict[str, Any]:
    is_viewer_only = user is None or user.role == "viewer"
    is_unverified_felling = alert.type in ("felling", "degradation") and alert.status in ("new", "assigned")
    redact = is_viewer_only and is_unverified_felling

    geom = _coarse_geom(alert.geom) if redact else alert.geom
    detail_extra: dict[str, Any] = {}
    if db is not None:
        if alert.ref_table == "disturbances":
            dist = db.get(Disturbance, alert.ref_id)
            if dist:
                detail_extra = {
                    "area_ha": dist.area_ha,
                    "confidence": dist.confidence,
                    "conf_score": dist.conf_score,
                    "sources": dist.sources,
                    "cause": dist.cause,
                    "cause_probs": dist.cause_probs,
                    "uncertainty": dist.uncertainty,
                    "scene_ids": dist.scene_ids,
                    "evidence": dist.evidence,
                }
        elif alert.ref_table == "fire_events":
            fe = db.get(FireEvent, alert.ref_id)
            if fe:
                detail_extra = {
                    "area_ha": fe.burned_area_ha,
                    "hotspot_count": fe.hotspot_count,
                    "max_frp": fe.max_frp,
                    "forest_likelihood": fe.forest_likelihood,
                    "size_class": fe.size_class,
                    "fire_status": fe.status,
                    "severity": fe.severity,
                }

    return {
        "id": alert.id,
        "type": alert.type,
        "ref_table": alert.ref_table,
        "ref_id": alert.ref_id,
        "division_id": alert.division_id,
        "priority_score": alert.priority_score,
        "reasons": alert.reasons or [],
        "status": alert.status,
        "assigned_to": alert.assigned_to,
        "escalation_level": alert.escalation_level,
        "acknowledged_at": alert.acknowledged_at.isoformat() if alert.acknowledged_at else None,
        "created_at": alert.created_at.isoformat() if alert.created_at else None,
        "updated_at": alert.updated_at.isoformat() if alert.updated_at else None,
        "evidence_urls": alert.evidence_urls or [],
        "evidence_sha256": alert.evidence_sha256,
        "location_redacted": redact,
        "geom": geom,
        **detail_extra,
    }


def _bbox_contains(geom: dict[str, Any] | None, bbox_vals: tuple[float, float, float, float]) -> bool:
    if not geom:
        return True
    w, s, e, n = bbox_vals
    pts: list[tuple[float, float]] = []

    def _collect(node: Any) -> None:
        if isinstance(node, list) and len(node) >= 2 and isinstance(node[0], (int, float)):
            pts.append((float(node[0]), float(node[1])))
        elif isinstance(node, list):
            for child in node:
                _collect(child)

    _collect(geom.get("coordinates"))
    if not pts:
        return True
    return any(w <= lon <= e and s <= lat <= n for lon, lat in pts)


@router.get("/alerts")
def list_alerts(
    status_filter: str | None = Query(default=None, alias="status"),
    alert_type: str | None = Query(default=None, alias="type"),
    division: int | None = None,
    min_score: float | None = None,
    bbox: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
) -> dict[str, Any]:
    q = db.query(Alert)
    if status_filter:
        q = q.filter(Alert.status == status_filter)
    if alert_type:
        q = q.filter(Alert.type == alert_type)
    if division is not None:
        q = q.filter(Alert.division_id == division)
    elif user and user.role == "ranger" and user.division_id is not None:
        q = q.filter(Alert.division_id == user.division_id)
    if min_score is not None:
        q = q.filter(Alert.priority_score >= min_score)

    rows = q.order_by(Alert.priority_score.desc(), Alert.created_at.desc()).limit(limit).all()

    if bbox:
        try:
            parts = tuple(float(p) for p in bbox.split(","))
            if len(parts) == 4:
                rows = [r for r in rows if _bbox_contains(r.geom, parts)]  # type: ignore[arg-type]
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid bbox; expected west,south,east,north")

    return {"items": [_serialize_alert(r, user, db) for r in rows], "count": len(rows)}


@router.get("/alerts/{alert_id}")
def get_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
) -> dict[str, Any]:
    alert = db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    return _serialize_alert(alert, user, db)


@router.get("/alerts/{alert_id}/timeline")
def get_alert_timeline(alert_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    alert = db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    events = (
        db.query(AlertEvent)
        .filter(AlertEvent.alert_id == alert_id)
        .order_by(AlertEvent.at.asc())
        .all()
    )
    return {
        "alert_id": alert_id,
        "events": [
            {
                "id": ev.id,
                "at": ev.at.isoformat(),
                "actor": ev.actor,
                "action": ev.action,
                "detail": ev.detail or {},
            }
            for ev in events
        ],
    }


@router.post("/alerts/{alert_id}/assign")
def assign_alert(
    alert_id: int,
    payload: AssignRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "officer", "ranger")),
) -> dict[str, Any]:
    alert = db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    target = db.get(User, payload.user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Assignee user not found")

    now = datetime.now(timezone.utc)
    alert.assigned_to = target.id
    if alert.status == "new":
        alert.status = "assigned"
    alert.updated_at = now
    db.add(
        AlertEvent(
            alert_id=alert.id,
            at=now,
            actor=user.email,
            action="assigned",
            detail={"assigned_to": target.id, "assignee_name": target.name},
        )
    )
    db.commit()
    db.refresh(alert)
    return _serialize_alert(alert, user, db)


@router.post("/alerts/{alert_id}/ack")
def acknowledge_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "officer", "ranger")),
) -> dict[str, Any]:
    alert = db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    now = datetime.now(timezone.utc)
    alert.acknowledged_at = alert.acknowledged_at or now
    alert.updated_at = now
    db.add(
        AlertEvent(
            alert_id=alert.id,
            at=now,
            actor=user.email,
            action="acknowledged",
            detail={},
        )
    )
    db.commit()
    db.refresh(alert)
    return _serialize_alert(alert, user, db)


@router.post("/alerts/{alert_id}/verify")
def verify_alert(
    alert_id: int,
    payload: VerifyRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "officer", "ranger")),
) -> dict[str, Any]:
    """Human-in-the-loop verification endpoint (automation boundary enforced)."""
    alert = db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    now = datetime.now(timezone.utc)
    alert.status = payload.verdict
    if not alert.acknowledged_at:
        alert.acknowledged_at = now
    alert.updated_at = now

    if alert.ref_table == "disturbances":
        dist = db.get(Disturbance, alert.ref_id)
        if dist:
            dist.status = payload.verdict
            if payload.cause:
                dist.cause = payload.cause

    db.add(
        FieldReport(
            alert_id=alert.id,
            user_id=user.id,
            verdict=payload.verdict,
            cause=payload.cause,
            notes=payload.notes,
            photos=[],
            created_at=now,
        )
    )
    db.add(
        AlertEvent(
            alert_id=alert.id,
            at=now,
            actor=user.email,
            action=f"human_{payload.verdict}",
            detail={"cause": payload.cause, "notes": payload.notes},
        )
    )
    db.commit()
    db.refresh(alert)
    return _serialize_alert(alert, user, db)


@router.post("/alerts/{alert_id}/dispatch")
def dispatch_alert_or_call(
    alert_id: int,
    payload: DispatchActionRequest,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
) -> dict[str, Any]:
    """Twilio SMS/Voice dispatch hook (real Twilio REST when configured in live mode, clean mock in demo mode)."""
    alert = db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    now = datetime.now(timezone.utc)
    actor = user.email if user else "command-operator@demo"
    settings = get_settings()
    simulated = True
    channel = "twilio_voice_mock" if payload.mode == "call" else "twilio_sms_mock"
    external_sid: str | None = None

    has_twilio = bool(
        not settings.demo_mode
        and settings.twilio_account_sid
        and settings.twilio_auth_token
        and settings.twilio_from_number
    )
    if has_twilio:
        try:
            base = f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}"
            if payload.mode == "call":
                twiml = f"<Response><Say voice='alice'>{html.escape(payload.message)}</Say></Response>"
                r = httpx.post(
                    f"{base}/Calls.json",
                    auth=(settings.twilio_account_sid, settings.twilio_auth_token),
                    data={"To": payload.recipient_phone, "From": settings.twilio_from_number, "Twiml": twiml},
                    timeout=12.0,
                )
                r.raise_for_status()
                channel = "twilio_voice"
            else:
                r = httpx.post(
                    f"{base}/Messages.json",
                    auth=(settings.twilio_account_sid, settings.twilio_auth_token),
                    data={"To": payload.recipient_phone, "From": settings.twilio_from_number, "Body": payload.message},
                    timeout=12.0,
                )
                r.raise_for_status()
                channel = "twilio_sms"
            external_sid = r.json().get("sid")
            simulated = False
        except Exception:
            simulated = True

    log = NotificationLog(
        channel=channel,
        recipient=f"{payload.recipient_name} ({payload.recipient_phone})",
        alert_id=alert.id,
        language="en",
        message=payload.message,
        meta={"mode": payload.mode, "twilio_ready": True, "simulated": simulated, "sid": external_sid},
    )
    db.add(log)
    db.add(
        AlertEvent(
            alert_id=alert.id,
            at=now,
            actor=actor,
            action=f"dispatched_{payload.mode}",
            detail={
                "recipient": payload.recipient_name,
                "phone": payload.recipient_phone,
                "channel": channel,
                "simulated": simulated,
            },
        )
    )
    db.commit()
    return {"status": "dispatched", "channel": channel, "simulated": simulated, "alert_id": alert.id, "at": now.isoformat()}


@router.get("/alerts/{alert_id}/evidence/{filename}")
def download_evidence(alert_id: int, filename: str, db: Session = Depends(get_db)) -> Response:
    alert = db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    safe_name = filename.replace("/", "").replace("\\", "")
    key = f"evidence/alert_{alert_id}/{safe_name}"
    storage = get_storage()
    if not storage.exists(key):
        raise HTTPException(status_code=404, detail="Evidence file not found")
    data = storage.get_bytes(key)
    media = "application/pdf" if safe_name.endswith(".pdf") else "image/png"
    return Response(content=data, media_type=media)
