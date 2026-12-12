"""Comprehensive evaluation & nightly Markdown report generator (§20)."""
from __future__ import annotations

from datetime import datetime, timezone
from statistics import median
from typing import Any

from sqlalchemy.orm import Session

from backend.app.core.config import ROOT_DIR
from backend.app.models.tables import Alert, Disturbance, FieldReport, FireEvent, ModelRegistry, User
from backend.pipelines.fire.calibrate_spread import calibrate_spread_from_extinct_fires

REPORT_PATH = ROOT_DIR / "backend" / "ml" / "eval" / "evaluation_report.md"


def run_evaluation(db: Session) -> dict[str, Any]:
    alerts = db.query(Alert).all()
    reports = db.query(FieldReport).all()
    events = db.query(FireEvent).all()
    dists = db.query(Disturbance).all()
    rangers = db.query(User).filter(User.role == "ranger").count()

    verified_true = sum(1 for r in reports if r.verdict in ("verified_true", "actioned"))
    field_prec = round(verified_true / len(reports), 3) if reports else None

    ack_hours = []
    for a in alerts:
        if a.acknowledged_at and a.created_at:
            c = a.created_at.replace(tzinfo=timezone.utc) if a.created_at.tzinfo is None else a.created_at
            k = a.acknowledged_at.replace(tzinfo=timezone.utc) if a.acknowledged_at.tzinfo is None else a.acknowledged_at
            ack_hours.append(max(0.0, (k - c).total_seconds() / 3600.0))
    med_ack = round(median(ack_hours), 2) if ack_hours else None

    alerts_per_ranger = round(len(alerts) / max(1, rangers), 2)
    spread_cal = calibrate_spread_from_extinct_fires(db)
    models = db.query(ModelRegistry).order_by(ModelRegistry.trained_at.desc()).all()

    lines = [
        "# HimVan Watch — Evaluation Report",
        "",
        f"**Generated UTC:** {datetime.now(timezone.utc).isoformat()}",
        "",
        "## 1. Operational & Alert Metrics",
        f"- **Tracked Fire Events:** {len(events)} (Active: {sum(1 for e in events if e.status == 'active')}, Extinct: {sum(1 for e in events if e.status == 'extinct')})",
        f"- **Degradation Candidates:** {len(dists)}",
        f"- **Total Alerts:** {len(alerts)} | **Alerts per Ranger:** {alerts_per_ranger}",
        f"- **Field Verdicts:** {len(reports)} | **Field Precision (Verified True):** {field_prec if field_prec is not None else 'N/A (awaiting verdicts)'}",
        f"- **Median Acknowledgement Time:** {f'{med_ack} h' if med_ack is not None else 'N/A'}",
        "",
        "## 2. Fire Spread Calibration (M2)",
        f"- **Extinct Fires Evaluated:** {spread_cal['extinct_fires_evaluated']} (Refit threshold: {spread_cal['min_fires_required']})",
        f"- **Mean IoU:** {spread_cal['mean_iou'] if spread_cal['mean_iou'] is not None else 'N/A'} | **Refit Applied:** {spread_cal['refit_applied']}",
        "",
        "## 3. Model Registry (Champion vs Challenger)",
        "| Model | Version | Status | Metrics |",
        "|---|---|---|---|",
    ]
    for m in models:
        lines.append(f"| `{m.name}` | `{m.version}` | **{m.status}** | `{m.metrics}` |")
    if not models:
        lines.append("| *(none)* | — | — | Train M3/M4 models to populate |")

    lines.extend([
        "",
        "## 4. Honest Limitations",
        "- Demo evaluation runs on replayed/seeded Uttarakhand data until live satellite + ranger verdicts accumulate.",
        "- Spread forecasts remain scenario estimates until calibrated on ≥ 10 local extinct fires.",
    ])

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {
        "report_path": str(REPORT_PATH),
        "alerts": len(alerts),
        "events": len(events),
        "field_precision": field_prec,
        "models_count": len(models),
    }


def main() -> int:
    from backend.app.db.session import SessionLocal, init_db
    init_db()
    db = SessionLocal()
    try:
        res = run_evaluation(db)
        print("Evaluation report written:", res)
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
