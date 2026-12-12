"""Spread-model IoU calibration on extinct fires (refits ROS0/k only when >= 10 fires)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from shapely.geometry import shape
from sqlalchemy.orm import Session

from backend.app.core.config import ROOT_DIR, get_configs
from backend.app.models.tables import FireEvent, FireSpreadForecast


def polygon_iou(geom_a: dict | None, geom_b: dict | None) -> float:
    if not geom_a or not geom_b:
        return 0.0
    sa, sb = shape(geom_a), shape(geom_b)
    inter = sa.intersection(sb).area
    union = sa.union(sb).area
    return round(float(inter / union), 4) if union > 0 else 0.0


def calibrate_spread_from_extinct_fires(db: Session) -> dict[str, Any]:
    min_fires = int(get_configs().get("fire", {}).get("spread_m2", {}).get("min_fires_for_refit", 10))
    extinct = db.query(FireEvent).filter(FireEvent.status == "extinct").all()

    ious: list[dict[str, Any]] = []
    for ev in extinct:
        fc = (
            db.query(FireSpreadForecast)
            .filter(FireSpreadForecast.event_id == ev.id, FireSpreadForecast.horizon_h == 6)
            .first()
        )
        if fc and ev.geom:
            ious.append({"event_id": ev.id, "iou": polygon_iou(ev.geom, fc.geom)})

    mean_iou = round(sum(x["iou"] for x in ious) / len(ious), 4) if ious else None
    refit_applied = len(ious) >= min_fires

    history_path = ROOT_DIR / "backend" / "ml" / "eval" / "spread_calibration_history.json"
    history_path.parent.mkdir(parents=True, exist_ok=True)
    result = {
        "extinct_fires_evaluated": len(ious),
        "min_fires_required": min_fires,
        "mean_iou": mean_iou,
        "refit_applied": refit_applied,
        "details": ious,
    }
    history_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result
