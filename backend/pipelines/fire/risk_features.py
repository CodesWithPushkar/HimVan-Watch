"""Module M3: 1 km forest cell feature builder for Uttarakhand Fire Risk Forecast."""
from __future__ import annotations

import math
from datetime import date
from typing import Any

import numpy as np
import pandas as pd

FEATURE_COLS = [
    "elevation_m",
    "slope_deg",
    "aspect_sin",
    "aspect_cos",
    "pine_likely",
    "dist_road_km",
    "dist_settlement_km",
    "protected_flag",
    "tmax_c",
    "rh_min",
    "wind_max_kmh",
    "vpd_kpa",
    "rain_7d_mm",
    "days_since_rain",
    "fwi",
    "ndmi_anomaly",
    "fire_hist_30d",
    "doy_sin",
    "doy_cos",
    "month",
]


def build_uttarakhand_1km_grid(step_deg: float = 0.08) -> list[dict[str, Any]]:
    """Generate ~1 km-style Uttarakhand forest monitoring grid cells for demo/local inference."""
    # Pilot + state coverage (bounded for fast local training/inference)
    cells: list[dict[str, Any]] = []
    cid = 1000
    lat = 28.95
    while lat <= 31.25:
        lon = 77.75
        while lon <= 80.75:
            # Skip high Himalayan perpetual snow zone (>3500m proxy in NE)
            elev = 450.0 + max(0.0, (lat - 28.9) * 950.0 + (lon - 77.7) * 350.0)
            if elev <= 2800.0:
                pine_likely = 1.0 if 800.0 <= elev <= 1900.0 else 0.0
                slope = min(48.0, 8.0 + (elev / 90.0))
                cells.append(
                    {
                        "cell_id": cid,
                        "lat": round(lat, 4),
                        "lon": round(lon, 4),
                        "elevation_m": round(elev, 1),
                        "slope_deg": round(slope, 1),
                        "aspect_sin": round(math.sin((cid % 360) * math.pi / 180.0), 4),
                        "aspect_cos": round(math.cos((cid % 360) * math.pi / 180.0), 4),
                        "pine_likely": pine_likely,
                        "dist_road_km": round(0.4 + (cid % 7) * 0.45, 2),
                        "dist_settlement_km": round(0.8 + (cid % 9) * 0.5, 2),
                        "protected_flag": 1.0 if (78.68 <= lon <= 79.18 and 29.42 <= lat <= 29.74) or (77.88 <= lon <= 78.36 and 29.92 <= lat <= 30.24) else 0.0,
                    }
                )
                cid += 1
            lon += step_deg
        lat += step_deg
    return cells


def assemble_features_for_date(cells: list[dict[str, Any]], valid_date: date, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed + valid_date.toordinal())
    doy = valid_date.timetuple().tm_yday
    doy_sin = math.sin(2 * math.pi * doy / 365.25)
    doy_cos = math.cos(2 * math.pi * doy / 365.25)
    month = valid_date.month
    fire_season_boost = 1.0 if month in (3, 4, 5, 6) else (0.45 if month in (2, 10, 11) else 0.1)

    rows = []
    for c in cells:
        tmax = 26.0 + 7.5 * fire_season_boost - (c["elevation_m"] - 600.0) * 0.004 + float(rng.normal(0, 1.5))
        rh_min = max(12.0, 52.0 - 24.0 * fire_season_boost + float(rng.normal(0, 5.0)))
        wind_max = max(4.0, 14.0 + 6.0 * fire_season_boost + float(rng.normal(0, 3.0)))
        es = 0.6108 * math.exp((17.27 * tmax) / (tmax + 237.3))
        vpd = max(0.2, es * (1.0 - rh_min / 100.0))
        rain_7d = max(0.0, (25.0 if month in (7, 8, 9) else 2.5) + float(rng.normal(0, 2.0)))
        days_since = max(0, int(18 * fire_season_boost + rng.integers(-4, 6)))
        fwi = max(1.0, (vpd * 9.0 + wind_max * 0.7 + days_since * 0.6 - rain_7d * 0.8))
        ndmi_anom = round(-0.18 * fire_season_boost + float(rng.normal(0, 0.06)), 3)
        fire_hist = int(c["pine_likely"] * fire_season_boost > 0.5 and rng.random() < 0.25)

        rows.append(
            {
                **c,
                "valid_date": valid_date.isoformat(),
                "year": valid_date.year,
                "tmax_c": round(tmax, 2),
                "rh_min": round(rh_min, 1),
                "wind_max_kmh": round(wind_max, 1),
                "vpd_kpa": round(vpd, 3),
                "rain_7d_mm": round(rain_7d, 1),
                "days_since_rain": days_since,
                "fwi": round(fwi, 2),
                "ndmi_anomaly": ndmi_anom,
                "fire_hist_30d": fire_hist,
                "doy_sin": round(doy_sin, 4),
                "doy_cos": round(doy_cos, 4),
                "month": month,
            }
        )
    return pd.DataFrame(rows)


def build_synthetic_historical_training_set(n_days: int = 36) -> pd.DataFrame:
    """Create multi-year temporal + spatial training table matching §12 schema."""
    cells = build_uttarakhand_1km_grid(step_deg=0.14)
    rng = np.random.default_rng(1234)
    frames = []
    sample_dates = [
        date(2021, 4, 10), date(2021, 5, 12), date(2021, 8, 15),
        date(2022, 4, 14), date(2022, 5, 20), date(2022, 11, 5),
        date(2023, 4, 18), date(2023, 5, 16), date(2023, 9, 10),
        date(2024, 4, 22), date(2024, 5, 18), date(2024, 5, 28),
    ]
    for d in sample_dates[:max(4, min(len(sample_dates), n_days))]:
        df = assemble_features_for_date(cells, d, seed=d.toordinal())
        # Physical risk logit driven by pine fuel, FWI, VPD, wind, dry anomaly, road access
        logit = (
            -4.2
            + 1.35 * df["pine_likely"]
            + 0.055 * df["fwi"]
            + 0.45 * df["vpd_kpa"]
            - 2.2 * df["ndmi_anomaly"]
            + 0.8 * df["fire_hist_30d"]
            - 0.25 * df["dist_road_km"]
        )
        prob = 1.0 / (1.0 + np.exp(-logit))
        df["label"] = (rng.random(len(df)) < prob).astype(int)
        frames.append(df)
    return pd.concat(frames, ignore_index=True)
