"""Phase 3 acceptance tests: FIRMS filtering, DBSCAN tracking, dNBR, Numba Dijkstra spread, FWI, M3 risk."""
from __future__ import annotations

import numpy as np

from backend.app.models.tables import FireEvent, FireRiskCell, FireSpreadForecast, ModelRegistry, RegenSite
from backend.pipelines.demo.replay_fire_season import replay_fire_season
from backend.pipelines.fire.burnscar import classify_dnbr
from backend.pipelines.fire.calibrate_spread import calibrate_spread_from_extinct_fires
from backend.pipelines.fire.risk_infer import run_risk_inference
from backend.pipelines.fire.risk_train import CARD_PATH, train_fire_risk_model
from backend.pipelines.fire.spread import compute_arrival_times
from backend.pipelines.ingest.weather import compute_canadian_fwi, compute_vpd_kpa
from backend.pipelines.runner import JobContext


def test_fwi_and_vpd_physics():
    vpd_hot_dry = compute_vpd_kpa(34.0, 20.0)
    vpd_cool_humid = compute_vpd_kpa(15.0, 85.0)
    assert vpd_hot_dry > vpd_cool_humid * 5

    fwi_dry = compute_canadian_fwi(33.0, 22.0, 22.0, 0.0, prev_ffmc=90.0, prev_dmc=50.0, prev_dc=250.0, month=5)
    fwi_wet = compute_canadian_fwi(18.0, 85.0, 5.0, 20.0, prev_ffmc=75.0, prev_dmc=10.0, prev_dc=30.0, month=8)
    assert fwi_dry["fwi"] > fwi_wet["fwi"]


def test_dijkstra_synthetic_slope_and_wind():
    n = 41
    ros0 = np.full((n, n), 3.0)
    # Uphill to North (aspect=180 means downslope faces South, so uphill is North / -dr)
    slope = np.full((n, n), 25.0)
    aspect = np.full((n, n), 180.0)

    # Wind blowing FROM South (180 deg) -> TO North
    arrival = compute_arrival_times(
        ros0_grid=ros0,
        slope_deg=slope,
        aspect_deg=aspect,
        wind_speed_kmh=25.0,
        wind_from_deg=180.0,
        dry_mult=1.2,
        cell_size_m=30.0,
        ignition=(20, 20),
    )
    # North cell (uphill + downwind) should arrive MUCH earlier than South cell (downhill + upwind)
    t_north = arrival[10, 20]
    t_south = arrival[30, 20]
    assert t_north < t_south * 0.35


def test_dnbr_burn_scar_classification():
    dnbr_high = np.array([0.68, 0.72, 0.70, 0.65])
    res = classify_dnbr(dnbr_high)
    assert res["severity_class"] == "high"
    assert res["fractions"]["high"] > 0.5


def test_replay_fire_season_stable_events_and_spread(db_session, client):
    stats1 = replay_fire_season(db_session)
    assert stats1["events_created"] >= 3
    assert stats1["filtered_out"] >= 2  # cropland/built-up hotspots dropped
    assert stats1["spread_triggered"] >= 1

    event_ids_1 = [e.id for e in db_session.query(FireEvent).order_by(FireEvent.id).all()]
    # Replaying again must be idempotent on detections & stable on event IDs
    stats2 = replay_fire_season(db_session)
    assert stats2["inserted"] == 0
    event_ids_2 = [e.id for e in db_session.query(FireEvent).order_by(FireEvent.id).all()]
    assert event_ids_1 == event_ids_2

    # Check spread forecasts + extinct->regen_site creation + calibration
    assert db_session.query(FireSpreadForecast).count() >= 3
    assert db_session.query(RegenSite).count() >= 1
    cal = calibrate_spread_from_extinct_fires(db_session)
    assert cal["refit_applied"] is False  # honest: <10 extinct fires

    # API verification
    ev_resp = client.get("/api/v1/fires/events").json()
    assert len(ev_resp["items"]) >= 3
    large_ev = next((e for e in ev_resp["items"] if e["size_class"] == "large"), ev_resp["items"][0])
    sp_resp = client.get(f"/api/v1/fires/events/{large_ev['id']}/spread").json()
    assert sp_resp["disclaimer"] == "Scenario estimate, not a certainty."
    assert len(sp_resp["isochrones"]) == 3


def test_fire_risk_train_and_inference(db_session, client):
    train_res = train_fire_risk_model(db_session)
    assert CARD_PATH.is_file()
    assert train_res["metrics"]["roc_auc"] > 0.65
    assert db_session.query(ModelRegistry).filter(ModelRegistry.name == "fire_risk", ModelRegistry.status == "champion").count() == 1

    infer_res = run_risk_inference(JobContext(db=db_session))
    assert infer_res["cells_written"] > 50
    assert db_session.query(FireRiskCell).count() > 50

    risk_resp = client.get("/api/v1/risk?horizon=1").json()
    assert len(risk_resp["items"]) > 10
    assert "reasons" in risk_resp["items"][0]["top_factors"]


def test_uttarakhand_polygon_boundary_and_firms_clip(db_session):
    from backend.app.models.tables import AdminUnit, ProtectedArea
    from backend.pipelines.ingest.firms import clip_to_uttarakhand
    from backend.scripts.bootstrap_static_layers import bootstrap_static_layers

    res = bootstrap_static_layers(db_session, force=True)
    assert res["inserted_admin_units"] + res["updated_admin_units"] >= 7
    assert res["inserted_protected_areas"] + res["updated_protected_areas"] >= 4

    uk = db_session.query(AdminUnit).filter(AdminUnit.name == "Uttarakhand").first()
    pauri = db_session.query(AdminUnit).filter(AdminUnit.name == "Pauri Garhwal").first()
    corbett = db_session.query(ProtectedArea).filter(ProtectedArea.name == "Corbett Tiger Reserve").first()
    assert uk is not None and len(uk.geom["coordinates"][0][0]) >= 100
    assert pauri is not None and len(pauri.geom["coordinates"][0][0]) >= 20
    assert corbett is not None and len(corbett.geom["coordinates"][0][0]) >= 10

    clipped = clip_to_uttarakhand(
        [
            {"lat": 30.08, "lon": 78.75, "source": "VIIRS"},  # Inside Pauri Garhwal
            {"lat": 29.39, "lon": 79.45, "source": "VIIRS"},  # Inside Nainital
            {"lat": 28.72, "lon": 77.60, "source": "VIIRS"},  # Inside bbox, outside state (UP/NCR corner)
            {"lat": 31.10, "lon": 77.55, "source": "VIIRS"},  # Inside bbox, outside state (Himachal)
        ]
    )
    assert len(clipped) == 2
    assert {(round(r["lat"], 2), round(r["lon"], 2)) for r in clipped} == {(30.08, 78.75), (29.39, 79.45)}
