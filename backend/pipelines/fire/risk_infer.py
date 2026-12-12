"""Module M3: Daily fire risk inference over 1 km forest cells with top-3 factor reasons & conformal bounds."""
from __future__ import annotations

import pickle
from datetime import date, datetime, timezone
from typing import Any

import numpy as np
from shapely.geometry import box, mapping
from sqlalchemy.orm import Session

from backend.app.core.config import get_configs
from backend.app.models.tables import FireRiskCell
from backend.pipelines.fire.risk_features import FEATURE_COLS, assemble_features_for_date, build_uttarakhand_1km_grid
from backend.pipelines.fire.risk_train import MODEL_DIR, human_factor_name, train_fire_risk_model
from backend.pipelines.runner import JobContext
from backend.pipelines.watermarks import set_watermark


def run_risk_inference(ctx: JobContext) -> dict[str, Any]:
    artifact = MODEL_DIR / "fire_risk_champion.pkl"
    if not artifact.is_file():
        train_fire_risk_model(ctx.db)

    with artifact.open("rb") as fh:
        bundle = pickle.load(fh)
    model = bundle["model"]
    calibrator = bundle["calibrator"]
    halfwidth = float(bundle.get("uncertainty_halfwidth", 0.08))
    importances = model.feature_importances_
    top_idx = np.argsort(-importances)

    cells = build_uttarakhand_1km_grid(step_deg=0.14)
    horizons = [int(h) for h in get_configs().get("fire", {}).get("risk_m3", {}).get("horizons_d", [1, 2, 3])]
    today = datetime.now(timezone.utc).date()

    db: Session = ctx.db
    inserted = 0
    for h_d in horizons:
        target_date = date.fromordinal(today.toordinal() + h_d)
        df = assemble_features_for_date(cells, target_date)
        raw_probs = model.predict_proba(df[FEATURE_COLS])[:, 1]
        cal_probs = np.clip(calibrator.transform(raw_probs), 0.01, 0.99)

        for i, row in df.iterrows():
            risk_val = round(float(cal_probs[i]), 3)
            factors = [
                human_factor_name(FEATURE_COLS[idx], float(row[FEATURE_COLS[idx]]))
                for idx in top_idx[:3]
            ]
            lon, lat = float(row["lon"]), float(row["lat"])
            poly = mapping(box(lon - 0.06, lat - 0.06, lon + 0.06, lat + 0.06))
            existing = db.get(FireRiskCell, {"cell_id": int(row["cell_id"]), "valid_date": today, "horizon_d": h_d})
            if existing is None:
                db.add(
                    FireRiskCell(
                        cell_id=int(row["cell_id"]),
                        valid_date=today,
                        horizon_d=h_d,
                        risk=risk_val,
                        uncertainty=halfwidth,
                        top_factors={"reasons": factors, "label": f"Risk {round(risk_val * 100)}% (±{round(halfwidth * 100)}%)"},
                        geom=poly,
                    )
                )
                inserted += 1
            else:
                existing.risk = risk_val
                existing.uncertainty = halfwidth
                existing.top_factors = {"reasons": factors, "label": f"Risk {round(risk_val * 100)}% (±{round(halfwidth * 100)}%)"}
    db.commit()
    set_watermark(db, "fire_risk_infer", "last_date", today.isoformat())
    return {"valid_date": today.isoformat(), "horizons": horizons, "cells_written": len(cells) * len(horizons), "inserted": inserted}
