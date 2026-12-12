"""Module M4 Stage 1 polygon clean-up."""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy import ndimage as ndi
from shapely.geometry import MultiPolygon, Polygon, box, mapping, shape
from shapely.ops import unary_union

from backend.app.core.config import get_configs


def extract_candidate_polygons(
    candidate_mask: np.ndarray,
    high_conf_mask: np.ndarray,
    origin_lon: float,
    origin_lat: float,
    pixel_size_m: float = 10.0,
    suppression_geoms: list[Any] | None = None,
) -> list[dict[str, Any]]:
    """Apply 3x3 morphological opening, min-area filter, 30m merge, simplify, and suppression check."""
    cfg = get_configs().get("degradation", {}).get("stage1", {})
    op_size = int(cfg.get("morph_opening_size", 3))
    min_ha = float(cfg.get("min_area_ha", 0.10))
    min_ha_high = float(cfg.get("min_area_high_conf_ha", 0.05))
    merge_m = float(cfg.get("merge_distance_m", 30.0))
    simplify_m = float(cfg.get("simplify_tolerance_m", 2.0))

    opened = ndi.binary_opening(candidate_mask.astype(bool), structure=np.ones((op_size, op_size), dtype=bool))
    labels, n_comp = ndi.label(opened)
    if n_comp == 0:
        return []

    px_area_ha = (pixel_size_m * pixel_size_m) / 10000.0
    m_per_deg_lat = 111195.0
    m_per_deg_lon = 111195.0 * max(0.2, math.cos(math.radians(origin_lat)))
    px_lon = pixel_size_m / m_per_deg_lon
    px_lat = pixel_size_m / m_per_deg_lat

    polys: list[tuple[Polygon, float, bool]] = []
    for lbl in range(1, n_comp + 1):
        comp = labels == lbl
        px_count = int(comp.sum())
        area_ha = px_count * px_area_ha
        is_high = bool((comp & high_conf_mask).any())
        req_ha = min_ha_high if is_high else min_ha
        if area_ha < req_ha:
            continue

        ys, xs = np.where(comp)
        r0, r1 = int(ys.min()), int(ys.max()) + 1
        c0, c1 = int(xs.min()), int(xs.max()) + 1
        # Build accurate polygon envelope in WGS84
        poly = box(
            origin_lon + c0 * px_lon,
            origin_lat - r1 * px_lat,
            origin_lon + c1 * px_lon,
            origin_lat - r0 * px_lat,
        )
        polys.append((poly, area_ha, is_high))

    if not polys:
        return []

    # Merge polygons within merge_distance_m
    merge_deg = merge_m / m_per_deg_lat
    simplify_deg = simplify_m / m_per_deg_lat
    merged = unary_union([p.buffer(merge_deg / 2.0) for p, _, _ in polys]).buffer(-merge_deg / 2.0)

    geoms = list(merged.geoms) if merged.geom_type == "MultiPolygon" else [merged]
    supp = suppression_geoms or []
    results: list[dict[str, Any]] = []
    for g in geoms:
        if g.is_empty:
            continue
        sg = g.simplify(simplify_deg, preserve_topology=True)
        if any(sz.intersects(sg) for sz in supp):
            continue
        minx, miny, maxx, maxy = sg.bounds
        w_m = (maxx - minx) * m_per_deg_lon
        h_m = (maxy - miny) * m_per_deg_lat
        area_ha = round((sg.area * m_per_deg_lon * m_per_deg_lat) / 10000.0, 3)
        elongation = round(max(w_m, h_m) / max(1.0, min(w_m, h_m)), 2)
        mp = MultiPolygon([sg]) if sg.geom_type == "Polygon" else sg
        results.append(
            {
                "geom": mapping(mp),
                "area_ha": max(0.05, area_ha),
                "elongation": elongation,
            }
        )
    return results
