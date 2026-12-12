"""Sentinel-1 RTC radar preprocessing: dB clipping, temporal+spatial speckle median, slope weighting."""
from __future__ import annotations

import numpy as np
from scipy.ndimage import median_filter

from backend.app.core.config import get_configs


def preprocess_s1_stack(
    gamma0_linear_stack: np.ndarray,
    slope_deg: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Convert S1 RTC gamma0 to clipped dB [-30, 5], apply 3x3 spatial + temporal median & slope weights.

    Returns `(filtered_db_latest, baseline_median_db, terrain_weight)`.
    """
    s1_cfg = get_configs().get("degradation", {}).get("sentinel1", {})
    aoi_cfg = get_configs().get("aoi", {}).get("terrain_rules", {})
    db_min = float(s1_cfg.get("db_clip_min", -30.0))
    db_max = float(s1_cfg.get("db_clip_max", 5.0))
    k_spatial = int(s1_cfg.get("speckle_spatial_kernel", 3))
    steep_deg = float(aoi_cfg.get("steep_slope_deg", 45.0))
    steep_weight = float(s1_cfg.get("steep_slope_weight", 0.5))

    db_stack = 10.0 * np.log10(np.maximum(gamma0_linear_stack.astype(np.float32), 1e-6))
    db_stack = np.clip(db_stack, db_min, db_max)

    spatial_filtered = np.empty_like(db_stack)
    for t in range(db_stack.shape[0]):
        spatial_filtered[t] = median_filter(db_stack[t], size=k_spatial)

    if spatial_filtered.shape[0] >= 3:
        latest = np.nanmedian(spatial_filtered[-3:], axis=0)
    else:
        latest = spatial_filtered[-1]

    if spatial_filtered.shape[0] > 1:
        baseline = np.nanmedian(spatial_filtered[:-1], axis=0)
    else:
        baseline = latest

    if slope_deg is not None:
        weight = np.where(slope_deg > steep_deg, steep_weight, 1.0).astype(np.float32)
    else:
        weight = np.ones_like(latest, dtype=np.float32)
    return latest.astype(np.float32), baseline.astype(np.float32), weight
