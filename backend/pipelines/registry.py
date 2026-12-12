"""Central Job registry wiring ingestion, analysis, alerting, and ops jobs."""
from __future__ import annotations

from typing import Any

from backend.pipelines.runner import Job, JobContext, PipelineRunner


def _stub_source_health_check(ctx: JobContext) -> dict[str, Any]:
    from backend.pipelines.health import source_freshness_summary
    summary = source_freshness_summary(ctx.db)
    return {"sources_checked": len(summary)}


def build_jobs() -> dict[str, Job]:
    """Build all pipeline Job definitions; later phases register real implementations lazily."""

    def _run_firms(ctx: JobContext) -> dict[str, Any]:
        from backend.pipelines.ingest.firms import run_firms_ingest
        return run_firms_ingest(ctx)

    def _run_fire_cluster(ctx: JobContext) -> dict[str, Any]:
        from backend.pipelines.fire.detect_cluster import run_fire_clustering
        return run_fire_clustering(ctx)

    def _run_fire_spread(ctx: JobContext) -> dict[str, Any]:
        from backend.pipelines.fire.spread import run_spread_for_active_events
        return run_spread_for_active_events(ctx)

    def _run_weather(ctx: JobContext) -> dict[str, Any]:
        from backend.pipelines.ingest.weather import run_weather_ingest
        return run_weather_ingest(ctx)

    def _run_fire_risk(ctx: JobContext) -> dict[str, Any]:
        from backend.pipelines.fire.risk_infer import run_risk_inference
        return run_risk_inference(ctx)

    def _run_burn_scar(ctx: JobContext) -> dict[str, Any]:
        from backend.pipelines.fire.burnscar import run_burn_scar_confirmation
        return run_burn_scar_confirmation(ctx)

    def _run_degradation(ctx: JobContext) -> dict[str, Any]:
        from backend.pipelines.degradation.candidates import run_degradation_pipeline
        return run_degradation_pipeline(ctx)

    def _run_priority(ctx: JobContext) -> dict[str, Any]:
        from backend.pipelines.priority.score import run_priority_scoring
        return run_priority_scoring(ctx)

    def _run_assign_notify(ctx: JobContext) -> dict[str, Any]:
        from backend.pipelines.alerts.assign import run_auto_assign_and_notify
        return run_auto_assign_and_notify(ctx)

    def _run_escalate(ctx: JobContext) -> dict[str, Any]:
        from backend.pipelines.alerts.escalate import run_escalation_check
        return run_escalation_check(ctx)

    def _run_daily_brief(ctx: JobContext) -> dict[str, Any]:
        from backend.pipelines.alerts.digest import run_daily_brief
        return run_daily_brief(ctx)

    def _run_regen(ctx: JobContext) -> dict[str, Any]:
        from backend.pipelines.regen.status import run_regeneration_update
        return run_regeneration_update(ctx)

    def _run_active_learning(ctx: JobContext) -> dict[str, Any]:
        from backend.pipelines.ops.active_learning import run_active_learning_selection
        return run_active_learning_selection(ctx)

    def _run_drift_and_thresholds(ctx: JobContext) -> dict[str, Any]:
        from backend.pipelines.ops.drift import run_drift_and_threshold_check
        return run_drift_and_threshold_check(ctx)

    def _run_retrain(ctx: JobContext) -> dict[str, Any]:
        from backend.pipelines.ops.retrain_champion_challenger import run_retrain_cycle
        return run_retrain_cycle(ctx)

    def _run_backup_retention(ctx: JobContext) -> dict[str, Any]:
        from backend.pipelines.ops.backup import run_backup_and_retention
        return run_backup_and_retention(ctx)

    jobs = [
        Job(name="source_health_check", run=_stub_source_health_check),
        Job(name="ingest_firms", run=_run_firms),
        Job(name="fire_cluster", depends_on=("ingest_firms",), run=_run_fire_cluster),
        Job(name="fire_spread", depends_on=("fire_cluster",), run=_run_fire_spread),
        Job(name="ingest_weather", run=_run_weather),
        Job(name="fire_risk_infer", depends_on=("ingest_weather",), run=_run_fire_risk),
        Job(name="burn_scar_confirm", depends_on=("fire_cluster",), run=_run_burn_scar),
        Job(name="degradation_check", run=_run_degradation),
        Job(name="priority_score", run=_run_priority),
        Job(name="assign_and_notify", depends_on=("priority_score",), run=_run_assign_notify),
        Job(name="escalation_check", run=_run_escalate),
        Job(name="daily_brief", run=_run_daily_brief),
        Job(name="regeneration_update", run=_run_regen),
        Job(name="active_learning", run=_run_active_learning),
        Job(name="drift_and_thresholds", run=_run_drift_and_thresholds),
        Job(name="classifier_retrain", run=_run_retrain),
        Job(name="backup_and_retention", run=_run_backup_retention),
    ]
    return {j.name: j for j in jobs}


def get_runner() -> PipelineRunner:
    return PipelineRunner(build_jobs())
