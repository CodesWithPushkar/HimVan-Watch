"""Phase 1 acceptance tests: automation core, watermarks, retries, circuit breaker, auth, redaction, health."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.app.models.tables import Alert, Disturbance, JobRun
from backend.pipelines.health import (
    SourceCircuitOpenError,
    call_with_fallback,
    is_circuit_open,
    record_failure,
    record_success,
    source_freshness_summary,
)
from backend.pipelines.runner import Job, PipelineRunner
from backend.pipelines.watermarks import get_watermark, set_watermark
from backend.scripts.doctor import run_doctor


def test_watermark_idempotency(db_session):
    assert get_watermark(db_session, "firms", "last_ts") is None
    set_watermark(db_session, "firms", "last_ts", "2026-05-01T10:00:00Z")
    set_watermark(db_session, "firms", "last_ts", "2026-05-01T10:15:00Z")
    assert get_watermark(db_session, "firms", "last_ts") == "2026-05-01T10:15:00Z"


def test_dag_runner_dependency_order_and_retry_backoff(db_session):
    order: list[str] = []
    sleeps: list[float] = []
    attempts = {"count": 0}

    def job_a(ctx):
        order.append("a")
        return {"ok": True}

    def job_b(ctx):
        attempts["count"] += 1
        if attempts["count"] < 3:
            raise RuntimeError("transient upstream failure")
        order.append("b")
        return {"recovered": True}

    runner = PipelineRunner(
        {
            "a": Job(name="a", run=job_a),
            "b": Job(name="b", depends_on=("a",), run=job_b),
        },
        sleep_fn=lambda sec: sleeps.append(sec),
    )

    runs = runner.run_job(db_session, "b", with_deps=True, max_attempts=3, backoff_seconds=[1, 5, 25])
    assert order == ["a", "b"]
    assert sleeps == [1, 5]
    assert [r.status for r in runs] == ["success", "success"]
    assert runs[1].stats["attempts"] == 3


def test_chaos_source_failure_circuit_breaker_and_stale_fallback(db_session):
    # Chaos: 3 consecutive failures open circuit breaker & mark source stale
    for i in range(3):
        record_failure(db_session, "earth-search-s2", f"timeout #{i + 1}")

    assert is_circuit_open(db_session, "earth-search-s2") is True
    summary = {s["source"]: s for s in source_freshness_summary(db_session)}
    assert summary["earth-search-s2"]["status"] == "stale"
    assert summary["earth-search-s2"]["stale"] is True

    # Fallback chain skips open circuit and succeeds on secondary source
    val, used, is_stale = call_with_fallback(
        db_session,
        ["earth-search-s2", "planetary-computer-s2"],
        lambda src: f"ok_from_{src}",
    )
    assert val == "ok_from_planetary-computer-s2"
    assert used == "planetary-computer-s2"
    assert is_stale is False

    # If all fail, cached fallback still serves data flagged as stale
    for _ in range(3):
        record_failure(db_session, "planetary-computer-s2", "down")
    cached_val, used2, is_stale2 = call_with_fallback(
        db_session,
        ["earth-search-s2", "planetary-computer-s2"],
        lambda _src: "never",
        cached_fallback=lambda: "cached_scene_list",
    )
    assert cached_val == "cached_scene_list"
    assert used2 == "cached"
    assert is_stale2 is True

    # Recovery resets consecutive failures
    record_success(db_session, "earth-search-s2")
    assert is_circuit_open(db_session, "earth-search-s2") is False


def test_chaos_failing_job_records_failure_and_recovers(db_session):
    def always_fail(_ctx):
        raise ValueError("source offline")

    runner = PipelineRunner({"fail_job": Job(name="fail_job", run=always_fail)}, sleep_fn=lambda _: None)
    runs = runner.run_job(db_session, "fail_job", max_attempts=2, backoff_seconds=[1, 1])
    assert runs[0].status == "failed"
    assert "source offline" in runs[0].stats["error"]
    assert db_session.query(JobRun).filter(JobRun.job == "fail_job").count() == 1


def test_auth_and_viewer_location_redaction(client, db_session):
    # Create an unverified felling disturbance & alert
    dist = Disturbance(
        first_detected=datetime.now(timezone.utc).date(),
        last_confirmed=datetime.now(timezone.utc).date(),
        area_ha=0.85,
        confidence="high",
        conf_score=0.86,
        sources=["s2", "s1"],
        cause="felling",
        cause_probs={"felling": 0.82, "other": 0.18},
        uncertainty=0.14,
        scene_ids=["S2A_DEMO_01"],
        geom={"type": "MultiPolygon", "coordinates": [[[[78.1234, 30.1234], [78.1254, 30.1234], [78.1254, 30.1254], [78.1234, 30.1254], [78.1234, 30.1234]]]]},
        status="candidate",
    )
    db_session.add(dist)
    db_session.commit()
    db_session.refresh(dist)

    alert = Alert(
        type="felling",
        ref_table="disturbances",
        ref_id=dist.id,
        division_id=2,
        priority_score=84.5,
        reasons=["High optical+radar drop near road"],
        status="new",
        geom=dist.geom,
    )
    db_session.add(alert)
    db_session.commit()
    db_session.refresh(alert)

    # Viewer sees coarsened point, not exact polygon
    r_viewer = client.get(f"/api/v1/alerts/{alert.id}")
    assert r_viewer.status_code == 200
    data_v = r_viewer.json()
    assert data_v["location_redacted"] is True
    assert data_v["geom"]["type"] == "Point"

    # Officer login sees full polygon
    login_resp = client.post("/api/v1/auth/login", json={"email": "officer@demo", "password": "demo1234"})
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    r_officer = client.get(f"/api/v1/alerts/{alert.id}", headers={"Authorization": f"Bearer {token}"})
    assert r_officer.status_code == 200
    data_o = r_officer.json()
    assert data_o["location_redacted"] is False
    assert data_o["geom"]["type"] == "MultiPolygon"

    # Human verification updates status & writes audit trail
    v_resp = client.post(
        f"/api/v1/alerts/{alert.id}/verify",
        headers={"Authorization": f"Bearer {token}"},
        json={"verdict": "verified_true", "cause": "felling", "notes": "Confirmed stumps on site"},
    )
    assert v_resp.status_code == 200
    assert v_resp.json()["status"] == "verified_true"

    tl = client.get(f"/api/v1/alerts/{alert.id}/timeline").json()
    assert any(ev["action"] == "human_verified_true" for ev in tl["events"])


def test_health_deep_and_doctor(client):
    r1 = client.get("/api/v1/health")
    assert r1.status_code == 200
    assert r1.json()["status"] == "ok"

    r2 = client.get("/api/v1/health/deep")
    assert r2.status_code == 200
    body = r2.json()
    assert body["components"]["database"]["ok"] is True
    assert body["components"]["storage"]["ok"] is True
    assert len(body["sources"]) >= 4

    doc = run_doctor()
    assert "checks" in doc


def test_normalize_database_url_for_neon():
    from backend.app.db.session import normalize_database_url

    assert normalize_database_url(
        "postgresql://user:pass@ep-cool-123.us-east-2.aws.neon.tech/neondb?sslmode=require"
    ) == "postgresql+psycopg://user:pass@ep-cool-123.us-east-2.aws.neon.tech/neondb?sslmode=require"
    assert normalize_database_url(
        "postgres://user:pass@ep-cool-123.aws.neon.tech/neondb?sslmode=require"
    ) == "postgresql+psycopg://user:pass@ep-cool-123.aws.neon.tech/neondb?sslmode=require"
    assert normalize_database_url(
        "postgresql+psycopg://user:pass@host/db"
    ) == "postgresql+psycopg://user:pass@host/db"
    assert normalize_database_url("sqlite:///data/himvan_demo.db") == "sqlite:///data/himvan_demo.db"
