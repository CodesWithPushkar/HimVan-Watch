"""Replay a past Uttarakhand fire season through the real M1 + M2 pipeline."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from backend.pipelines.fire.burnscar import run_burn_scar_confirmation
from backend.pipelines.fire.detect_cluster import cluster_fire_detections
from backend.pipelines.ingest.firms import DEMO_FIRMS_CSV, parse_firms_csv, upsert_fire_detections
from backend.pipelines.runner import JobContext


def replay_fire_season(db: Session, csv_path: Path = DEMO_FIRMS_CSV) -> dict[str, Any]:
    """Load archived FIRMS CSV and step chronologically by day through M1 + M2."""
    text = csv_path.read_text(encoding="utf-8")
    records = parse_firms_csv(text, "VIIRS_ARCHIVE_2024")
    if not records:
        return {"parsed": 0, "inserted": 0}

    records.sort(key=lambda r: r["acq_time"])
    unique_days = sorted({r["acq_time"].date() for r in records})

    total_inserted = 0
    total_created = 0
    total_spread = 0
    total_regen = 0
    last_stats: dict[str, Any] = {}

    for day in unique_days:
        day_records = [r for r in records if r["acq_time"].date() == day]
        total_inserted += upsert_fire_detections(db, day_records)
        day_end = max(r["acq_time"] for r in day_records)
        last_stats = cluster_fire_detections(db, now=day_end)
        total_created += last_stats.get("events_created", 0)
        total_spread += last_stats.get("spread_triggered", 0)
        total_regen += last_stats.get("regen_sites_created", 0)

    bs_stats = run_burn_scar_confirmation(JobContext(db=db))
    return {
        "parsed": len(records),
        "inserted": total_inserted,
        "days_replayed": len(unique_days),
        "events_created": total_created,
        "filtered_out": last_stats.get("filtered_out", 0),
        "spread_triggered": total_spread,
        "regen_sites_created": total_regen,
        **bs_stats,
    }


def main() -> int:
    from backend.app.db.session import SessionLocal, init_db
    init_db()
    db = SessionLocal()
    try:
        res = replay_fire_season(db)
        print("Fire season replay complete:", res)
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
