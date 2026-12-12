"""Phase 5 acceptance tests: M5 regeneration, priority scoring, active learning, champion/challenger, drift, evaluation."""
from __future__ import annotations

import numpy as np

from backend.app.models.tables import Alert, ModelRegistry, NotificationLog, RegenSite, ThresholdProposal
from backend.pipelines.demo.seed import seed_demo_data
from backend.pipelines.ops.active_learning import select_active_learning_alerts
from backend.pipelines.ops.backup import create_backup, enforce_retention
from backend.pipelines.ops.drift import check_feature_and_volume_drift, generate_threshold_proposal
from backend.pipelines.ops.retrain_champion_challenger import rollback_model, run_champion_challenger_cycle
from backend.pipelines.priority.score import compute_priority_score
from backend.pipelines.regen.status import compute_regen_metrics, update_regeneration_sites
from backend.scripts.evaluate import REPORT_PATH, run_evaluation


def test_regen_metrics_and_stagnant_alert(db_session, client):
    seed_demo_data(db_session, full_bundle=True)
    m_rec = compute_regen_metrics([0.2, 0.35, 0.55], [0.60, 0.60, 0.60], v_pre=0.60, v_min=0.15)
    assert m_rec["class"] == "recovered"

    m_stag = compute_regen_metrics([0.16, 0.17, 0.17, 0.18], [0.60]*4, v_pre=0.60, v_min=0.15, months_since_disturbance=26)
    assert m_stag["class"] == "stagnant"
    assert m_stag["stagnant_alert_due"] is True

    sites = db_session.query(RegenSite).all()
    assert len(sites) >= 4
    upd = update_regeneration_sites(db_session)
    assert upd["sites_updated"] >= 4

    r = client.get("/api/v1/regen/sites")
    assert r.status_code == 200
    assert len(r.json()["items"]) >= 4


def test_priority_scoring_and_reasons():
    score, reasons_en, reasons_hi = compute_priority_score(
        {
            "confidence": 0.9,
            "severity": 0.8,
            "ecological_value": 1.0,
            "threat_context": 0.9,
            "persistence_recurrence": 0.85,
            "urgency_recency": 0.95,
            "verification_feasibility": 0.8,
        }
    )
    assert 85.0 <= score <= 95.0
    assert len(reasons_en) == 3 and len(reasons_hi) == 3


def test_self_improvement_loop_and_evaluation(db_session):
    seed_demo_data(db_session, full_bundle=True)
    # Active learning selection
    al = select_active_learning_alerts(db_session)
    assert "alert_ids" in al

    # Champion/challenger cycle (forced on demo labels) + rollback check
    c1 = run_champion_challenger_cycle(db_session, force=True)
    assert c1["action"] in ("promoted", "kept_champion", "initialized_champion")
    c2 = run_champion_challenger_cycle(db_session, force=True)
    assert c2["action"] in ("promoted", "kept_champion")
    assert db_session.query(ModelRegistry).filter(ModelRegistry.name == "degradation_cls").count() >= 2
    rb = rollback_model(db_session, "degradation_cls")
    assert rb["rolled_back"] is True

    # Drift monitor (trigger clear shift -> admin warning logged)
    base = np.linspace(40.0, 55.0, 40)
    shifted = np.linspace(75.0, 95.0, 40)
    dr = check_feature_and_volume_drift(db_session, base, shifted)
    assert dr["drift_detected"] is True

    # Guard-railed threshold proposal (pending admin approval, never auto-applied)
    tp = generate_threshold_proposal(db_session)
    assert tp["created"] is True
    assert db_session.query(ThresholdProposal).filter(ThresholdProposal.status == "pending").count() >= 1

    # Retention & evaluation markdown report
    ret = enforce_retention(db_session)
    assert "store_bytes" in ret
    ev = run_evaluation(db_session)
    assert REPORT_PATH.is_file()
    assert ev["alerts"] >= 5


def test_backup_restore_and_postgresql_ddl(tmp_path):
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.schema import CreateTable

    from backend.app.db.session import Base
    from backend.app.models import tables  # noqa: F401
    from backend.pipelines.ops.backup import create_backup, restore_latest

    # Compile all ORM tables cleanly under PostgreSQL dialect
    dialect = postgresql.dialect()
    ddls = [str(CreateTable(tbl).compile(dialect=dialect)) for tbl in Base.metadata.sorted_tables]
    assert len(ddls) >= 12
    assert any("alerts" in ddl.lower() for ddl in ddls)

    backup_file = create_backup()
    assert backup_file is not None and backup_file.is_file()
    restored = restore_latest(target_db_path=tmp_path / "restored.db")
    assert restored["backend"] == "sqlite"
    assert (tmp_path / "restored.db").is_file()
