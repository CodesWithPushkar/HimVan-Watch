"""KPIs, trends, model registry, and demo notification feed endpoints."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from statistics import median
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.core.config import get_config_hash, get_settings
from backend.app.db.session import get_db
from backend.app.models.tables import Alert, Disturbance, FireEvent, ModelRegistry, NotificationLog

router = APIRouter(tags=["stats"])


@router.get("/stats/kpis")
def get_kpis(db: Session = Depends(get_db)) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    since_24h = now - timedelta(hours=24)
    since_30d = now - timedelta(days=30)

    active_fires = db.query(FireEvent).filter(FireEvent.status == "active").count()

    alerts = db.query(Alert).all()
    new_alerts_24h = 0
    verified_true = 0
    verified_total = 0
    ack_hours: list[float] = []

    for a in alerts:
        created = a.created_at.replace(tzinfo=timezone.utc) if a.created_at.tzinfo is None else a.created_at
        if created >= since_24h:
            new_alerts_24h += 1
        if a.status in ("verified_true", "actioned", "closed"):
            verified_true += 1
            verified_total += 1
        elif a.status == "verified_false":
            verified_total += 1
        if a.acknowledged_at is not None:
            ack = a.acknowledged_at.replace(tzinfo=timezone.utc) if a.acknowledged_at.tzinfo is None else a.acknowledged_at
            ack_hours.append(max(0.0, (ack - created).total_seconds() / 3600.0))

    suspected_loss_ha_30d = sum(
        float(d.area_ha or 0.0)
        for d in db.query(Disturbance).filter(Disturbance.last_confirmed >= since_30d.date()).all()
        if d.status != "verified_false"
    )

    verified_rate = round(verified_true / verified_total, 3) if verified_total else None
    median_verify_h = round(median(ack_hours), 2) if ack_hours else None

    return {
        "as_of": now.isoformat(),
        "demo_mode": get_settings().demo_mode,
        "config_hash": get_config_hash(),
        "active_fires": active_fires,
        "new_alerts_24h": new_alerts_24h,
        "suspected_loss_ha_30d": round(suspected_loss_ha_30d, 2),
        "verified_true_rate": verified_rate,
        "verified_sample_size": verified_total,
        "median_verification_hours": median_verify_h,
        "total_alerts": len(alerts),
    }


@router.get("/stats/trends")
def get_trends(db: Session = Depends(get_db)) -> dict[str, Any]:
    alerts = db.query(Alert).order_by(Alert.created_at.asc()).all()
    by_day: dict[str, dict[str, int]] = {}
    by_division: dict[str, dict[str, int]] = {}

    for a in alerts:
        day = a.created_at.date().isoformat()
        bucket = by_day.setdefault(day, {"fire": 0, "felling": 0, "regen": 0, "total": 0})
        bucket["total"] += 1
        if a.type == "fire":
            bucket["fire"] += 1
        elif a.type in ("felling", "degradation"):
            bucket["felling"] += 1
        else:
            bucket["regen"] += 1

        div_key = f"division_{a.division_id or 0}"
        dbucket = by_division.setdefault(div_key, {"total": 0, "verified_true": 0, "verified_false": 0, "pending": 0})
        dbucket["total"] += 1
        if a.status in ("verified_true", "actioned", "closed"):
            dbucket["verified_true"] += 1
        elif a.status == "verified_false":
            dbucket["verified_false"] += 1
        else:
            dbucket["pending"] += 1

    return {
        "daily_alerts": [{"date": k, **v} for k, v in sorted(by_day.items())],
        "by_division": [{"division": k, **v} for k, v in sorted(by_division.items())],
    }


@router.get("/stats/models")
def get_models(db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = db.query(ModelRegistry).order_by(ModelRegistry.trained_at.desc()).all()
    return {
        "models": [
            {
                "id": r.id,
                "name": r.name,
                "version": r.version,
                "trained_at": r.trained_at.isoformat(),
                "metrics": r.metrics or {},
                "status": r.status,
                "artifact_url": r.artifact_url,
            }
            for r in rows
        ]
    }


@router.get("/notifications")
def list_notifications(limit: int = 30, db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = db.query(NotificationLog).order_by(NotificationLog.id.desc()).limit(limit).all()
    return {
        "items": [
            {
                "id": r.id,
                "created_at": r.created_at.isoformat(),
                "channel": r.channel,
                "recipient": r.recipient,
                "alert_id": r.alert_id,
                "language": r.language,
                "message": r.message,
                "meta": r.meta or {},
            }
            for r in rows
        ]
    }
