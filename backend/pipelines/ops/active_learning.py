"""Weekly Active Learning queue selector (§4.5): surfaces ~20 uncertain/disagreement alerts."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from backend.app.core.config import get_configs
from backend.app.models.tables import Alert, Disturbance
from backend.pipelines.runner import JobContext


def select_active_learning_alerts(db: Session) -> dict[str, Any]:
    cfg = get_configs().get("automation", {}).get("active_learning", {})
    batch_size = int(cfg.get("weekly_batch_size", 20))
    target_p = float(cfg.get("uncertainty_target_prob", 0.50))

    candidates = db.query(Alert).filter(Alert.status.in_(["new", "assigned"])).all()
    scored: list[tuple[float, Alert]] = []
    for a in candidates:
        uncertainty_score = 0.0
        if a.ref_table == "disturbances":
            d = db.get(Disturbance, a.ref_id)
            if d:
                # High score when conf_score is near 0.5 or single-source optical/radar disagreement
                closeness = 1.0 - min(1.0, abs(float(d.conf_score) - target_p) * 2.0)
                disagree = 0.4 if len(d.sources or []) == 1 else 0.0
                uncertainty_score = closeness + disagree
        else:
            uncertainty_score = 0.25
        scored.append((uncertainty_score, a))

    scored.sort(key=lambda x: -x[0])
    picked_ids: list[int] = []
    for u_score, alert in scored[:batch_size]:
        if u_score < 0.35:
            continue
        reasons = list(alert.reasons or [])
        tag = "Help us learn (high uncertainty)"
        if tag not in reasons:
            reasons.insert(0, tag)
            alert.reasons = reasons
            alert.priority_score = min(99.0, round(alert.priority_score + 8.0, 1))
        picked_ids.append(alert.id)

    db.commit()
    return {"selected_count": len(picked_ids), "alert_ids": picked_ids}


def run_active_learning_selection(ctx: JobContext) -> dict[str, Any]:
    return select_active_learning_alerts(ctx.db)
