"""Weekly Drift Monitor (PSI + KS test) & Guard-railed Threshold Proposal generator (§4.5)."""
from __future__ import annotations

from typing import Any

import numpy as np
from scipy.stats import ks_2samp
from sqlalchemy.orm import Session

from backend.app.core.config import get_configs
from backend.app.models.tables import Alert, FieldReport, ThresholdProposal
from backend.pipelines.alerts.notify_telegram import dispatch_notification
from backend.pipelines.runner import JobContext


def compute_psi(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    quantiles = np.linspace(0, 100, bins + 1)
    edges = np.unique(np.percentile(expected, quantiles))
    if len(edges) < 3:
        return 0.0
    exp_cnt, _ = np.histogram(expected, bins=edges)
    act_cnt, _ = np.histogram(actual, bins=edges)
    exp_pct = np.clip(exp_cnt / max(1, exp_cnt.sum()), 1e-4, 1.0)
    act_pct = np.clip(act_cnt / max(1, act_cnt.sum()), 1e-4, 1.0)
    return round(float(np.sum((act_pct - exp_pct) * np.log(act_pct / exp_pct))), 4)


def check_feature_and_volume_drift(
    db: Session,
    baseline_scores: np.ndarray | None = None,
    current_scores: np.ndarray | None = None,
) -> dict[str, Any]:
    d_cfg = get_configs().get("automation", {}).get("drift", {})
    psi_warn = float(d_cfg.get("psi_warn_threshold", 0.25))
    ks_p_warn = float(d_cfg.get("ks_p_warn_threshold", 0.01))

    if baseline_scores is None or current_scores is None:
        scores = np.array([float(a.priority_score) for a in db.query(Alert).all()], dtype=np.float64)
        if len(scores) < 4:
            return {"psi": 0.0, "ks_p": 1.0, "drift_detected": False}
        mid = len(scores) // 2
        baseline_scores, current_scores = scores[:mid], scores[mid:]

    psi = compute_psi(baseline_scores, current_scores)
    ks_res = ks_2samp(baseline_scores, current_scores)
    ks_p = round(float(ks_res.pvalue), 4)
    drifted = psi > psi_warn or ks_p < ks_p_warn

    if drifted:
        dispatch_notification(
            db,
            channel="telegram",
            recipient="admin@demo",
            message=f"[DRIFT WARNING] Alert score PSI={psi:.3f} (thresh {psi_warn}), KS p={ks_p:.4f}. No thresholds auto-modified.",
        )

    return {"psi": psi, "ks_p": ks_p, "drift_detected": drifted}


def generate_threshold_proposal(db: Session) -> dict[str, Any]:
    """Propose (never auto-apply) threshold updates from verified field outcomes."""
    t_cfg = get_configs().get("automation", {}).get("threshold_tuning", {})
    target_prec = float(t_cfg.get("target_precision", 0.60))

    reports = db.query(FieldReport).all()
    if not reports:
        return {"created": False, "reason": "No verified field reports yet"}

    n_true = sum(1 for r in reports if r.verdict in ("verified_true", "actioned"))
    observed_prec = n_true / len(reports)
    cur_z = float(get_configs().get("degradation", {}).get("stage1", {}).get("optical_z_threshold", -3.0))
    proposed_z = round(cur_z - 0.25, 2) if observed_prec < target_prec else round(min(-2.5, cur_z + 0.15), 2)

    proposal = ThresholdProposal(
        params={"optical_z_threshold": proposed_z, "target_precision": target_prec},
        rationale=f"Observed field precision={observed_prec:.2f} over {len(reports)} verdicts vs target {target_prec:.2f}. Proposed z={proposed_z} for admin approval.",
        status="pending",
    )
    db.add(proposal)
    db.commit()
    db.refresh(proposal)
    return {"created": True, "proposal_id": proposal.id, "observed_precision": round(observed_prec, 3), "params": proposal.params}


def run_drift_and_threshold_check(ctx: JobContext) -> dict[str, Any]:
    drift = check_feature_and_volume_drift(ctx.db)
    prop = generate_threshold_proposal(ctx.db)
    return {"drift": drift, "threshold_proposal": prop}
