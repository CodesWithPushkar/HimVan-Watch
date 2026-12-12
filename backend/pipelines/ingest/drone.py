"""Phase 6 optional Drone ODM / CHM helper (CHM = DSM - DTM)."""
from __future__ import annotations

import numpy as np


def compute_canopy_height_model(dsm: np.ndarray, dtm: np.ndarray) -> dict:
    """Compute Canopy Height Model (CHM = DSM - DTM) statistics for regeneration/verification."""
    chm = np.maximum(0.0, dsm.astype(np.float32) - dtm.astype(np.float32))
    return {
        "mean_canopy_m": round(float(np.nanmean(chm)), 2),
        "p90_canopy_m": round(float(np.nanpercentile(chm, 90)), 2),
        "canopy_cover_gt2m_pct": round(float(np.mean(chm >= 2.0) * 100.0), 1),
    }
