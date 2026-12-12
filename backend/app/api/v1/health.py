"""Health, deep readiness, and source freshness endpoints."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.core.config import get_configs, get_settings
from backend.app.db.session import get_db
from backend.app.models.tables import JobRun
from backend.app.services.storage import get_storage
from backend.pipelines.health import source_freshness_summary

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, Any]:
    settings = get_settings()
    return {
        "status": "ok",
        "service": "himvan-watch-api",
        "demo_mode": settings.demo_mode,
        "run_mode": settings.run_mode,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/health/deep")
def health_deep(db: Session = Depends(get_db)) -> dict[str, Any]:
    settings = get_settings()
    configs = get_configs()

    # 1. Database check
    db_ok = False
    db_err = None
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception as exc:
        db_err = str(exc)

    # 2. Storage check
    storage_ok = False
    storage_bytes = 0
    try:
        st = get_storage()
        storage_bytes = st.total_bytes()
        storage_ok = True
    except Exception:
        storage_ok = False

    # 3. Optional TiTiler check
    titiler_status = "disabled"
    if settings.titiler_url and not settings.demo_mode:
        try:
            r = httpx.get(f"{settings.titiler_url.rstrip('/')}/healthz", timeout=1.5)
            titiler_status = "healthy" if r.status_code == 200 else f"http_{r.status_code}"
        except Exception:
            titiler_status = "unreachable"

    # 4. Sources
    sources = source_freshness_summary(db)

    # 5. Jobs vs expected cadence
    sched_jobs = configs.get("schedule", {}).get("jobs", {})
    job_statuses: list[dict[str, Any]] = []
    for job_key in sched_jobs.keys():
        last = (
            db.query(JobRun)
            .filter(JobRun.job.in_([job_key, job_key.replace("_and_m1", "").replace("ingest_firms_and_m1", "fire_cluster")]))
            .order_by(JobRun.started_at.desc())
            .first()
        )
        job_statuses.append(
            {
                "job": job_key,
                "last_status": last.status if last else "never_run",
                "last_run_at": last.started_at.isoformat() if last else None,
            }
        )

    recent_runs = [
        {
            "id": r.id,
            "job": r.job,
            "status": r.status,
            "started_at": r.started_at.isoformat(),
            "finished_at": r.finished_at.isoformat() if r.finished_at else None,
            "stats": r.stats,
            "git_sha": r.git_sha,
        }
        for r in db.query(JobRun).order_by(JobRun.id.desc()).limit(25).all()
    ]

    overall = "healthy"
    if not db_ok or not storage_ok:
        overall = "degraded"
    elif any(s["stale"] for s in sources):
        overall = "stale_sources"

    return {
        "status": overall,
        "demo_mode": settings.demo_mode,
        "components": {
            "database": {"ok": db_ok, "dialect": db.bind.dialect.name if db.bind else "unknown", "error": db_err},
            "storage": {"ok": storage_ok, "backend": settings.storage_backend, "used_mb": round(storage_bytes / (1024 * 1024), 2)},
            "titiler": {"status": titiler_status},
        },
        "sources": sources,
        "jobs": job_statuses,
        "recent_runs": recent_runs,
    }


@router.get("/status/sources")
def status_sources(db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"sources": source_freshness_summary(db)}
