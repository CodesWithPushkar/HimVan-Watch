"""Regeneration monitoring endpoints."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.models.tables import RegenSite, RegenStatus

router = APIRouter(tags=["regen"])


@router.get("/regen/sites")
def list_regen_sites(db: Session = Depends(get_db)) -> dict[str, Any]:
    latest_by_site: dict[int, RegenStatus] = {}
    for st in db.query(RegenStatus).order_by(RegenStatus.as_of.asc()).all():
        latest_by_site[st.site_id] = st

    items = []
    for s in db.query(RegenSite).all():
        st = latest_by_site.get(s.id)
        items.append(
            {
                "id": s.id,
                "name": s.name,
                "disturbance_id": s.disturbance_id,
                "geom": s.geom,
                "class": st.cls if st else "unknown",
                "recovery_fraction": st.recovery_fraction if st else None,
                "relative_to_control": st.relative_to_control if st else None,
                "trend": st.trend if st else None,
                "as_of": st.as_of.isoformat() if st else None,
            }
        )
    return {"items": items, "count": len(items)}


@router.get("/regen/sites/{site_id}/series")
def get_regen_series(site_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    site = db.get(RegenSite, site_id)
    if not site:
        raise HTTPException(status_code=404, detail="Regen site not found")
    latest = (
        db.query(RegenStatus)
        .filter(RegenStatus.site_id == site_id)
        .order_by(RegenStatus.as_of.desc())
        .first()
    )
    return {
        "site_id": site.id,
        "name": site.name,
        "class": latest.cls if latest else "unknown",
        "recovery_fraction": latest.recovery_fraction if latest else None,
        "relative_to_control": latest.relative_to_control if latest else None,
        "trend": latest.trend if latest else None,
        "series": (latest.series if latest else {}) or {},
    }
