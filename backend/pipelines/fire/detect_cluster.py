"""Module M1: DBSCAN haversine fire clustering, event tracking, and event-chained triggers."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
from shapely.geometry import MultiPoint, MultiPolygon, Point, mapping, shape
from sklearn.cluster import DBSCAN
from sqlalchemy.orm import Session

from backend.app.core.config import get_configs
from backend.app.models.tables import (
    AdminUnit,
    Alert,
    AlertEvent,
    FireDetection,
    FireEvent,
    ProtectedArea,
    RegenSite,
)
from backend.pipelines.fire.filters import filter_detections_in_db, haversine_km
from backend.pipelines.runner import JobContext
from backend.pipelines.watermarks import set_watermark

EARTH_RADIUS_KM = 6371.0088


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _hull_multipolygon(points_lonlat: list[tuple[float, float]]) -> dict[str, Any]:
    if len(points_lonlat) == 1:
        poly = Point(points_lonlat[0]).buffer(0.0035)  # ~375 m VIIRS pixel
    elif len(points_lonlat) == 2:
        poly = MultiPoint(points_lonlat).buffer(0.0035)
    else:
        poly = MultiPoint(points_lonlat).convex_hull.buffer(0.0025)
    if poly.geom_type == "Polygon":
        mp = MultiPolygon([poly])
    else:
        mp = poly
    return mapping(mp)


def _division_for_point(db: Session, lon: float, lat: float) -> int | None:
    pt = Point(lon, lat)
    for unit in db.query(AdminUnit).filter(AdminUnit.level == "district").all():
        if unit.geom and shape(unit.geom).contains(pt):
            return unit.id
    return None


def cluster_fire_detections(db: Session, now: datetime | None = None) -> dict[str, Any]:
    """Run M1 filtering + DBSCAN clustering + event lifecycle + event-chained triggers."""
    filter_stats = filter_detections_in_db(db)
    cfg = get_configs().get("fire", {})
    fl_min = float(cfg.get("forest_likelihood", {}).get("min_keep_threshold", 0.25))
    cl_cfg = cfg.get("clustering", {})

    eps_km = float(cl_cfg.get("eps_km", 1.0))
    min_samples = int(cl_cfg.get("min_samples", 1))
    lookback_h = float(cl_cfg.get("lookback_hours", 48))
    merge_gap_h = float(cl_cfg.get("merge_gap_hours", 48))
    match_km = float(cl_cfg.get("match_open_event_km", 2.0))
    large_px = int(cl_cfg.get("large_event_min_pixels", 3))
    active_h = float(cl_cfg.get("active_hours", 24))
    contained_h = float(cl_cfg.get("contained_hours", 72))

    dets = (
        db.query(FireDetection)
        .filter(FireDetection.forest_likelihood >= fl_min)
        .order_by(FireDetection.acq_time.asc())
        .all()
    )
    if not dets:
        return {**filter_stats, "events_created": 0, "events_updated": 0}

    if now is None:
        now = max(_ensure_utc(d.acq_time) for d in dets)

    window_start = now - timedelta(hours=lookback_h)
    recent_dets = [d for d in dets if _ensure_utc(d.acq_time) >= window_start]
    if not recent_dets:
        recent_dets = dets

    coords_rad = np.radians([[d.lat, d.lon] for d in recent_dets])
    labels = DBSCAN(eps=eps_km / EARTH_RADIUS_KM, min_samples=min_samples, metric="haversine").fit_predict(coords_rad)

    clusters: dict[int, list[FireDetection]] = {}
    for det, lbl in zip(recent_dets, labels):
        clusters.setdefault(int(lbl), []).append(det)

    protected_geoms = [shape(p.geom) for p in db.query(ProtectedArea).all() if p.geom]
    all_events = db.query(FireEvent).all()

    created = 0
    updated = 0
    spread_triggered_ids: list[int] = []

    for members in clusters.values():
        first_seen = min(_ensure_utc(m.acq_time) for m in members)
        last_seen = max(_ensure_utc(m.acq_time) for m in members)
        c_lat = sum(m.lat for m in members) / len(members)
        c_lon = sum(m.lon for m in members) / len(members)
        max_frp = max((m.frp or 0.0) for m in members)
        mean_fl = sum((m.forest_likelihood or 0.5) for m in members) / len(members)
        pts = [(m.lon, m.lat) for m in members]
        geom = _hull_multipolygon(pts)

        # Match existing event within match_km & spatio-temporal merge_gap_h (idempotent on replay)
        matched: FireEvent | None = None
        for ev in all_events:
            if not ev.centroid:
                continue
            ev_lon, ev_lat = ev.centroid["coordinates"]
            ev_first = _ensure_utc(ev.first_seen)
            ev_last = _ensure_utc(ev.last_seen)
            gap_ok = (
                first_seen <= ev_last + timedelta(hours=merge_gap_h)
                and last_seen >= ev_first - timedelta(hours=merge_gap_h)
            )
            if haversine_km(c_lat, c_lon, ev_lat, ev_lon) <= match_km and gap_ok:
                matched = ev
                break

        if matched is None:
            size_cls = "large" if len(members) >= large_px else "small"
            ev = FireEvent(
                first_seen=first_seen,
                last_seen=last_seen,
                status="active",
                hotspot_count=len(members),
                max_frp=max_frp,
                forest_likelihood=round(mean_fl, 3),
                size_class=size_cls,
                burned_area_ha=round(len(members) * 14.0, 2),
                geom=geom,
                centroid={"type": "Point", "coordinates": [c_lon, c_lat]},
            )
            db.add(ev)
            db.commit()
            db.refresh(ev)
            all_events.append(ev)
            created += 1
        else:
            ev = matched
            ev.first_seen = min(_ensure_utc(ev.first_seen), first_seen)
            ev.last_seen = max(_ensure_utc(ev.last_seen), last_seen)
            ev.hotspot_count = max(ev.hotspot_count, len(members))
            ev.max_frp = max(ev.max_frp or 0.0, max_frp)
            ev.forest_likelihood = round(mean_fl, 3)
            ev.size_class = "large" if ev.hotspot_count >= large_px else "small"
            ev.burned_area_ha = round(ev.hotspot_count * 14.0, 2)
            ev.geom = geom
            ev.centroid = {"type": "Point", "coordinates": [c_lon, c_lat]}
            db.commit()
            updated += 1

        # Create or refresh alert
        in_protected = any(pg.contains(Point(c_lon, c_lat)) for pg in protected_geoms)
        existing_alert = (
            db.query(Alert)
            .filter(Alert.ref_table == "fire_events", Alert.ref_id == ev.id)
            .first()
        )
        if existing_alert is None:
            reasons = [
                f"{ev.hotspot_count} VIIRS thermal hotspots ({ev.size_class})",
                f"Forest likelihood {round((ev.forest_likelihood or 0.5) * 100)}%",
            ]
            if in_protected:
                reasons.append("Inside Protected Area")
            score = min(98.0, 45.0 + ev.hotspot_count * 4.5 + (15.0 if in_protected else 0.0) + (ev.max_frp or 0.0) * 0.3)
            alert = Alert(
                type="fire",
                ref_table="fire_events",
                ref_id=ev.id,
                division_id=_division_for_point(db, c_lon, c_lat),
                priority_score=round(score, 1),
                reasons=reasons,
                status="new",
                dedupe_key=f"fire_event:{ev.id}",
                geom=ev.geom,
            )
            db.add(alert)
            db.commit()
            db.refresh(alert)
            db.add(AlertEvent(alert_id=alert.id, actor="system/m1", action="created", detail={"event_id": ev.id}))
            db.commit()
        else:
            existing_alert.geom = ev.geom
            existing_alert.updated_at = datetime.now(timezone.utc)
            db.commit()

        # Event-chained spread trigger (§4.3): large OR inside protected area
        if ev.status == "active" and (ev.size_class == "large" or in_protected):
            spread_triggered_ids.append(ev.id)

    # Lifecycle updates (active -> contained -> extinct) and auto-create regen_site on extinct
    extinct_created_regen = 0
    for ev in db.query(FireEvent).all():
        age_h = (now - _ensure_utc(ev.last_seen)).total_seconds() / 3600.0
        prev_status = ev.status
        if age_h <= active_h:
            ev.status = "active"
        elif age_h <= contained_h:
            ev.status = "contained"
        else:
            ev.status = "extinct"
        if prev_status != "extinct" and ev.status == "extinct":
            existing_regen = db.query(RegenSite).filter(RegenSite.disturbance_id == ev.id).first()
            if not existing_regen:
                db.add(
                    RegenSite(
                        disturbance_id=ev.id,
                        name=f"Post-Fire Recovery Site #{ev.id}",
                        geom=ev.geom,
                        baseline={"pre_nbr": 0.58, "min_nbr": 0.14, "source": "auto_extinct_fire"},
                    )
                )
                extinct_created_regen += 1
    db.commit()

    # Immediately trigger M2 spread for qualifying active events (§4.3)
    if spread_triggered_ids:
        from backend.pipelines.fire.spread import generate_spread_for_event
        for eid in set(spread_triggered_ids):
            ev_obj = db.get(FireEvent, eid)
            if ev_obj:
                generate_spread_for_event(db, ev_obj)

    return {
        **filter_stats,
        "events_created": created,
        "events_updated": updated,
        "spread_triggered": len(set(spread_triggered_ids)),
        "regen_sites_created": extinct_created_regen,
    }


def run_fire_clustering(ctx: JobContext) -> dict[str, Any]:
    res = cluster_fire_detections(ctx.db)
    set_watermark(ctx.db, "fire_cluster", "last_run", datetime.now(timezone.utc).isoformat())
    return res
