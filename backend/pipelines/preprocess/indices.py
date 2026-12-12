"""Spectral vegetation & burn/soil indices (NDVI, NBR, NDMI, BSI)."""
from __future__ import annotations

import numpy as np

EPS = 1e-6


def _norm_diff(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    denom = a.astype(np.float32) + b.astype(np.float32)
    out = np.full_like(denom, np.nan, dtype=np.float32)
    valid = np.abs(denom) > EPS
    out[valid] = (a[valid] - b[valid]) / denom[valid]
    return out


def compute_indices(
    blue: np.ndarray,
    red: np.ndarray,
    nir: np.ndarray,
    swir1: np.ndarray,
    swir2: np.ndarray,
) -> dict[str, np.ndarray]:
    """Compute NDVI, NBR (primary degradation/fire), NDMI (moisture), and BSI (bare soil)."""
    ndvi = _norm_diff(nir, red)
    nbr = _norm_diff(nir, swir2)
    ndmi = _norm_diff(nir, swir1)

    num_bsi = (swir1.astype(np.float32) + red.astype(np.float32)) - (nir.astype(np.float32) + blue.astype(np.float32))
    den_bsi = (swir1.astype(np.float32) + red.astype(np.float32)) + (nir.astype(np.float32) + blue.astype(np.float32))
    bsi = np.full_like(den_bsi, np.nan, dtype=np.float32)
    valid = np.abs(den_bsi) > EPS
    bsi[valid] = num_bsi[valid] / den_bsi[valid]

    return {"ndvi": ndvi, "nbr": nbr, "ndmi": ndmi, "bsi": bsi}
