"""Alert Priority Scoring Engine (§17.1): score = 100 * sum(w_i * c_i) with EN/HI top-3 reasons."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from shapely.geometry import shape
from sqlalchemy.orm import Session

from backend.app.core.config import get_configs
from backend.app.models.tables import Alert, Disturbance, FireEvent, ProtectedArea
from backend.pipelines.runner import JobContext


FACTOR_LABELS_EN = {
    "confidence": "High detection confidence",
    "severity": "Large affected area / FRP",
    "ecological_value": "Inside or near Protected Area",
    "threat_context": "High-risk forest / road corridor",
    "persistence_recurrence": "Persistent multi-observation signal",
    "urgency_recency": "Recent / active event",
    "verification_feasibility": "Accessible for ranger verification",
}

FACTOR_LABELS_HI = {
    "confidence": "उच्च पहचान विश्वास स्तर",
    "severity": "बड़ा प्रभावित क्षेत्र / तीव्रता",
    "ecological_value": "संरक्षित क्षेत्र के भीतर या निकट",
    "threat_context": "संवेदनशील वन / सड़क गलियारा",
    "persistence_recurrence": "निरंतर बहु-उपग्रह संकेत",
    "urgency_recency": "ताजा / सक्रिय घटना",
    "verification_feasibility": "रेंजर सत्यापन के लिए सुलभ",
}


def compute_priority_score(
    components: dict[str, float],
    weights: dict[str, float] | None = None,
) -> tuple[float, list[str], list[str]]:
    w = weights or get_configs().get("priority", {}).get("weights", {})
    default_weights = {
        "confidence": 0.25,
        "severity": 0.20,
        "ecological_value": 0.15,
        "threat_context": 0.10,
        "persistence_recurrence": 0.10,
        "urgency_recency": 0.10,
        "verification_feasibility": 0.10,
    }
    contributions: list[tuple[float, str]] = []
    total = 0.0
    for k, dw in default_weights.items():
        weight = float(w.get(k, dw))
        val = max(0.0, min(1.0, float(components.get(k, 0.5))))
        contrib = weight * val
        total += contrib
        contributions.append((contrib, k))

    contributions.sort(key=lambda x: -x[0])
    top3 = [k for _, k in contributions[:3]]
    reasons_en = [FACTOR_LABELS_EN[k] for k in top3]
    reasons_hi = [FACTOR_LABELS_HI[k] for k in top3]
    return round(100.0 * total, 1), reasons_en, reasons_hi


def rescore_all_alerts(db: Session) -> dict[str, int]:
    weights = get_configs().get("priority", {}).get("weights", {})
    protected_geoms = [shape(p.geom) for p in db.query(ProtectedArea).all() if p.geom]
    now = datetime.now(timezone.utc)

    alerts = db.query(Alert).filter(Alert.status.in_(["new", "assigned"])).all()
    rescored = 0
    for alert in alerts:
        in_pa = bool(alert.geom and any(pg.intersects(shape(alert.geom)) for pg in protected_geoms))
        created = alert.created_at.replace(tzinfo=timezone.utc) if alert.created_at.tzinfo is None else alert.created_at
        age_days = max(0.0, (now - created).total_seconds() / 86400.0)
        urgency = max(0.1, min(1.0, 1.0 - age_days / 14.0))

        if alert.ref_table == "fire_events":
            fe = db.get(FireEvent, alert.ref_id)
            comps = {
                "confidence": float(fe.forest_likelihood or 0.7) if fe else 0.7,
                "severity": min(1.0, ((fe.hotspot_count or 1) / 5.0)) if fe else 0.5,
                "ecological_value": 1.0 if in_pa else 0.45,
                "threat_context": 0.9 if (fe and fe.size_class == "large") else 0.6,
                "persistence_recurrence": 0.85 if (fe and (fe.hotspot_count or 1) >= 2) else 0.4,
                "urgency_recency": 1.0 if (fe and fe.status == "active") else urgency,
                "verification_feasibility": 0.8,
            }
        elif alert.ref_table == "disturbances":
            dist = db.get(Disturbance, alert.ref_id)
            comps = {
                "confidence": float(dist.conf_score) if dist else 0.7,
                "severity": min(1.0, ((dist.area_ha or 0.2) / 2.0)) if dist else 0.4,
                "ecological_value": 1.0 if in_pa else 0.5,
                "threat_context": 0.9 if (dist and dist.cause == "felling") else 0.55,
                "persistence_recurrence": 0.9 if (dist and len(dist.sources or []) >= 2) else 0.55,
                "urgency_recency": urgency,
                "verification_feasibility": 0.85,
            }
        else:
            comps = {
                "confidence": 0.7,
                "severity": 0.55,
                "ecological_value": 0.8 if in_pa else 0.5,
                "threat_context": 0.5,
                "persistence_recurrence": 0.9,
                "urgency_recency": 0.5,
                "verification_feasibility": 0.75,
            }

        score, reasons_en, _ = compute_priority_score(comps, weights)
        alert.priority_score = score
        if not alert.reasons:
            alert.reasons = reasons_en
        rescored += 1

    db.commit()
    return {"rescored": rescored}


def run_priority_scoring(ctx: JobContext) -> dict[str, int]:
    return rescore_all_alerts(ctx.db)
