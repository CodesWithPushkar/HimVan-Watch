"""Module M4 Stage 2a: Transparent cause rules (fire, landslide, felling, agri_clearing, other)."""
from __future__ import annotations

from typing import Any

from backend.app.core.config import get_configs


def classify_disturbance_cause_rules(features: dict[str, Any]) -> tuple[str, dict[str, float], float, list[str]]:
    """Classify disturbance cause with normalized probabilities, confidence, and human reasons."""
    cfg = get_configs().get("degradation", {}).get("stage2_causes", {})
    aoi_monsoon = set(get_configs().get("aoi", {}).get("terrain_rules", {}).get("monsoon_months", [6, 7, 8, 9]))

    area_ha = float(features.get("area_ha", 0.5))
    slope_deg = float(features.get("slope_deg", 15.0))
    elongation = float(features.get("elongation", 1.5))
    bsi_change = float(features.get("bsi_change", 0.05))
    rain_3d = float(features.get("rain_3d_mm", 0.0))
    dist_road_m = float(features.get("dist_road_m", 400.0))
    dist_settlement_m = float(features.get("dist_settlement_m", 800.0))
    cropland_adj = float(features.get("cropland_adjacency", 0.0))
    firms_overlap = bool(features.get("firms_overlap", False))
    dnbr = float(features.get("dnbr", 0.0))
    month = int(features.get("month", 5))

    scores = {"fire": 0.05, "landslide": 0.05, "felling": 0.10, "agri_clearing": 0.05, "other": 0.10}
    reasons: list[str] = []

    if firms_overlap or dnbr > float(cfg.get("fire_dnbr_handoff", 0.27)):
        scores["fire"] += 0.85
        reasons.append("FIRMS hotspot overlap or high dNBR burn signal")

    if (
        month in aoi_monsoon
        and slope_deg > float(cfg.get("landslide_min_slope_deg", 25.0))
        and (elongation >= 2.2 or rain_3d >= float(cfg.get("landslide_rain_3d_mm", 50.0)) or bsi_change > 0.15)
    ):
        scores["landslide"] += 0.78
        reasons.append(f"Monsoon steep-slope ({slope_deg:.0f}°) elongated bare-soil scar")

    if (
        float(cfg.get("felling_min_area_ha", 0.1)) <= area_ha <= float(cfg.get("felling_max_area_ha", 5.0))
        and dist_road_m <= float(cfg.get("felling_max_road_dist_m", 500.0))
        and not firms_overlap
    ):
        scores["felling"] += 0.72
        reasons.append(f"Canopy loss ({area_ha:.2f} ha) within {dist_road_m:.0f} m of road with no fire signal")

    if cropland_adj >= 0.35 or dist_settlement_m < float(cfg.get("agri_max_settlement_dist_m", 300.0)):
        scores["agri_clearing"] += 0.55
        reasons.append(f"Adjacent to cropland/settlement ({dist_settlement_m:.0f} m)")

    total = sum(scores.values())
    probs = {k: round(v / total, 3) for k, v in scores.items()}
    best_cause = max(probs, key=lambda k: probs[k])
    confidence = round(probs[best_cause], 3)
    if not reasons:
        reasons.append("Spectral canopy drop without strong road/fire/monsoon signature")
    return best_cause, probs, confidence, reasons
