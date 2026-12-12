"""Optical Sentinel-2 preprocessing: Baseline 04.00 scaling, SCL masking, and topographic cos_i."""
from __future__ import annotations

import numpy as np

from backend.app.core.config import get_configs


def scale_s2_reflectance(raw: np.ndarray, baseline_offset: float | None = None) -> np.ndarray:
    """Scale Sentinel-2 L2A DN to surface reflectance [0, 1] handling Baseline 04.00 (+1000 offset)."""
    offset = (
        float(baseline_offset)
        if baseline_offset is not None
        else float(get_configs().get("degradation", {}).get("preprocessing", {}).get("s2_baseline_0400_offset", 1000))
    )
    arr = raw.astype(np.float32)
    # Baseline >= 04.00 shifts DN by +1000 before /10000
    if np.nanmedian(arr) > 1000.0:
        arr = arr - offset
    return np.clip(arr / 10000.0, 0.0, 1.0)


def apply_scl_mask(scl: np.ndarray, cfg: dict | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Return `(valid_mask, low_conf_mask)` from Sentinel-2 Scene Classification Layer (SCL)."""
    prep = (cfg or get_configs().get("degradation", {})).get("preprocessing", {})
    drop_classes = list(prep.get("scl_drop_classes", [1, 3, 8, 9, 10, 11]))
    low_conf_classes = list(prep.get("scl_low_conf_classes", [2]))

    invalid = np.isin(scl, drop_classes)
    low_conf = np.isin(scl, low_conf_classes)
    valid = ~invalid
    return valid, low_conf


def compute_illumination_cos_i(
    sun_zenith_deg: float,
    sun_azimuth_deg: float,
    slope_deg: np.ndarray,
    aspect_deg: np.ndarray,
    threshold: float | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute topographic illumination cos_i and shadow low_conf mask (cos_i < 0.3)."""
    th = (
        float(threshold)
        if threshold is not None
        else float(get_configs().get("degradation", {}).get("preprocessing", {}).get("cos_i_low_conf_threshold", 0.30))
    )
    sz = np.radians(sun_zenith_deg)
    saz = np.radians(sun_azimuth_deg)
    slp = np.radians(slope_deg)
    asp = np.radians(aspect_deg)

    cos_i = np.cos(sz) * np.cos(slp) + np.sin(sz) * np.sin(slp) * np.cos(saz - asp)
    low_conf = cos_i < th
    return cos_i.astype(np.float32), low_conf
