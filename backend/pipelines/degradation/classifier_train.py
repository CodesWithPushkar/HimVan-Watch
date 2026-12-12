"""Module M4 Stage 2b: Learned LightGBM disturbance & cause classifier trained on field reports."""
from __future__ import annotations

import pickle
from datetime import datetime, timezone
from typing import Any

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score, precision_score, recall_score
from sqlalchemy.orm import Session

from backend.app.core.config import ROOT_DIR
from backend.app.models.tables import Alert, Disturbance, FieldReport, ModelRegistry

MODEL_PATH = ROOT_DIR / "backend" / "ml" / "models" / "degradation_classifier.pkl"
FEATURE_COLS = ["area_ha", "conf_score", "slope_deg", "dist_road_m", "bsi_change", "vh_drop_db", "z_score"]


def precision_at_k(y_true: np.ndarray, y_prob: np.ndarray, k: int = 10) -> float:
    if len(y_true) == 0:
        return 0.0
    top_idx = np.argsort(-y_prob)[: min(k, len(y_true))]
    return float(y_true[top_idx].mean())


def build_training_dataframe(db: Session | None = None) -> pd.DataFrame:
    """Combine field_reports (human overrides) + synthetic/Hansen-style pseudo-labels."""
    rng = np.random.default_rng(77)
    n = 160
    area = rng.uniform(0.08, 4.5, n)
    conf = rng.uniform(0.35, 0.96, n)
    slope = rng.uniform(3.0, 42.0, n)
    dist_road = rng.uniform(20.0, 1800.0, n)
    bsi_chg = rng.uniform(-0.05, 0.35, n)
    vh_drop = rng.uniform(-3.8, -0.4, n)
    z_score = rng.uniform(-6.0, -1.5, n)

    logit = -1.2 + 2.5 * conf - 0.0015 * dist_road - 0.6 * vh_drop - 0.35 * z_score
    y_true = (rng.random(n) < (1.0 / (1.0 + np.exp(-logit)))).astype(int)

    rows = pd.DataFrame(
        {
            "area_ha": area,
            "conf_score": conf,
            "slope_deg": slope,
            "dist_road_m": dist_road,
            "bsi_change": bsi_chg,
            "vh_drop_db": vh_drop,
            "z_score": z_score,
            "label": y_true,
            "weight": np.ones(n),
        }
    )

    if db is not None:
        # Field reports override noisy pseudo-labels with higher sample weight
        reports = db.query(FieldReport).all()
        override_rows = []
        for rep in reports:
            alert = db.get(Alert, rep.alert_id)
            if not alert or alert.ref_table != "disturbances":
                continue
            dist = db.get(Disturbance, alert.ref_id)
            if not dist:
                continue
            override_rows.append(
                {
                    "area_ha": float(dist.area_ha),
                    "conf_score": float(dist.conf_score),
                    "slope_deg": 18.0,
                    "dist_road_m": 250.0,
                    "bsi_change": 0.14,
                    "vh_drop_db": -2.1,
                    "z_score": -3.8,
                    "label": 1 if rep.verdict == "verified_true" else 0,
                    "weight": 3.0,
                }
            )
        if override_rows:
            rows = pd.concat([rows, pd.DataFrame(override_rows)], ignore_index=True)

    return rows


def train_degradation_classifier(db: Session | None = None, as_challenger: bool = False) -> dict[str, Any]:
    df = build_training_dataframe(db)
    split = int(len(df) * 0.75)
    tr, te = df.iloc[:split], df.iloc[split:]

    clf = lgb.LGBMClassifier(n_estimators=80, learning_rate=0.05, num_leaves=15, random_state=42, verbose=-1)
    clf.fit(tr[FEATURE_COLS], tr["label"], sample_weight=tr["weight"])

    probs = clf.predict_proba(te[FEATURE_COLS])[:, 1]
    preds = (probs >= 0.5).astype(int)
    y_te = te["label"].to_numpy()

    brier = float(np.mean((probs - y_te) ** 2))
    metrics = {
        "precision": round(float(precision_score(y_te, preds, zero_division=0)), 4),
        "recall": round(float(recall_score(y_te, preds, zero_division=0)), 4),
        "f1": round(float(f1_score(y_te, preds, zero_division=0)), 4),
        "precision_at_10": round(precision_at_k(y_te, probs, k=10), 4),
        "brier_score": round(brier, 4),
        "train_rows": len(tr),
        "test_rows": len(te),
    }

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
    version = f"deg_{stamp}_{'chall' if as_challenger else 'champ'}"
    out_path = MODEL_PATH if not as_challenger else MODEL_PATH.with_name(f"{version}.pkl")
    with out_path.open("wb") as fh:
        pickle.dump({"model": clf, "features": FEATURE_COLS, "version": version}, fh)

    reg_id = None
    if db is not None:
        status = "challenger" if as_challenger else "champion"
        if not as_challenger:
            for prev in db.query(ModelRegistry).filter(ModelRegistry.name == "degradation_cls", ModelRegistry.status == "champion").all():
                prev.status = "retired"
        reg = ModelRegistry(
            name="degradation_cls",
            version=version,
            metrics=metrics,
            status=status,
            artifact_url=str(out_path),
        )
        db.add(reg)
        db.commit()
        db.refresh(reg)
        reg_id = reg.id

    return {"version": version, "registry_id": reg_id, "metrics": metrics, "artifact": str(out_path)}
