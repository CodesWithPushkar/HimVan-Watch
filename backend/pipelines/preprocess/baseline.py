"""Seasonal 3-year DOY median + MAD baseline and optical anomaly z-score."""
from __future__ import annotations

import numpy as np

from backend.app.core.config import get_configs


def compute_seasonal_baseline(stack: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Given historical DOY-window stack (T, H, W), return (median, sigma = max(floor, 1.4826*MAD))."""
    prep = get_configs().get("degradation", {}).get("preprocessing", {})
    mad_scale = float(prep.get("mad_scale_factor", 1.4826))
    sigma_floor = float(prep.get("mad_sigma_floor", 0.03))

    med = np.nanmedian(stack, axis=0).astype(np.float32)
    mad = np.nanmedian(np.abs(stack - med[None, ...]), axis=0).astype(np.float32)
    sigma = np.maximum(sigma_floor, mad_scale * mad).astype(np.float32)
    sigma = np.where(np.isfinite(sigma), sigma, sigma_floor).astype(np.float32)
    return med, sigma


def compute_nbr_zscore(
    nbr_t: np.ndarray,
    baseline_median: np.ndarray,
    baseline_sigma: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Return `(z_score, nbr_drop)` where `z = (NBR_t - median) / sigma` and `drop = median - NBR_t`."""
    z = (nbr_t.astype(np.float32) - baseline_median) / np.maximum(1e-4, baseline_sigma)
    drop = baseline_median - nbr_t.astype(np.float32)
    return z, drop
