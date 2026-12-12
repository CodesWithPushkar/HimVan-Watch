"""Alert escalation ladder (2h fire / 24h felling unacknowledged -> range/division officer)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from backend.app.core.config import get_configs
from backend.app.models.tables import Alert, AlertEvent, User
from backend.pipelines.alerts.notify_telegram import dispatch_notification
from backend.pipelines.runner import JobContext


def check_escalations(db: Session, now: datetime | None = None) -> dict[str, int]:
    now = now or datetime.now(timezone.utc)
    esc_cfg = get_configs().get("priority", {}).get("escalation", {})
    fire_h = float(esc_cfg.get("fire_ack_hours", 2.0))
    felling_h = float(esc_cfg.get("felling_ack_hours", 24.0))
    max_lvl = int(esc_cfg.get("max_level", 3))

    pending = (
        db.query(Alert)
        .filter(Alert.status.in_(["new", "assigned"]), Alert.acknowledged_at.is_(None), Alert.escalation_level < max_lvl)
        .all()
    )
    officers = db.query(User).filter(User.role.in_(["officer", "admin"])).all()

    escalated = 0
    for alert in pending:
        created = alert.created_at.replace(tzinfo=timezone.utc) if alert.created_at.tzinfo is None else alert.created_at
        age_h = (now - created).total_seconds() / 3600.0
        threshold = fire_h if alert.type == "fire" else felling_h
        next_target_lvl = int(age_h // threshold)
        if next_target_lvl > alert.escalation_level and next_target_lvl >= 1:
            alert.escalation_level = min(max_lvl, next_target_lvl)
            alert.updated_at = now
            db.add(
                AlertEvent(
                    alert_id=alert.id,
                    at=now,
                    actor="system/escalate",
                    action="escalated",
                    detail={"level": alert.escalation_level, "age_hours": round(age_h, 2)},
                )
            )
            target_user = next((o for o in officers if o.division_id == alert.division_id), officers[0] if officers else None)
            if target_user:
                dispatch_notification(
                    db,
                    channel="telegram",
                    recipient=target_user.telegram_chat_id or target_user.email,
                    alert_id=alert.id,
                    language=target_user.language,
                    message=f"[ESCALATION L{alert.escalation_level}] Unacknowledged {alert.type} Alert #{alert.id} ({age_h:.1f}h old).",
                )
            escalated += 1

    if escalated:
        db.commit()
    return {"checked": len(pending), "escalated": escalated}


def run_escalation_check(ctx: JobContext) -> dict[str, int]:
    return check_escalations(ctx.db)
