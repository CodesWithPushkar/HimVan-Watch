"""Job watermark persistence for idempotent, resumable pipelines."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.app.models.tables import JobWatermark


def get_watermark(db: Session, job: str, key: str, default: str | None = None) -> str | None:
    row = db.get(JobWatermark, {"job": job, "key": key})
    return row.last_value if row is not None else default


def set_watermark(db: Session, job: str, key: str, value: str) -> JobWatermark:
    now = datetime.now(timezone.utc)
    row = db.get(JobWatermark, {"job": job, "key": key})
    if row is None:
        row = JobWatermark(job=job, key=key, last_value=str(value), updated_at=now)
        db.add(row)
    else:
        row.last_value = str(value)
        row.updated_at = now
    db.commit()
    db.refresh(row)
    return row
