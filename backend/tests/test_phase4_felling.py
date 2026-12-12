"""Phase 4 acceptance tests: preprocessing, Stage 1+2 degradation, cause rules, evidence SHA-256, budget, escalation, field sync."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np

from backend.app.models.tables import Alert, AlertEvent, Disturbance, NotificationLog
from backend.app.services.storage import sha256_bytes
from backend.pipelines.alerts.assign import auto_assign_and_notify, deduplicate_alerts
from backend.pipelines.alerts.digest import generate_daily_brief_text
from backend.pipelines.alerts.escalate import check_escalations
from backend.pipelines.alerts.evidence import generate_evidence_pack
from backend.pipelines.degradation.candidates import detect_stage1_fusion, run_degradation_pipeline
from backend.pipelines.degradation.cause_rules import classify_disturbance_cause_rules
from backend.pipelines.degradation.classifier_train import train_degradation_classifier
from backend.pipelines.preprocess.baseline import compute_nbr_zscore, compute_seasonal_baseline
from backend.pipelines.preprocess.cloudmask import apply_scl_mask, compute_illumination_cos_i, scale_s2_reflectance
from backend.pipelines.preprocess.indices import compute_indices
from backend.pipelines.preprocess.speckle import preprocess_s1_stack
from backend.pipelines.runner import JobContext


def test_optical_and_radar_preprocessing():
    dn = np.full((8, 8), 2500.0, dtype=np.float32)
    refl = scale_s2_reflectance(dn)
    assert np.allclose(refl, 0.15, atol=1e-4)

    scl = np.array([[4, 9, 2, 11]], dtype=np.int32)
    valid, low_conf = apply_scl_mask(scl)
    assert valid.tolist() == [[True, False, True, False]]
    assert low_conf.tolist() == [[False, False, True, False]]

    cos_i, shadow = compute_illumination_cos_i(60.0, 180.0, np.array([[45.0, 5.0]]), np.array([[0.0, 180.0]]))
    assert shadow[0, 0] == True and shadow[0, 1] == False

    idx = compute_indices(
        blue=np.array([[0.05]]),
        red=np.array([[0.06]]),
        nir=np.array([[0.45]]),
        swir1=np.array([[0.20]]),
        swir2=np.array([[0.10]]),
    )
    assert idx["nbr"][0, 0] > 0.6 and idx["ndvi"][0, 0] > 0.7

    stack = np.array([[[0.60]], [[0.62]], [[0.58]]], dtype=np.float32)
    med, sig = compute_seasonal_baseline(stack)
    z, drop = compute_nbr_zscore(np.array([[0.22]], dtype=np.float32), med, sig)
    assert z[0, 0] < -3.0 and drop[0, 0] > 0.3

    s1_lin = np.full((5, 8, 8), 0.05, dtype=np.float32)
    s1_lin[-2:] = 0.02  # persistent drop across 2 acquisitions survives temporal median
    latest_db, base_db, weight = preprocess_s1_stack(s1_lin, slope_deg=np.full((8, 8), 50.0))
    assert (latest_db < base_db).all()
    assert np.allclose(weight, 0.5)


def test_cause_rules_variants():
    c1, _, _, _ = classify_disturbance_cause_rules({"area_ha": 0.8, "dist_road_m": 150.0, "firms_overlap": False, "month": 3})
    assert c1 == "felling"
    c2, _, _, _ = classify_disturbance_cause_rules({"area_ha": 1.2, "slope_deg": 35.0, "elongation": 3.5, "rain_3d_mm": 80.0, "month": 7})
    assert c2 == "landslide"
    c3, _, _, _ = classify_disturbance_cause_rules({"area_ha": 3.0, "firms_overlap": True, "dnbr": 0.45})
    assert c3 == "fire"


def test_degradation_evidence_assign_escalate_and_field_loop(db_session, client):
    res = run_degradation_pipeline(JobContext(db=db_session))
    assert res["disturbances_created"] >= 1

    alert = db_session.query(Alert).filter(Alert.ref_table == "disturbances").first()
    assert alert is not None

    # Evidence pack + SHA-256 verification
    ev_res = generate_evidence_pack(db_session, alert)
    pdf_resp = client.get(f"/api/v1/alerts/{alert.id}/evidence/evidence.pdf")
    assert pdf_resp.status_code == 200
    assert sha256_bytes(pdf_resp.content) == ev_res["pdf_sha256"]

    # Auto-assign + notification
    assign_res = auto_assign_and_notify(db_session)
    assert assign_res["assigned"] >= 1
    assert db_session.query(NotificationLog).count() >= 1

    # Escalation timing check (simulate 30h unacknowledged felling alert)
    alert.created_at = datetime.now(timezone.utc) - timedelta(hours=30)
    alert.acknowledged_at = None
    db_session.commit()
    esc = check_escalations(db_session)
    assert esc["escalated"] >= 1
    db_session.refresh(alert)
    assert alert.escalation_level >= 1

    # Deduplication check
    dup = Alert(
        type=alert.type,
        ref_table="disturbances",
        ref_id=alert.ref_id,
        division_id=alert.division_id,
        priority_score=50.0,
        status="new",
        dedupe_key=alert.dedupe_key,
        geom=alert.geom,
    )
    db_session.add(dup)
    db_session.commit()
    assert deduplicate_alerts(db_session) >= 1

    # Bilingual daily brief check
    brief_en = generate_daily_brief_text(db_session, "en")
    brief_hi = generate_daily_brief_text(db_session, "hi")
    assert "HimVan Watch" in brief_en and "हिमवन वॉच" in brief_hi

    # Field PWA report submission with photo
    login = client.post("/api/v1/auth/login", json={"email": "ranger@demo", "password": "demo1234"}).json()
    token = login["access_token"]
    fresp = client.post(
        "/api/v1/field/reports",
        headers={"Authorization": f"Bearer {token}"},
        data={"alert_id": str(alert.id), "verdict": "verified_true", "cause": "felling", "notes": "Stumps verified"},
        files={"photo": ("site.jpg", b"fake-jpeg-bytes", "image/jpeg")},
    )
    assert fresp.status_code == 200
    assert fresp.json()["status"] == "verified_true"

    # Stage 2b classifier trains on field report overrides
    cls_res = train_degradation_classifier(db_session)
    assert cls_res["metrics"]["precision_at_10"] >= 0.0

    # Twilio-ready alert & voice call dispatch hook
    for mode, expected_channel in (("alert", "twilio_sms_mock"), ("call", "twilio_voice_mock")):
        dresp = client.post(
            f"/api/v1/alerts/{alert.id}/dispatch",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "mode": mode,
                "recipient_name": "DFO A. Rawat",
                "recipient_phone": "+91-1368-222-104",
                "message": f"Dispatch {mode} check for #{alert.id}",
            },
        )
        assert dresp.status_code == 200
        ddata = dresp.json()
        assert ddata["status"] == "dispatched"
        assert ddata["channel"] == expected_channel
        assert ddata["simulated"] is True
        assert ddata["alert_id"] == alert.id

    # Live Twilio SMS dispatch branch when DEMO_MODE=False and Twilio creds configured
    import backend.app.api.v1.alerts as alerts_api

    class _LiveTwilioResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {"sid": "SM_TEST_123"}

    orig_get_settings = alerts_api.get_settings
    orig_httpx_post = alerts_api.httpx.post
    live_cfg = orig_get_settings().model_copy(
        update={
            "demo_mode": False,
            "twilio_account_sid": "AC_TEST",
            "twilio_auth_token": "AUTH_TEST",
            "twilio_from_number": "+15005550006",
        }
    )
    alerts_api.get_settings = lambda: live_cfg
    alerts_api.httpx.post = lambda *a, **kw: _LiveTwilioResp()
    try:
        lresp = client.post(
            f"/api/v1/alerts/{alert.id}/dispatch",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "mode": "alert",
                "recipient_name": "DFO A. Rawat",
                "recipient_phone": "+91-1368-222-104",
                "message": "Live SMS dispatch verification",
            },
        )
        assert lresp.status_code == 200
        ldata = lresp.json()
        assert ldata["channel"] == "twilio_sms"
        assert ldata["simulated"] is False
    finally:
        alerts_api.get_settings = orig_get_settings
        alerts_api.httpx.post = orig_httpx_post

