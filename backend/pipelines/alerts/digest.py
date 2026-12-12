"""Bilingual EN/HI 07:00 IST daily brief generator (DB facts only, no LLM hallucination)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from backend.app.core.config import get_configs
from backend.app.models.tables import Alert, FireEvent, FireRiskCell, User
from backend.pipelines.alerts.notify_telegram import dispatch_notification
from backend.pipelines.health import source_freshness_summary
from backend.pipelines.runner import JobContext


def generate_daily_brief_text(db: Session, language: str = "en") -> str:
    top_k = int(get_configs().get("priority", {}).get("daily_top_k_per_division", 10))
    active_fires = db.query(FireEvent).filter(FireEvent.status == "active").count()
    top_alerts = (
        db.query(Alert)
        .filter(Alert.status.in_(["new", "assigned"]))
        .order_by(Alert.priority_score.desc())
        .limit(top_k)
        .all()
    )
    high_risk = db.query(FireRiskCell).filter(FireRiskCell.horizon_d == 1, FireRiskCell.risk >= 0.6).count()
    stale = [s["source"] for s in source_freshness_summary(db) if s["stale"]]

    if language == "hi":
        lines = [
            f"हिमवन वॉच दैनिक सारांश ({datetime.now(timezone.utc).strftime('%Y-%m-%d')}):",
            f"• सक्रिय वनाग्नि: {active_fires} | उच्च जोखिम सेल (कल): {high_risk}",
            f"• शीर्ष {len(top_alerts)} प्राथमिकता अलर्ट:",
        ]
        for a in top_alerts[:5]:
            lines.append(f"  - #{a.id} ({a.type}) स्कोर {a.priority_score:.0f}: {'; '.join((a.reasons or [])[:1])}")
        if stale:
            lines.append(f"• चेतावनी (पुराना डेटा): {', '.join(stale)}")
        return "\n".join(lines)

    lines = [
        f"HimVan Watch Daily Brief ({datetime.now(timezone.utc).strftime('%Y-%m-%d')}):",
        f"- Active fires: {active_fires} | High fire-risk cells (next 24h): {high_risk}",
        f"- Top {len(top_alerts)} priority alerts:",
    ]
    for a in top_alerts[:5]:
        lines.append(f"  * #{a.id} [{a.type}] score={a.priority_score:.0f} ({'; '.join((a.reasons or [])[:1])})")
    if stale:
        lines.append(f"- Stale source warning: {', '.join(stale)}")
    return "\n".join(lines)


def run_daily_brief(ctx: JobContext) -> dict[str, Any]:
    officers = ctx.db.query(User).filter(User.role.in_(["officer", "admin"])).all()
    sent = 0
    for off in officers:
        txt = generate_daily_brief_text(ctx.db, language=off.language or "en")
        dispatch_notification(ctx.db, channel="email", recipient=off.email, language=off.language or "en", message=txt)
        sent += 1
    return {"briefs_sent": sent}
