"""Champion / Challenger model retraining with strict promotion gate & rollback (§4.5)."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from backend.app.core.config import get_configs
from backend.app.models.tables import FieldReport, ModelRegistry
from backend.pipelines.degradation.classifier_train import train_degradation_classifier
from backend.pipelines.runner import JobContext


def run_champion_challenger_cycle(db: Session, force: bool = False) -> dict[str, Any]:
    cfg = get_configs().get("automation", {}).get("retraining", {})
    min_labels = int(cfg.get("min_new_field_labels", 25))
    min_gain = float(cfg.get("promote_require_precision_k_gain", 0.0))
    max_brier_deg = float(cfg.get("promote_max_brier_degradation", 0.0))

    label_count = db.query(FieldReport).count()
    if not force and label_count < min_labels:
        # Train baseline champion if none exists yet
        champ = db.query(ModelRegistry).filter(ModelRegistry.name == "degradation_cls", ModelRegistry.status == "champion").first()
        if champ is None:
            res = train_degradation_classifier(db, as_challenger=False)
            return {"action": "initialized_champion", "label_count": label_count, **res}
        return {"action": "skipped_insufficient_labels", "label_count": label_count, "required": min_labels}

    champ = db.query(ModelRegistry).filter(ModelRegistry.name == "degradation_cls", ModelRegistry.status == "champion").first()
    if champ is None:
        champ_res = train_degradation_classifier(db, as_challenger=False)
        champ = db.get(ModelRegistry, champ_res["registry_id"])

    chall_res = train_degradation_classifier(db, as_challenger=True)
    chall = db.get(ModelRegistry, chall_res["registry_id"])
    assert champ is not None and chall is not None

    c_pk = float((champ.metrics or {}).get("precision_at_10", 0.0))
    n_pk = float((chall.metrics or {}).get("precision_at_10", 0.0))
    c_br = float((champ.metrics or {}).get("brier_score", 1.0))
    n_br = float((chall.metrics or {}).get("brier_score", 1.0))

    promoted = (n_pk >= c_pk + min_gain) and (n_br <= c_br + max_brier_deg)
    if promoted:
        champ.status = "retired"
        chall.status = "champion"
        reason = f"Promoted challenger {chall.version}: precision@10 {c_pk:.3f}->{n_pk:.3f}, brier {c_br:.3f}->{n_br:.3f}"
    else:
        chall.status = "retired"
        reason = f"Kept champion {champ.version}: challenger {chall.version} did not beat gate (p@10 {n_pk:.3f} vs {c_pk:.3f}, brier {n_br:.3f} vs {c_br:.3f})"

    db.commit()
    return {
        "action": "promoted" if promoted else "kept_champion",
        "reason": reason,
        "champion_version": chall.version if promoted else champ.version,
        "challenger_version": chall.version,
        "champion_metrics": champ.metrics,
        "challenger_metrics": chall.metrics,
    }


def rollback_model(db: Session, model_name: str = "degradation_cls") -> dict[str, Any]:
    """One-click rollback to most recent retired model."""
    champ = db.query(ModelRegistry).filter(ModelRegistry.name == model_name, ModelRegistry.status == "champion").first()
    prev = (
        db.query(ModelRegistry)
        .filter(ModelRegistry.name == model_name, ModelRegistry.status == "retired")
        .order_by(ModelRegistry.trained_at.desc(), ModelRegistry.id.desc())
        .first()
    )
    if not prev:
        return {"rolled_back": False, "reason": "No previous retired model available"}
    if champ:
        champ.status = "retired"
    prev.status = "champion"
    db.commit()
    return {"rolled_back": True, "active_champion": prev.version}


def run_retrain_cycle(ctx: JobContext) -> dict[str, Any]:
    return run_champion_challenger_cycle(ctx.db, force=bool(ctx.params.get("force", False)))
