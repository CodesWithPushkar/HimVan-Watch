"""DAG Pipeline Runner with locks, exponential backoff retries, and job_runs auditing."""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

from sqlalchemy.orm import Session

from backend.app.core.config import ROOT_DIR, get_configs
from backend.app.core.logging import current_git_sha
from backend.app.models.tables import JobRun

logger = logging.getLogger("himvan.runner")


@dataclass
class JobContext:
    db: Session
    run_id: int | None = None
    params: dict[str, Any] = field(default_factory=dict)


@dataclass
class Job:
    name: str
    run: Callable[[JobContext], dict[str, Any] | None]
    depends_on: tuple[str, ...] = ()
    idempotent: bool = True


class PipelineRunner:
    """Executes registered Jobs in topological dependency order with locks and retries."""

    def __init__(
        self,
        jobs: dict[str, Job],
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.jobs = dict(jobs)
        self.sleep_fn = sleep_fn
        self._locks: dict[str, threading.Lock] = {name: threading.Lock() for name in jobs}
        self._global_lock = threading.Lock()

    def _lock_for(self, name: str) -> threading.Lock:
        with self._global_lock:
            if name not in self._locks:
                self._locks[name] = threading.Lock()
            return self._locks[name]

    def resolve_order(self, target: str) -> list[str]:
        if target not in self.jobs:
            raise KeyError(f"Unknown job: {target}")
        ordered: list[str] = []
        visiting: set[str] = set()
        visited: set[str] = set()

        def dfs(name: str) -> None:
            if name in visited:
                return
            if name in visiting:
                raise ValueError(f"Cycle detected in job DAG at {name}")
            visiting.add(name)
            for dep in self.jobs[name].depends_on:
                if dep not in self.jobs:
                    raise KeyError(f"Job {name} depends on unknown job {dep}")
                dfs(dep)
            visiting.remove(name)
            visited.add(name)
            ordered.append(name)

        dfs(target)
        return ordered

    def run_job(
        self,
        db: Session,
        name: str,
        with_deps: bool = False,
        params: dict[str, Any] | None = None,
        max_attempts: int | None = None,
        backoff_seconds: list[int] | None = None,
    ) -> list[JobRun]:
        order = self.resolve_order(name) if with_deps else [name]
        runs: list[JobRun] = []
        for job_name in order:
            run_row = self._execute_single(
                db=db,
                job=self.jobs[job_name],
                params=params or {},
                max_attempts=max_attempts,
                backoff_seconds=backoff_seconds,
            )
            runs.append(run_row)
            if run_row.status == "failed":
                break
        return runs

    def _execute_single(
        self,
        db: Session,
        job: Job,
        params: dict[str, Any],
        max_attempts: int | None = None,
        backoff_seconds: list[int] | None = None,
    ) -> JobRun:
        lock = self._lock_for(job.name)
        if not lock.acquire(blocking=False):
            now = datetime.now(timezone.utc)
            skipped = JobRun(
                job=job.name,
                started_at=now,
                finished_at=now,
                status="skipped_locked",
                stats={"reason": "overlapping run skipped"},
                git_sha=current_git_sha(ROOT_DIR),
            )
            db.add(skipped)
            db.commit()
            db.refresh(skipped)
            return skipped

        retry_cfg = get_configs().get("automation", {}).get("retries", {})
        attempts_limit = max_attempts if max_attempts is not None else int(retry_cfg.get("max_attempts", 3))
        backoffs = backoff_seconds if backoff_seconds is not None else list(retry_cfg.get("backoff_seconds", [60, 300, 1500]))

        started = datetime.now(timezone.utc)
        run_row = JobRun(
            job=job.name,
            started_at=started,
            status="running",
            stats={},
            git_sha=current_git_sha(ROOT_DIR),
        )
        db.add(run_row)
        db.commit()
        db.refresh(run_row)

        last_err = ""
        try:
            for attempt in range(1, attempts_limit + 1):
                try:
                    ctx = JobContext(db=db, run_id=run_row.id, params=params)
                    stats = job.run(ctx) or {}
                    stats["attempts"] = attempt
                    run_row.status = "success"
                    run_row.stats = stats
                    run_row.finished_at = datetime.now(timezone.utc)
                    db.commit()
                    db.refresh(run_row)
                    return run_row
                except Exception as exc:
                    last_err = str(exc)
                    logger.warning(
                        "Job %s attempt %d/%d failed: %s",
                        job.name,
                        attempt,
                        attempts_limit,
                        last_err,
                        extra={"job": job.name, "run_id": run_row.id},
                    )
                    if attempt < attempts_limit:
                        delay = backoffs[min(attempt - 1, len(backoffs) - 1)] if backoffs else 1
                        self.sleep_fn(delay)

            run_row.status = "failed"
            run_row.stats = {"error": last_err, "attempts": attempts_limit}
            run_row.finished_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(run_row)
            return run_row
        finally:
            lock.release()
