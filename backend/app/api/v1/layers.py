"""GeoJSON layers and raster tile metadata endpoints."""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.security import get_current_user_optional
from backend.app.db.session import get_db
from backend.app.models.tables import (
    AdminUnit,
    Alert,
    CameraNode,
    Disturbance,
    DroneMission,
    FireDetection,
    FireEvent,
    FireRiskCell,
    FireSpreadForecast,
    ProtectedArea,
    Raster,
    RegenSite,
    RegenStatus,
    SuppressionZone,
    User,
)
from backend.app.api.v1.alerts import _bbox_contains, _coarse_geom
from backend.pipelines.health import source_freshness_summary

router = APIRouter(tags=["layers"])


def _feature(geom: dict[str, Any] | None, props: dict[str, Any], feat_id: Any = None) -> dict[str, Any] | None:
    if not geom:
        return None
    f: dict[str, Any] = {"type": "Feature", "geometry": geom, "properties": props}
    if feat_id is not None:
        f["id"] = feat_id
    return f


@router.get("/layers/tiles/{name}")
def get_layer_tile_config(name: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    settings = get_settings()
    raster = (
        db.query(Raster)
        .filter(Raster.kind == name)
        .order_by(Raster.acquired_at.desc(), Raster.id.desc())
        .first()
    )
    titiler_base = settings.titiler_url.rstrip("/")
    tile_url = None
    if raster and not settings.demo_mode:
        tile_url = (
            f"{titiler_base}/cog/tiles/WebMercatorQuad/{{z}}/{{x}}/{{y}}.png"
            f"?url={raster.path}&colormap_name=viridis&rescale=0,1"
        )
    return {
        "layer": name,
        "demo_mode": settings.demo_mode,
        "tile_url": tile_url,
        "raster": {
            "scene_id": raster.scene_id,
            "acquired_at": raster.acquired_at.isoformat() if raster and raster.acquired_at else None,
            "path": raster.path,
            "meta": raster.meta,
        }
        if raster
        else None,
    }


@router.get("/layers/{name}")
def get_layer_geojson(
    name: str,
    bbox: str | None = None,
    from_ts: str | None = Query(default=None, alias="from"),
    to_ts: str | None = Query(default=None, alias="to"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
) -> dict[str, Any]:
    bbox_tuple: tuple[float, float, float, float] | None = None
    if bbox:
        try:
            parts = tuple(float(p) for p in bbox.split(","))
            if len(parts) == 4:
                bbox_tuple = parts  # type: ignore[assignment]
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid bbox")

    features: list[dict[str, Any]] = []
    if name == "divisions":
        for row in db.query(AdminUnit).all():
            f = _feature(row.geom, {"id": row.id, "name": row.name, "level": row.level, "parent_id": row.parent_id}, row.id)
            if f:
                features.append(f)
    elif name == "protected_areas":
        for row in db.query(ProtectedArea).all():
            f = _feature(row.geom, {"id": row.id, "name": row.name, "category": row.category}, row.id)
            if f:
                features.append(f)
    elif name == "hotspots":
        for row in db.query(FireDetection).order_by(FireDetection.acq_time.desc()).limit(2500).all():
            geom = row.geom or {"type": "Point", "coordinates": [row.lon, row.lat]}
            f = _feature(
                geom,
                {
                    "id": row.id,
                    "source": row.source,
                    "satellite": row.satellite,
                    "acq_time": row.acq_time.isoformat(),
                    "frp": row.frp,
                    "confidence": row.confidence,
                    "forest_likelihood": row.forest_likelihood,
                },
                row.id,
            )
            if f:
                features.append(f)
    elif name == "fire_events":
        for row in db.query(FireEvent).order_by(FireEvent.last_seen.desc()).all():
            geom = row.geom or row.centroid
            f = _feature(
                geom,
                {
                    "id": row.id,
                    "status": row.status,
                    "hotspot_count": row.hotspot_count,
                    "max_frp": row.max_frp,
                    "forest_likelihood": row.forest_likelihood,
                    "size_class": row.size_class,
                    "burned_area_ha": row.burned_area_ha,
                    "first_seen": row.first_seen.isoformat(),
                    "last_seen": row.last_seen.isoformat(),
                },
                row.id,
            )
            if f:
                features.append(f)
    elif name == "fire_spread":
        for row in db.query(FireSpreadForecast).order_by(FireSpreadForecast.issued_at.desc()).limit(100).all():
            f = _feature(
                row.geom,
                {
                    "id": row.id,
                    "event_id": row.event_id,
                    "horizon_h": row.horizon_h,
                    "issued_at": row.issued_at.isoformat(),
                    "assumptions": row.assumptions,
                },
                row.id,
            )
            if f:
                features.append(f)
    elif name == "risk":
        for row in db.query(FireRiskCell).order_by(FireRiskCell.valid_date.desc()).limit(2000).all():
            f = _feature(
                row.geom,
                {
                    "cell_id": row.cell_id,
                    "valid_date": row.valid_date.isoformat(),
                    "horizon_d": row.horizon_d,
                    "risk": row.risk,
                    "uncertainty": row.uncertainty,
                    "top_factors": row.top_factors,
                },
                f"{row.cell_id}_{row.horizon_d}",
            )
            if f:
                features.append(f)
    elif name == "disturbances":
        is_viewer_only = user is None or user.role == "viewer"
        alerts_by_dist = {
            a.ref_id: a
            for a in db.query(Alert).filter(Alert.ref_table == "disturbances").all()
        }
        for row in db.query(Disturbance).order_by(Disturbance.last_confirmed.desc()).all():
            linked = alerts_by_dist.get(row.id)
            redact = is_viewer_only and row.status in ("candidate", "new", "assigned")
            geom = _coarse_geom(row.geom) if redact else row.geom
            f = _feature(
                geom,
                {
                    "id": row.id,
                    "alert_id": linked.id if linked else None,
                    "area_ha": row.area_ha,
                    "confidence": row.confidence,
                    "conf_score": row.conf_score,
                    "cause": row.cause,
                    "cause_probs": row.cause_probs,
                    "uncertainty": row.uncertainty,
                    "status": row.status,
                    "first_detected": row.first_detected.isoformat(),
                    "last_confirmed": row.last_confirmed.isoformat(),
                    "location_redacted": redact,
                },
                row.id,
            )
            if f:
                features.append(f)
    elif name == "regen":
        latest_by_site: dict[int, RegenStatus] = {}
        for st in db.query(RegenStatus).order_by(RegenStatus.as_of.asc()).all():
            latest_by_site[st.site_id] = st
        for row in db.query(RegenSite).all():
            st = latest_by_site.get(row.id)
            f = _feature(
                row.geom,
                {
                    "id": row.id,
                    "name": row.name,
                    "disturbance_id": row.disturbance_id,
                    "class": st.cls if st else "unknown",
                    "recovery_fraction": st.recovery_fraction if st else 0.0,
                    "relative_to_control": st.relative_to_control if st else 0.0,
                    "trend": st.trend if st else 0.0,
                    "as_of": st.as_of.isoformat() if st else None,
                },
                row.id,
            )
            if f:
                features.append(f)
    elif name == "cameras":
        for row in db.query(CameraNode).all():
            f = _feature(
                {"type": "Point", "coordinates": [row.lon, row.lat]},
                {
                    "id": row.id,
                    "name": row.name,
                    "heading_deg": row.heading_deg,
                    "fov_deg": row.fov_deg,
                    "last_detection": row.last_detection,
                },
                row.id,
            )
            if f:
                features.append(f)
    elif name == "drones":
        for row in db.query(DroneMission).all():
            # Point from linked alert or pilot center
            alert = db.get(Alert, row.alert_id) if row.alert_id else None
            geom = (alert.geom if alert else None) or {"type": "Point", "coordinates": [78.15, 30.12]}
            f = _feature(
                geom,
                {
                    "id": row.id,
                    "alert_id": row.alert_id,
                    "captured_at": row.captured_at.isoformat(),
                    "ortho_cog_url": row.ortho_cog_url,
                    "dsm_cog_url": row.dsm_cog_url,
                    "notes": row.notes,
                },
                row.id,
            )
            if f:
                features.append(f)
    elif name == "suppression_zones":
        for row in db.query(SuppressionZone).all():
            f = _feature(row.geom, {"id": row.id, "reason": row.reason, "expires_at": row.expires_at.isoformat() if row.expires_at else None}, row.id)
            if f:
                features.append(f)
    else:
        raise HTTPException(status_code=404, detail=f"Unknown layer: {name}")

    if bbox_tuple:
        features = [f for f in features if _bbox_contains(f.get("geometry"), bbox_tuple)]

    freshness = {s["source"]: s for s in source_freshness_summary(db)}
    return {
        "type": "FeatureCollection",
        "layer": name,
        "count": len(features),
        "freshness": freshness,
        "features": features,
    }
