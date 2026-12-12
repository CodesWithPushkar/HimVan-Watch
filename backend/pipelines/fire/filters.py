"""Module M1 hotspot filtering: forest_likelihood (0-1) with human-readable reasons."""
from __future__ import annotations

import math
from datetime import timedelta
from typing import Iterable

from shapely.geometry import Point, shape
from sqlalchemy.orm import Session

from backend.app.core.config import get_configs
from backend.app.models.tables import FireDetection, ProtectedArea, SuppressionZone


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(min(1.0, a)))


def score_forest_likelihood(
    det: FireDetection,
    other_detections: Iterable[FireDetection],
    protected_geoms: list[Any],
    suppression_geoms: list[Any],
    cfg: dict | None = None,
) -> tuple[float, list[str], bool]:
    """Compute forest_likelihood in [0, 1], plain-language reasons, and suppression flag."""
    fl_cfg = (cfg or get_configs().get("fire", {})).get("forest_likelihood", {})
    pt = Point(det.lon, det.lat)

    for sgeom in suppression_geoms:
        if sgeom.contains(pt):
            return 0.0, ["Inside approved suppression zone (recurring non-forest heat source)"], True

    score = float(fl_cfg.get("base_score", 0.50))
    reasons: list[str] = []

    lc = det.landcover
    if lc in (10, 20, 30):
        score += float(fl_cfg.get("tree_shrub_grass_bonus", 0.25))
        reasons.append("Tree/shrub vegetation cover")
    elif lc == 40:
        score += float(fl_cfg.get("cropland_heavy_penalty", -0.35))
        reasons.append("Cropland-dominated pixel (likely agri residue burn)")
    elif lc == 50:
        score += float(fl_cfg.get("builtup_penalty", -0.40))
        reasons.append("Built-up / industrial surface")

    if any(pg.contains(pt) for pg in protected_geoms):
        score += float(fl_cfg.get("protected_area_bonus", 0.20))
        reasons.append("Inside Protected Area / Reserve Forest")

    conf = (det.confidence or "nominal").lower()
    if conf in ("h", "high"):
        score += float(fl_cfg.get("high_conf_bonus", 0.15))
        reasons.append("High VIIRS confidence")
    elif conf in ("l", "low"):
        score += float(fl_cfg.get("low_conf_penalty", -0.20))
        reasons.append("Low VIIRS confidence")
    else:
        score += float(fl_cfg.get("nominal_conf_bonus", 0.05))

    if det.frp is not None and det.frp < float(fl_cfg.get("low_frp_mw_threshold", 1.0)):
        score += float(fl_cfg.get("low_frp_penalty", -0.15))
        reasons.append(f"Low FRP ({det.frp:.1f} MW)")

    rad_km = float(fl_cfg.get("persistence_radius_km", 1.0))
    win_h = float(fl_cfg.get("persistence_window_h", 24))
    has_neighbor = False
    for other in other_detections:
        if other.id == det.id:
            continue
        if abs((other.acq_time - det.acq_time).total_seconds()) <= win_h * 3600:
            if haversine_km(det.lat, det.lon, other.lat, other.lon) <= rad_km:
                has_neighbor = True
                break
    if has_neighbor:
        score += float(fl_cfg.get("persistence_bonus", 0.15))
        reasons.append("Persistent hotspot cluster within 1 km / 24h")

    score = round(max(0.0, min(1.0, score)), 3)
    return score, reasons, False


def filter_detections_in_db(db: Session) -> dict[str, int]:
    protected_geoms = [shape(p.geom) for p in db.query(ProtectedArea).all() if p.geom]
    suppression_geoms = [shape(s.geom) for s in db.query(SuppressionZone).all() if s.geom]
    all_dets = db.query(FireDetection).all()
    cfg = get_configs().get("fire", {})
    min_keep = float(cfg.get("forest_likelihood", {}).get("min_keep_threshold", 0.25))

    kept = 0
    filtered_out = 0
    for d in all_dets:
        score, _reasons, suppressed = score_forest_likelihood(
            d, all_dets, protected_geoms, suppression_geoms, cfg
        )
        d.forest_likelihood = score
        if suppressed or score < min_keep:
            filtered_out += 1
        else:
            kept += 1
    db.commit()
    return {"total": len(all_dets), "kept": kept, "filtered_out": filtered_out}
