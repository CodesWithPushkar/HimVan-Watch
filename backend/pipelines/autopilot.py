"""Single-process Autopilot daemon using APScheduler (default RUN_MODE=autopilot)."""
from __future__ import annotations

import logging
import signal
import sys
from zoneinfo import ZoneInfo

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from backend.app.core.config import get_configs
from backend.app.core.logging import configure_logging
from backend.app.db.session import SessionLocal, init_db
from backend.pipelines.registry import get_runner

logger = logging.getLogger("himvan.autopilot")


def run_job_session(job_name: str, with_deps: bool = False) -> None:
    runner = get_runner()
    db = SessionLocal()
    try:
        runs = runner.run_job(db, job_name, with_deps=with_deps)
        for r in runs:
            logger.info("Autopilot job %s -> %s", r.job, r.status, extra={"job": r.job, "run_id": r.id})
    finally:
        db.close()


def build_scheduler() -> BlockingScheduler:
    sched_cfg = get_configs().get("schedule", {})
    tz = ZoneInfo(sched_cfg.get("timezone", "Asia/Kolkata"))
    jobs_cfg = sched_cfg.get("jobs", {})
    scheduler = BlockingScheduler(timezone=tz)

    def add_interval(key: str, job_name: str, with_deps: bool = False, default_min: int = 15):
        cfg = jobs_cfg.get(key, {})
        if not cfg.get("enabled", True):
            return
        if "interval_hours" in cfg:
            trig = IntervalTrigger(hours=int(cfg["interval_hours"]), timezone=tz)
        else:
            trig = IntervalTrigger(minutes=int(cfg.get("interval_minutes", default_min)), timezone=tz)
        scheduler.add_job(run_job_session, trig, args=[job_name, with_deps], id=key, replace_existing=True)

    def add_cron(key: str, job_name: str, with_deps: bool = False, **defaults):
        cfg = jobs_cfg.get(key, {})
        if not cfg.get("enabled", True):
            return
        kwargs = {
            "hour": cfg.get("cron_hour", defaults.get("hour", 2)),
            "minute": cfg.get("cron_minute", defaults.get("minute", 0)),
            "timezone": tz,
        }
        if "day_of_week" in cfg:
            kwargs["day_of_week"] = cfg["day_of_week"]
        if "day" in cfg:
            kwargs["day"] = cfg["day"]
        scheduler.add_job(run_job_session, CronTrigger(**kwargs), args=[job_name, with_deps], id=key, replace_existing=True)

    add_interval("source_health_check", "source_health_check", default_min=5)
    add_interval("ingest_firms_and_m1", "fire_cluster", with_deps=True, default_min=15)
    add_interval("fire_spread_nowcast", "fire_spread", with_deps=False, default_min=30)
    add_interval("ingest_weather", "ingest_weather", default_min=60)
    add_interval("satellite_degradation_check", "degradation_check", default_min=360)
    add_interval("escalation_check", "escalation_check", default_min=15)

    add_cron("fire_risk_inference", "fire_risk_infer", hour=2, minute=0)
    add_cron("burn_scar_confirmation", "burn_scar_confirm", hour=3, minute=0)
    add_cron("daily_brief", "daily_brief", hour=7, minute=0)
    add_cron("active_learning_selection", "active_learning", hour=4, minute=0)
    add_cron("drift_and_thresholds", "drift_and_thresholds", hour=4, minute=0)
    add_cron("regeneration_update", "regeneration_update", hour=3, minute=0)
    add_cron("classifier_retrain", "classifier_retrain", hour=2, minute=0)
    add_cron("backup_and_retention", "backup_and_retention", hour=1, minute=30)
    return scheduler


def main() -> int:
    configure_logging()
    init_db()
    scheduler = build_scheduler()

    def _shutdown(_signum, _frame):
        logger.info("Shutting down autopilot scheduler")
        scheduler.shutdown(wait=False)
        sys.exit(0)

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)
    logger.info("HimVan Watch Autopilot started with %d scheduled jobs", len(scheduler.get_jobs()))
    scheduler.start()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
