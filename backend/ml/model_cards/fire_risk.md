# Model Card — Fire Risk Forecast (`fire_risk`)

- **Version:** `v1_202612121812`
- **Algorithm:** LightGBM Binary Classifier + Isotonic Calibration + Split-Conformal Uncertainty (`±25.0%`)
- **Features (20):** elevation_m, slope_deg, aspect_sin, aspect_cos, pine_likely, dist_road_km, dist_settlement_km, protected_flag, tmax_c, rh_min, wind_max_kmh, vpd_kpa, rain_7d_mm, days_since_rain, fwi, ndmi_anomaly, fire_hist_30d, doy_sin, doy_cos, month
- **Temporal Split:** Train ≤2022 (1818 rows), Val 2023 (909 rows), Test ≥2024 (909 rows)
- **Metrics (held-out synthetic-historical test):**
  - ROC-AUC: `0.7368`
  - PR-AUC: `0.778`
  - Brier Score: `0.2024` (Climatology baseline: `0.2705`)
  - Capture Rate @ Top 10% Area: `0.1486` (FWI baseline: `0.1377`)
  - Spatial-Block CV AUC (25 km): `0.8521`
- **Limitations:** Trained on bootstrap Uttarakhand grid proxy until multi-year FIRMS+ERA5 archive backfill completes.
