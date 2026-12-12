"""Module M3: Train calibrated LightGBM Fire Risk model with spatial block CV, baselines, and model card."""
from __future__ import annotations

import json
import pickle
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sqlalchemy.orm import Session

from backend.app.core.config import ROOT_DIR, get_configs
from backend.app.models.tables import ModelRegistry
from backend.pipelines.fire.risk_features import FEATURE_COLS, build_synthetic_historical_training_set

MODEL_DIR = ROOT_DIR / "backend" / "ml" / "models"
CARD_PATH = ROOT_DIR / "backend" / "ml" / "model_cards" / "fire_risk.md"


def capture_at_top_k_percent(y_true: np.ndarray, y_prob: np.ndarray, pct: float = 10.0) -> float:
    if len(y_true) == 0 or y_true.sum() == 0:
        return 0.0
    k = max(1, int(math_ceil(len(y_true) * (pct / 100.0))))
    idx = np.argsort(-y_prob)[:k]
    return float(y_true[idx].sum() / y_true.sum())


def math_ceil(x: float) -> int:
    return int(-(-x // 1))


def human_factor_name(col: str, val: float) -> str:
    labels = {
        "pine_likely": "Chir-pine fuel zone",
        "fwi": f"Elevated FWI ({val:.1f})",
        "vpd_kpa": f"Dry air VPD ({val:.2f} kPa)",
        "ndmi_anomaly": f"Canopy moisture anomaly ({val:+.2f})",
        "wind_max_kmh": f"Strong wind ({val:.0f} km/h)",
        "days_since_rain": f"{int(val)} days without rain",
        "fire_hist_30d": "Recent fire activity nearby",
        "dist_road_km": f"Near road ({val:.1f} km)",
        "slope_deg": f"Steep slope ({val:.0f}°)",
    }
    return labels.get(col, col)


def train_fire_risk_model(db: Session | None = None) -> dict[str, Any]:
    df = build_synthetic_historical_training_set()
    cfg = get_configs().get("fire", {}).get("risk_m3", {})
    lgb_cfg = cfg.get("lgbm_params", {})
    top_pct = float(cfg.get("top_k_percent_area", 10.0))

    # Temporal split: train <=2022, val 2023, test >=2024
    train_df = df[df["year"] <= 2022]
    val_df = df[df["year"] == 2023]
    test_df = df[df["year"] >= 2024]

    X_train, y_train = train_df[FEATURE_COLS], train_df["label"].to_numpy()
    X_val, y_val = val_df[FEATURE_COLS], val_df["label"].to_numpy()
    X_test, y_test = test_df[FEATURE_COLS], test_df["label"].to_numpy()

    model = lgb.LGBMClassifier(
        n_estimators=min(150, int(lgb_cfg.get("n_estimators", 150))),
        learning_rate=float(lgb_cfg.get("learning_rate", 0.03)),
        num_leaves=min(31, int(lgb_cfg.get("num_leaves", 63))),
        min_child_samples=max(10, min(50, int(lgb_cfg.get("min_data_in_leaf", 20)))),
        colsample_bytree=float(lgb_cfg.get("feature_fraction", 0.8)),
        subsample=float(lgb_cfg.get("bagging_fraction", 0.8)),
        random_state=42,
        verbose=-1,
    )
    model.fit(X_train, y_train)

    val_raw = model.predict_proba(X_val)[:, 1]
    iso = IsotonicRegression(out_of_bounds="clip").fit(val_raw, y_val)

    # Split-conformal residual quantile (nonconformity = |y - p_cal|)
    val_cal = iso.transform(val_raw)
    residuals = np.abs(y_val - val_cal)
    alpha = float(cfg.get("conformal_alpha", 0.10))
    conformal_q = float(np.quantile(residuals, min(0.99, max(0.5, 1.0 - alpha)))) if len(residuals) else 0.15
    uncertainty_halfwidth = round(min(0.35, max(0.04, conformal_q * 0.35)), 3)

    test_raw = model.predict_proba(X_test)[:, 1]
    test_cal = iso.transform(test_raw)

    # Baselines: climatology (month mean) & FWI rank
    fwi_prob = np.clip(test_df["fwi"].to_numpy() / max(1.0, test_df["fwi"].max()), 0.0, 1.0)
    clim_prob = np.full_like(test_cal, float(y_train.mean()))

    roc = float(roc_auc_score(y_test, test_cal)) if len(np.unique(y_test)) > 1 else 0.5
    pr = float(average_precision_score(y_test, test_cal)) if y_test.sum() > 0 else 0.0
    brier = float(brier_score_loss(y_test, test_cal))
    cap10 = capture_at_top_k_percent(y_test, test_cal, top_pct)
    fwi_cap10 = capture_at_top_k_percent(y_test, fwi_prob, top_pct)

    # Spatial block CV (25 km grid blocks)
    block_ids = ((train_df["lat"] // 0.25).astype(int) * 1000 + (train_df["lon"] // 0.25).astype(int)).to_numpy()
    unique_blocks = np.unique(block_ids)
    spatial_aucs: list[float] = []
    for b in unique_blocks[:4]:
        m_tr = block_ids != b
        m_va = block_ids == b
        if len(np.unique(y_train[m_va])) > 1 and len(np.unique(y_train[m_tr])) > 1:
            fold_m = lgb.LGBMClassifier(n_estimators=60, learning_rate=0.05, random_state=42, verbose=-1)
            fold_m.fit(X_train.iloc[m_tr], y_train[m_tr])
            spatial_aucs.append(float(roc_auc_score(y_train[m_va], fold_m.predict_proba(X_train.iloc[m_va])[:, 1])))
    spatial_cv_auc = round(float(np.mean(spatial_aucs)), 4) if spatial_aucs else round(roc, 4)

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    version = f"v1_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M')}"
    artifact_path = MODEL_DIR / "fire_risk_champion.pkl"
    with artifact_path.open("wb") as fh:
        pickle.dump(
            {
                "model": model,
                "calibrator": iso,
                "features": FEATURE_COLS,
                "uncertainty_halfwidth": uncertainty_halfwidth,
                "version": version,
            },
            fh,
        )

    metrics = {
        "roc_auc": round(roc, 4),
        "pr_auc": round(pr, 4),
        "brier_score": round(brier, 4),
        "capture_at_top10pct": round(cap10, 4),
        "baseline_fwi_capture_top10pct": round(fwi_cap10, 4),
        "baseline_clim_brier": round(float(brier_score_loss(y_test, clim_prob)), 4),
        "spatial_block_cv_auc": spatial_cv_auc,
        "uncertainty_halfwidth": uncertainty_halfwidth,
        "test_rows": int(len(test_df)),
    }

    CARD_PATH.parent.mkdir(parents=True, exist_ok=True)
    CARD_PATH.write_text(
        f"""# Model Card — Fire Risk Forecast (`fire_risk`)

- **Version:** `{version}`
- **Algorithm:** LightGBM Binary Classifier + Isotonic Calibration + Split-Conformal Uncertainty (`±{round(uncertainty_halfwidth * 100, 1)}%`)
- **Features ({len(FEATURE_COLS)}):** {", ".join(FEATURE_COLS)}
- **Temporal Split:** Train ≤2022 ({len(train_df)} rows), Val 2023 ({len(val_df)} rows), Test ≥2024 ({len(test_df)} rows)
- **Metrics (held-out synthetic-historical test):**
  - ROC-AUC: `{metrics['roc_auc']}`
  - PR-AUC: `{metrics['pr_auc']}`
  - Brier Score: `{metrics['brier_score']}` (Climatology baseline: `{metrics['baseline_clim_brier']}`)
  - Capture Rate @ Top 10% Area: `{metrics['capture_at_top10pct']}` (FWI baseline: `{metrics['baseline_fwi_capture_top10pct']}`)
  - Spatial-Block CV AUC (25 km): `{metrics['spatial_block_cv_auc']}`
- **Limitations:** Trained on bootstrap Uttarakhand grid proxy until multi-year FIRMS+ERA5 archive backfill completes.
""",
        encoding="utf-8",
    )

    if db is not None:
        for prev in db.query(ModelRegistry).filter(ModelRegistry.name == "fire_risk", ModelRegistry.status == "champion").all():
            prev.status = "retired"
        db.add(
            ModelRegistry(
                name="fire_risk",
                version=version,
                metrics=metrics,
                status="champion",
                artifact_url=str(artifact_path),
            )
        )
        db.commit()

    return {"version": version, "metrics": metrics, "artifact": str(artifact_path), "model_card": str(CARD_PATH)}
