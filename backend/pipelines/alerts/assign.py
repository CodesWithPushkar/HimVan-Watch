"""Alert auto-assignment, daily ranger alert budget, deduplication, and notification dispatch."""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from backend.app.core.config import get_configs
from backend.app.models.tables import Alert, AlertEvent, User
from backend.pipelines.alerts.evidence import generate_evidence_pack
from backend.pipelines.alerts.notify_telegram import dispatch_notification
from backend.pipelines.runner import JobContext


def _extract_centroid(geom: dict | None) -> tuple[float, float] | None:
    if not geom:
        return None
    pts: list[tuple[float, float]] = []

    def _walk(node: Any) -> None:
        if isinstance(node, list) and len(node) >= 2 and isinstance(node[0], (int, float)):
            pts.append((float(node[0]), float(node[1])))
        elif isinstance(node, list):
            for ch in node:
                _walk(ch)

    _walk(geom.get("coordinates"))
    if not pts:
        return None
    return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)


def deduplicate_alerts(db: Session) -> int:
    """Merge duplicate alerts within max_distance_m and window_days."""
    d_cfg = get_configs().get("priority", {}).get("deduplication", {})
    max_m = float(d_cfg.get("max_distance_m", 500.0))
    win_days = int(d_cfg.get("window_days", 7))

    cutoff = datetime.now(timezone.utc) - timedelta(days=win_days)
    alerts = db.query(Alert).filter(Alert.created_at >= cutoff, Alert.status != "closed").order_by(Alert.id.asc()).all()
    merged = 0
    seen: list[tuple[Alert, tuple[float, float] | None]] = []
    for a in alerts:
        c = _extract_centroid(a.geom)
        dup_of: Alert | None = None
        for prev, pc in seen:
            if prev.type != a.type:
                continue
            if prev.dedupe_key and a.dedupe_key and prev.dedupe_key == a.dedupe_key:
                dup_of = prev
                break
            if c and pc:
                d_m = math.hypot((c[0] - pc[0]) * 96000.0, (c[1] - pc[1]) * 111195.0)
                if d_m <= max_m:
                    dup_of = prev
                    break
        if dup_of is not None:
            dup_of.priority_score = max(dup_of.priority_score, a.priority_score)
            a.status = "closed"
            db.add(AlertEvent(alert_id=a.id, actor="system/dedupe", action="merged_duplicate", detail={"merged_into": dup_of.id}))
            merged += 1
        else:
            seen.append((a, c))
    if merged:
        db.commit()
    return merged


def auto_assign_and_notify(db: Session) -> dict[str, int]:
    """Auto-assign new alerts respecting division scope, workload cap, and daily ranger budget."""
    p_cfg = get_configs().get("priority", {})
    max_active = int(p_cfg.get("assignment", {}).get("max_active_alerts_per_ranger", 15))
    daily_budget = int(p_cfg.get("budget", {}).get("max_felling_alerts_per_ranger_per_day", 10))
    fires_bypass = bool(p_cfg.get("budget", {}).get("fires_bypass_budget", True))
    ev_min_score = float(p_cfg.get("notifications", {}).get("evidence_min_score", 40.0))
    imm_felling = float(p_cfg.get("notifications", {}).get("immediate_felling_min_score", 75.0))

    merged = deduplicate_alerts(db)
    rangers = db.query(User).filter(User.role == "ranger").all()
    if not rangers:
        return {"merged": merged, "assigned": 0, "notified": 0, "digest_deferred": 0}

    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    new_alerts = (
        db.query(Alert)
        .filter(Alert.status == "new")
        .order_by(Alert.priority_score.desc(), Alert.id.asc())
        .all()
    )

    assigned = 0
    notified = 0
    deferred = 0

    for alert in new_alerts:
        if not alert.evidence_sha256 and alert.priority_score >= ev_min_score:
            generate_evidence_pack(db, alert)

        # Pick division-matching ranger with lowest active workload
        candidates = [r for r in rangers if alert.division_id is None or r.division_id == alert.division_id] or rangers
        scored_rangers = []
        for r in candidates:
            active_cnt = db.query(Alert).filter(Alert.assigned_to == r.id, Alert.status.in_(["assigned", "new"])).count()
            if active_cnt < max_active:
                scored_rangers.append((active_cnt, r))
        if not scored_rangers:
            continue
        scored_rangers.sort(key=lambda x: x[0])
        chosen = scored_rangers[0][1]

        # Enforce daily felling budget per ranger (fires bypass budget)
        is_fire = alert.type == "fire"
        if not (is_fire and fires_bypass):
            today_felling_cnt = (
                db.query(Alert)
                .filter(
                    Alert.assigned_to == chosen.id,
                    Alert.type != "fire",
                    Alert.updated_at >= today_start,
                )
                .count()
            )
            if today_felling_cnt >= daily_budget:
                deferred += 1
                continue

        now = datetime.now(timezone.utc)
        alert.assigned_to = chosen.id
        alert.status = "assigned"
        alert.updated_at = now
        db.add(
            AlertEvent(
                alert_id=alert.id,
                at=now,
                actor="system/assign",
                action="auto_assigned",
                detail={"assigned_to": chosen.id, "ranger": chosen.name},
            )
        )
        db.commit()
        assigned += 1

        if is_fire or alert.priority_score >= imm_felling:
            msg_en = f"[HimVan] Alert #{alert.id} ({alert.type.upper()}) score={alert.priority_score:.0f}: {'; '.join((alert.reasons or [])[:2])}"
            msg_hi = f"[हिमवन] अलर्ट #{alert.id} ({alert.type}) स्कोर={alert.priority_score:.0f}: क्षेत्र सत्यापन आवश्यक।"
            dispatch_notification(
                db,
                channel="telegram",
                recipient=chosen.telegram_chat_id or chosen.email,
                alert_id=alert.id,
                language=chosen.language,
                message=msg_hi if chosen.language == "hi" else msg_en,
            )
            notified += 1

    return {"merged": merged, "assigned": assigned, "notified": notified, "digest_deferred": deferred}


def run_auto_assign_and_notify(ctx: JobContext) -> dict[str, int]:
    return auto_assign_and_notify(ctx.db)
