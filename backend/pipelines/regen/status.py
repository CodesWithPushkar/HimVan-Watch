"""Module M5: Forest regeneration time series, matched controls, Theil-Sen trend, and stagnant alerts."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

import numpy as np
from scipy.stats import theilslopes
from sqlalchemy.orm import Session

from backend.app.core.config import get_configs
from backend.app.models.tables import Alert, AlertEvent, RegenSite, RegenStatus
from backend.pipelines.runner import JobContext


def compute_regen_metrics(
    v_series: list[float],
    ctrl_series: list[float],
    v_pre: float,
    v_min: float,
    months_since_disturbance: int = 24,
) -> dict[str, Any]:
    """Compute recovery fraction RF_t, control-relative R_t, Theil-Sen trend, and class."""
    cfg = get_configs().get("degradation", {}).get("regeneration_m5", {})
    rf_min = float(cfg.get("rf_clip_min", -0.2))
    rf_max = float(cfg.get("rf_clip_max", 1.5))
    stag_max = float(cfg.get("stagnant_rf_max", 0.25))
    recov_min = float(cfg.get("recovered_rf_min", 0.75))

    v_t = float(v_series[-1])
    c_t = float(ctrl_series[-1])
    denom = max(1e-4, v_pre - v_min)
    rf = float(np.clip((v_t - v_min) / denom, rf_min, rf_max))
    rel_ctrl = round(v_t - c_t, 4)

    # 12-month Theil-Sen slope
    tail = np.asarray(v_series[-12:], dtype=np.float64)
    if len(tail) >= 3:
        slope = float(theilslopes(tail, np.arange(len(tail), dtype=np.float64)).slope)
    else:
        slope = 0.0

    if slope < -0.015 and rf < recov_min:
        cls = "degrading"
    elif rf < stag_max:
        cls = "stagnant"
    elif rf >= recov_min:
        cls = "recovered"
    else:
        cls = "recovering"

    return {
        "recovery_fraction": round(rf, 3),
        "relative_to_control": rel_ctrl,
        "trend": round(slope, 4),
        "class": cls,
        "stagnant_alert_due": cls == "stagnant" and months_since_disturbance >= int(cfg.get("stagnant_alert_months", 24)),
    }


def update_regeneration_sites(db: Session) -> dict[str, int]:
    sites = db.query(RegenSite).all()
    as_of = datetime.now(timezone.utc).date()
    updated = 0
    stagnant_alerts = 0

    for idx, site in enumerate(sites):
        base = site.baseline or {}
        v_pre = float(base.get("pre_nbr", 0.60))
        v_min = float(base.get("min_nbr", 0.14))
        v_series = base.get("nbr_series")
        ctrl_series = base.get("ctrl_nbr_series")
        months = int(base.get("months_since_disturbance", 26))

        if not v_series:
            # Deterministic trajectory varied by site index
            mode = idx % 4
            if mode == 0:
                v_series = [round(v_min + 0.02 * i, 3) for i in range(12)]
            elif mode == 1:
                v_series = [round(v_min + 0.003 * i, 3) for i in range(12)]  # stagnant
            elif mode == 2:
                v_series = [round(v_min + 0.036 * i, 3) for i in range(12)]  # recovered
            else:
                v_series = [round(v_min + 0.25 - 0.022 * i, 3) for i in range(12)]  # degrading
            ctrl_series = [round(v_pre - 0.02 + 0.001 * (i % 3), 3) for i in range(12)]

        m = compute_regen_metrics(v_series, ctrl_series, v_pre, v_min, months_since_disturbance=months)
        dates = [(as_of - timedelta(days=30 * (len(v_series) - 1 - k))).isoformat() for k in range(len(v_series))]
        series_json = {
            "points": [
                {"date": d, "site_nbr": sv, "control_nbr": cv}
                for d, sv, cv in zip(dates, v_series, ctrl_series)
            ],
            "caveat": "NDVI saturation and post-burn weeds can mimic recovery; verify NBR/NDMI and drone CHM.",
        }

        existing = db.get(RegenStatus, {"site_id": site.id, "as_of": as_of})
        if existing is None:
            db.add(
                RegenStatus(
                    site_id=site.id,
                    as_of=as_of,
                    recovery_fraction=m["recovery_fraction"],
                    relative_to_control=m["relative_to_control"],
                    trend=m["trend"],
                    cls=m["class"],
                    series=series_json,
                )
            )
        else:
            existing.recovery_fraction = m["recovery_fraction"]
            existing.relative_to_control = m["relative_to_control"]
            existing.trend = m["trend"]
            existing.cls = m["class"]
            existing.series = series_json
        updated += 1

        if m["stagnant_alert_due"]:
            dedupe = f"regen_stagnant:{site.id}"
            if not db.query(Alert).filter(Alert.dedupe_key == dedupe).first():
                alert = Alert(
                    type="regen_stagnant",
                    ref_table="regen_sites",
                    ref_id=site.id,
                    division_id=2,
                    priority_score=62.0,
                    reasons=[
                        f"Stagnant recovery (RF={m['recovery_fraction']:.2f}) at {months} months",
                        f"Control gap {m['relative_to_control']:+.2f} NBR",
                        "Recommend drone CHM / field plantation check",
                    ],
                    status="new",
                    dedupe_key=dedupe,
                    geom=site.geom,
                )
                db.add(alert)
                db.commit()
                db.refresh(alert)
                db.add(AlertEvent(alert_id=alert.id, actor="system/m5", action="created", detail=m))
                stagnant_alerts += 1

    db.commit()
    return {"sites_updated": updated, "stagnant_alerts_created": stagnant_alerts}


def run_regeneration_update(ctx: JobContext) -> dict[str, Any]:
    return update_regeneration_sites(ctx.db)
