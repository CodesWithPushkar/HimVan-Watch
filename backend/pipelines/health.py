"""Data-source health tracking, circuit breaker, freshness reporting, and fallbacks."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Callable, Iterable, TypeVar

from sqlalchemy.orm import Session

from backend.app.core.config import get_configs
from backend.app.models.tables import SourceHealth

T = TypeVar("T")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class SourceCircuitOpenError(RuntimeError):
    """Raised when a source's circuit breaker is open."""


def _breaker_cfg() -> tuple[int, int]:
    cfg = get_configs().get("automation", {}).get("circuit_breaker", {})
    return int(cfg.get("failure_threshold", 3)), int(cfg.get("cooldown_minutes", 30))


def get_or_create_source(db: Session, source: str) -> SourceHealth:
    row = db.get(SourceHealth, source)
    if row is None:
        row = SourceHealth(source=source, consecutive_failures=0, status="healthy")
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def is_circuit_open(db: Session, source: str, now: datetime | None = None) -> bool:
    row = get_or_create_source(db, source)
    now = now or _utcnow()
    cooldown_until = _ensure_utc(row.cooldown_until)
    if cooldown_until and cooldown_until > now:
        return True
    return False


def record_success(db: Session, source: str, now: datetime | None = None) -> SourceHealth:
    now = now or _utcnow()
    row = get_or_create_source(db, source)
    row.last_success = now
    row.last_error = None
    row.consecutive_failures = 0
    row.status = "healthy"
    row.cooldown_until = None
    db.commit()
    db.refresh(row)
    return row


def record_failure(
    db: Session,
    source: str,
    error: str,
    now: datetime | None = None,
) -> SourceHealth:
    now = now or _utcnow()
    threshold, cooldown_min = _breaker_cfg()
    row = get_or_create_source(db, source)
    row.consecutive_failures += 1
    row.last_error = str(error)[:500]
    if row.consecutive_failures >= threshold:
        row.status = "stale"
        row.cooldown_until = now + timedelta(minutes=cooldown_min)
    else:
        row.status = "degraded"
    db.commit()
    db.refresh(row)
    return row


def source_freshness_summary(db: Session, now: datetime | None = None) -> list[dict]:
    now = now or _utcnow()
    rows = db.query(SourceHealth).order_by(SourceHealth.source).all()
    out: list[dict] = []
    for row in rows:
        last_ok = _ensure_utc(row.last_success)
        cooldown = _ensure_utc(row.cooldown_until)
        age_min = round((now - last_ok).total_seconds() / 60.0, 1) if last_ok else None
        is_stale = row.status == "stale" or (age_min is not None and age_min > 180)
        out.append(
            {
                "source": row.source,
                "status": "stale" if is_stale and row.status != "healthy" else row.status,
                "last_success": last_ok.isoformat() if last_ok else None,
                "age_minutes": age_min,
                "consecutive_failures": row.consecutive_failures,
                "last_error": row.last_error,
                "cooldown_until": cooldown.isoformat() if cooldown else None,
                "stale": is_stale,
            }
        )
    return out


def call_with_fallback(
    db: Session,
    source_names: Iterable[str],
    caller: Callable[[str], T],
    cached_fallback: Callable[[], T] | None = None,
) -> tuple[T, str, bool]:
    """Execute caller across fallback chain, updating source_health & circuit breakers.

    Returns `(result, used_source, is_stale_fallback)`.
    """
    errors: list[str] = []
    for src in source_names:
        if is_circuit_open(db, src):
            errors.append(f"{src}: circuit open")
            continue
        try:
            result = caller(src)
            record_success(db, src)
            return result, src, False
        except Exception as exc:
            record_failure(db, src, str(exc))
            errors.append(f"{src}: {exc}")

    if cached_fallback is not None:
        return cached_fallback(), "cached", True
    raise SourceCircuitOpenError("All sources failed or in cooldown: " + "; ".join(errors))
