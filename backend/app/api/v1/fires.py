"""Fire events, spread forecasts, hotspots, and fire risk endpoints."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.models.tables import FireDetection, FireEvent, FireRiskCell, FireSpreadForecast

router = APIRouter(tags=["fires"])


@router.get("/fires/events")
def list_fire_events(active: bool | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    q = db.query(FireEvent)
    if active is True:
        q = q.filter(FireEvent.status == "active")
    elif active is False:
        q = q.filter(FireEvent.status != "active")
    rows = q.order_by(FireEvent.last_seen.desc()).all()
    return {
        "items": [
            {
                "id": r.id,
                "first_seen": r.first_seen.isoformat(),
                "last_seen": r.last_seen.isoformat(),
                "status": r.status,
                "hotspot_count": r.hotspot_count,
                "max_frp": r.max_frp,
                "forest_likelihood": r.forest_likelihood,
                "size_class": r.size_class,
                "burned_area_ha": r.burned_area_ha,
                "severity": r.severity,
                "geom": r.geom,
                "centroid": r.centroid,
            }
            for r in rows
        ]
    }


@router.get("/fires/events/{event_id}")
def get_fire_event(event_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    ev = db.get(FireEvent, event_id)
    if not ev:
        raise HTTPException(status_code=404, detail="Fire event not found")
    return {
        "id": ev.id,
        "first_seen": ev.first_seen.isoformat(),
        "last_seen": ev.last_seen.isoformat(),
        "status": ev.status,
        "hotspot_count": ev.hotspot_count,
        "max_frp": ev.max_frp,
        "forest_likelihood": ev.forest_likelihood,
        "size_class": ev.size_class,
        "burned_area_ha": ev.burned_area_ha,
        "severity": ev.severity,
        "geom": ev.geom,
        "centroid": ev.centroid,
    }


@router.get("/fires/events/{event_id}/spread")
def get_fire_spread(event_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    ev = db.get(FireEvent, event_id)
    if not ev:
        raise HTTPException(status_code=404, detail="Fire event not found")
    rows = (
        db.query(FireSpreadForecast)
        .filter(FireSpreadForecast.event_id == event_id)
        .order_by(FireSpreadForecast.horizon_h.asc())
        .all()
    )
    return {
        "event_id": event_id,
        "disclaimer": "Scenario estimate, not a certainty.",
        "isochrones": [
            {
                "id": r.id,
                "horizon_h": r.horizon_h,
                "issued_at": r.issued_at.isoformat(),
                "assumptions": r.assumptions,
                "geom": r.geom,
            }
            for r in rows
        ],
    }


@router.get("/fires/hotspots")
def list_hotspots(
    from_ts: str | None = Query(default=None, alias="from"),
    to_ts: str | None = Query(default=None, alias="to"),
    limit: int = Query(default=1000, ge=1, le=5000),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    q = db.query(FireDetection)
    if from_ts:
        q = q.filter(FireDetection.acq_time >= datetime.fromisoformat(from_ts.replace("Z", "+00:00")))
    if to_ts:
        q = q.filter(FireDetection.acq_time <= datetime.fromisoformat(to_ts.replace("Z", "+00:00")))
    rows = q.order_by(FireDetection.acq_time.desc()).limit(limit).all()
    return {
        "items": [
            {
                "id": r.id,
                "source": r.source,
                "satellite": r.satellite,
                "acq_time": r.acq_time.isoformat(),
                "lat": r.lat,
                "lon": r.lon,
                "frp": r.frp,
                "confidence": r.confidence,
                "forest_likelihood": r.forest_likelihood,
                "landcover": r.landcover,
            }
            for r in rows
        ]
    }


@router.get("/risk")
def get_risk_forecast(horizon: int = Query(default=1, ge=1, le=3), db: Session = Depends(get_db)) -> dict[str, Any]:
    latest = db.query(FireRiskCell).order_by(FireRiskCell.valid_date.desc()).first()
    if not latest:
        return {"valid_date": None, "horizon_d": horizon, "items": []}
    rows = (
        db.query(FireRiskCell)
        .filter(FireRiskCell.valid_date == latest.valid_date, FireRiskCell.horizon_d == horizon)
        .order_by(FireRiskCell.risk.desc())
        .all()
    )
    return {
        "valid_date": latest.valid_date.isoformat(),
        "horizon_d": horizon,
        "items": [
            {
                "cell_id": r.cell_id,
                "risk": r.risk,
                "uncertainty": r.uncertainty,
                "top_factors": r.top_factors,
                "geom": r.geom,
            }
            for r in rows
        ],
    }


@router.get("/risk/cell/{cell_id}")
def get_risk_cell(cell_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = (
        db.query(FireRiskCell)
        .filter(FireRiskCell.cell_id == cell_id)
        .order_by(FireRiskCell.valid_date.desc(), FireRiskCell.horizon_d.asc())
        .all()
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Risk cell not found")
    return {
        "cell_id": cell_id,
        "forecasts": [
            {
                "valid_date": r.valid_date.isoformat(),
                "horizon_d": r.horizon_d,
                "risk": r.risk,
                "uncertainty": r.uncertainty,
                "top_factors": r.top_factors,
            }
            for r in rows
        ],
    }
