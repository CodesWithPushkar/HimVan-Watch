"""Idempotent full demo seeder (`make seed-demo`) for offline Uttarakhand operation (§15)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from shapely.geometry import MultiPolygon, box, mapping
from sqlalchemy.orm import Session

from backend.app.core.security import hash_password
from backend.app.models.tables import (
    AdminUnit,
    Alert,
    AlertEvent,
    CameraNode,
    Disturbance,
    DroneMission,
    FieldReport,
    RegenSite,
    SourceHealth,
    SuppressionZone,
    ThresholdProposal,
    User,
)
from backend.pipelines.alerts.assign import auto_assign_and_notify
from backend.pipelines.alerts.digest import run_daily_brief
from backend.pipelines.alerts.evidence import generate_evidence_pack
from backend.pipelines.demo.replay_fire_season import replay_fire_season
from backend.pipelines.fire.risk_infer import run_risk_inference
from backend.pipelines.health import record_success
from backend.pipelines.priority.score import rescore_all_alerts
from backend.pipelines.regen.status import update_regeneration_sites
from backend.pipelines.runner import JobContext
from backend.pipelines.watermarks import get_watermark, set_watermark
from backend.scripts.bootstrap_static_layers import bootstrap_static_layers


def seed_demo_data(db: Session, full_bundle: bool = True) -> dict:
    """Seed Uttarakhand boundaries, demo users, cameras, fire replay, disturbances, regen, and risk."""
    bootstrap_static_layers(db)

    pauri = db.query(AdminUnit).filter(AdminUnit.name == "Pauri Garhwal").first()
    dehradun = db.query(AdminUnit).filter(AdminUnit.name == "Dehradun").first()
    pauri_id = pauri.id if pauri else 2
    dehradun_id = dehradun.id if dehradun else 5

    demo_users = [
        ("Admin HimVan", "admin", None, "admin@demo", "en", "demo1234"),
        ("Divisional Officer Rawat", "officer", pauri_id, "officer@demo", "en", "demo1234"),
        ("Ranger Bisht (Pauri)", "ranger", pauri_id, "ranger@demo", "hi", "demo1234"),
        ("Ranger Negi (Rajaji)", "ranger", dehradun_id, "ranger.rajaji@demo", "en", "demo1234"),
        ("Public Viewer", "viewer", None, "viewer@demo", "en", "demo1234"),
    ]
    users_added = 0
    for name, role, div_id, email, lang, pw in demo_users:
        if not db.query(User).filter(User.email == email).first():
            db.add(
                User(
                    name=name,
                    role=role,
                    division_id=div_id,
                    email=email,
                    language=lang,
                    pw_hash=hash_password(pw),
                    telegram_chat_id=f"demo_{role}" if role in ("officer", "ranger") else None,
                )
            )
            users_added += 1

    cameras = [
        ("Lansdowne Ridge Cam-01", 29.837, 78.681, 145.0, 62.0, {"label": "smoke", "confidence": 0.84}),
        ("Nainital Snow View Tower", 29.392, 79.454, 210.0, 70.0, {"label": "clear", "confidence": 0.92}),
        ("Rajaji Motichur Watchtower", 30.041, 78.182, 95.0, 65.0, {"label": "smoke", "confidence": 0.76}),
    ]
    cams_added = 0
    existing_cams = {c.name for c in db.query(CameraNode).all()}
    for name, lat, lon, hdg, fov, last_det in cameras:
        if name not in existing_cams:
            db.add(CameraNode(name=name, lat=lat, lon=lon, heading_deg=hdg, fov_deg=fov, last_detection=last_det))
            cams_added += 1

    db.commit()

    now = datetime.now(timezone.utc)
    for src, mins_ago in [
        ("VIIRS_NOAA20_NRT", 11),
        ("VIIRS_SNPP_NRT", 24),
        ("sentinel-2-l2a", 95),
        ("sentinel-1-rtc", 130),
        ("open-meteo", 18),
    ]:
        if db.get(SourceHealth, src) is None:
            record_success(db, src, now=now - timedelta(minutes=mins_ago))

    if not full_bundle or get_watermark(db, "seed_demo", "full_bundle") == "v1":
        set_watermark(db, "seed_demo", "phase1", "v1")
        return {"users_added": users_added, "cameras_added": cams_added}

    # 1. Replay Uttarakhand 2024 FIRMS fire season
    replay_fire_season(db)

    # 2. Seed 16 realistic felling/degradation disturbances across Pilot A & Pilot B
    today = now.date()
    demo_dists = [
        (78.145, 30.135, 1.35, "high", 0.89, "felling", dehradun_id, ["S2A_44RLU_01", "S1A_RTC_107"]),
        (78.182, 30.045, 0.92, "high", 0.84, "felling", dehradun_id, ["S2B_44RLU_02", "S1A_RTC_107"]),
        (78.221, 30.012, 0.45, "medium", 0.71, "felling", dehradun_id, ["S2A_44RLU_03"]),
        (78.752, 30.088, 2.10, "high", 0.91, "felling", pauri_id, ["S2A_44RLU_04", "S1A_RTC_107"]),
        (78.690, 29.845, 0.74, "medium", 0.68, "landslide", pauri_id, ["S1A_RTC_107"]),
        (79.640, 29.615, 1.15, "high", 0.82, "felling", pauri_id, ["S2A_44RMU_01", "S1A_RTC_107"]),
        (78.080, 30.220, 0.52, "low", 0.53, "agri_clearing", dehradun_id, ["S2B_44RLU_05"]),
        (78.895, 29.555, 1.60, "high", 0.88, "felling", pauri_id, ["S2A_44RMU_02", "S1A_RTC_107"]),
        (78.310, 29.980, 0.38, "medium", 0.64, "felling", dehradun_id, ["S2A_44RLU_06"]),
        (79.450, 29.390, 0.88, "medium", 0.73, "landslide", pauri_id, ["S1A_RTC_107"]),
        (78.165, 30.160, 0.61, "high", 0.81, "felling", dehradun_id, ["S2A_44RLU_07", "S1A_RTC_107"]),
        (78.730, 29.910, 0.49, "low", 0.51, "other", pauri_id, ["S2B_44RMU_03"]),
        (78.240, 30.095, 1.08, "high", 0.86, "felling", dehradun_id, ["S2A_44RLU_08", "S1A_RTC_107"]),
        (79.580, 29.590, 0.77, "medium", 0.69, "felling", pauri_id, ["S2B_44RMU_04"]),
        (78.110, 30.185, 0.44, "medium", 0.62, "agri_clearing", dehradun_id, ["S2A_44RLU_09"]),
        (78.820, 29.680, 1.42, "high", 0.85, "felling", pauri_id, ["S2A_44RMU_05", "S1A_RTC_107"]),
    ]

    officer = db.query(User).filter(User.email == "officer@demo").first()
    first_dist_alert = None
    for idx, (lon, lat, area_ha, conf_lbl, conf_score, cause, div_id, scenes) in enumerate(demo_dists):
        poly = mapping(MultiPolygon([box(lon - 0.004, lat - 0.003, lon + 0.004, lat + 0.003)]))
        dist = Disturbance(
            first_detected=today - timedelta(days=12 - (idx % 8)),
            last_confirmed=today - timedelta(days=idx % 4),
            area_ha=area_ha,
            confidence=conf_lbl,
            conf_score=conf_score,
            sources=["s2", "s1"] if len(scenes) > 1 else ["s2"],
            cause=cause,
            cause_probs={cause: conf_score, "other": round(1.0 - conf_score, 3)},
            uncertainty=round(1.0 - conf_score, 3),
            scene_ids=scenes,
            evidence={
                "demo": True,
                "series": [
                    {"date": "T-30d", "nbr": 0.63, "vh_db": -13.0},
                    {"date": "T-20d", "nbr": 0.61, "vh_db": -13.2},
                    {"date": "T-10d", "nbr": 0.59, "vh_db": -13.3},
                    {"date": "Detect", "nbr": 0.27, "vh_db": -15.8},
                    {"date": "T+5d", "nbr": 0.25, "vh_db": -16.0},
                ],
            },
            geom=poly,
            status="candidate" if idx > 1 else "verified_true",
        )
        db.add(dist)
        db.commit()
        db.refresh(dist)

        status = "verified_true" if idx == 0 else ("verified_false" if idx == 1 else "new")
        alert = Alert(
            type="felling" if cause == "felling" else "degradation",
            ref_table="disturbances",
            ref_id=dist.id,
            division_id=div_id,
            priority_score=round(55.0 + conf_score * 35.0, 1),
            reasons=[
                f"Estimated {cause} ({area_ha:.2f} ha, {conf_lbl} conf)",
                f"Detected by {'+'.join(dist.sources or ['s2'])}",
            ],
            status=status,
            dedupe_key=f"disturbance:{dist.id}",
            created_at=now - timedelta(hours=36 - idx * 2),
            acknowledged_at=(now - timedelta(hours=32 - idx * 2)) if idx < 2 else None,
            geom=poly,
        )
        db.add(alert)
        db.commit()
        db.refresh(alert)
        db.add(AlertEvent(alert_id=alert.id, actor="system/demo_seed", action="created", detail={"disturbance_id": dist.id}))
        if idx < 2 and officer:
            db.add(
                FieldReport(
                    alert_id=alert.id,
                    user_id=officer.id,
                    verdict=status,
                    cause=cause,
                    notes="Demo baseline verification",
                )
            )
        if first_dist_alert is None:
            first_dist_alert = alert
        if idx < 4:
            generate_evidence_pack(db, alert)

    # 3. Seed 6 regeneration sites across Uttarakhand
    regen_defs = [
        ("Pauri Chir-Pine Block A (Recovering)", 78.74, 30.06, {"pre_nbr": 0.62, "min_nbr": 0.16, "months_since_disturbance": 24, "nbr_series": [0.18, 0.21, 0.24, 0.28, 0.31, 0.34, 0.36, 0.39, 0.42, 0.44, 0.46, 0.48], "ctrl_nbr_series": [0.58]*12}),
        ("Almora Pine Ridge B (Stagnant 28m)", 79.62, 29.60, {"pre_nbr": 0.60, "min_nbr": 0.14, "months_since_disturbance": 28, "nbr_series": [0.15, 0.16, 0.15, 0.17, 0.16, 0.18, 0.17, 0.18, 0.18, 0.19, 0.18, 0.19], "ctrl_nbr_series": [0.57]*12}),
        ("Corbett Sal Plantation C (Recovered)", 78.88, 29.53, {"pre_nbr": 0.64, "min_nbr": 0.18, "months_since_disturbance": 36, "nbr_series": [0.40, 0.42, 0.45, 0.47, 0.50, 0.52, 0.54, 0.55, 0.56, 0.57, 0.58, 0.59], "ctrl_nbr_series": [0.60]*12}),
        ("Rajaji Bhabar Coupe D (Degrading)", 78.17, 30.08, {"pre_nbr": 0.61, "min_nbr": 0.15, "months_since_disturbance": 26, "nbr_series": [0.38, 0.37, 0.35, 0.33, 0.31, 0.29, 0.28, 0.26, 0.24, 0.23, 0.21, 0.20], "ctrl_nbr_series": [0.59]*12}),
        ("Nainital Oak Corridor E (Recovering)", 79.44, 29.38, {"pre_nbr": 0.65, "min_nbr": 0.18, "months_since_disturbance": 18, "nbr_series": [0.22, 0.24, 0.26, 0.29, 0.31, 0.33, 0.35, 0.37, 0.39, 0.41, 0.42, 0.44], "ctrl_nbr_series": [0.61]*12}),
    ]
    for rname, lon, lat, baseline in regen_defs:
        db.add(RegenSite(name=rname, geom=mapping(MultiPolygon([box(lon - 0.008, lat - 0.006, lon + 0.008, lat + 0.006)])), baseline=baseline))
    db.commit()
    update_regeneration_sites(db)

    # 4. Drone mission, suppression zone, threshold proposal, fire risk inference, priority & notify
    if first_dist_alert:
        db.add(
            DroneMission(
                alert_id=first_dist_alert.id,
                captured_at=now - timedelta(days=1),
                ortho_cog_url="/data/demo/drone_ortho_sample.tif",
                dsm_cog_url="/data/demo/drone_dsm_sample.tif",
                notes="Demo 5cm UAV canopy height & stump verification mission",
            )
        )
    db.add(
        SuppressionZone(
            reason="Recurring Haridwar quarry/brick-kiln false thermal zone",
            geom=mapping(MultiPolygon([box(78.00, 29.87, 78.04, 29.90)])),
            expires_at=today + timedelta(days=180),
        )
    )
    db.add(
        ThresholdProposal(
            params={"optical_z_threshold": -3.15, "target_precision": 0.60},
            rationale="Demo weekly threshold proposal from field verdicts; awaiting Admin approval.",
            status="pending",
        )
    )
    db.commit()

    from backend.app.models.tables import ModelRegistry
    from backend.pipelines.fire.risk_train import train_fire_risk_model
    from backend.pipelines.degradation.classifier_train import train_degradation_classifier

    if db.query(ModelRegistry).filter(ModelRegistry.name == "fire_risk").count() == 0:
        train_fire_risk_model(db)
    if db.query(ModelRegistry).filter(ModelRegistry.name == "degradation_cls").count() == 0:
        train_degradation_classifier(db)

    run_risk_inference(JobContext(db=db))
    rescore_all_alerts(db)
    auto_assign_and_notify(db)
    run_daily_brief(JobContext(db=db))

    set_watermark(db, "seed_demo", "phase1", "v1")
    set_watermark(db, "seed_demo", "full_bundle", "v1")
    return {"users_added": users_added, "cameras_added": cams_added, "full_bundle": True}


def main() -> int:
    from backend.app.db.session import SessionLocal, init_db
    init_db()
    db = SessionLocal()
    try:
        res = seed_demo_data(db, full_bundle=True)
        print("Demo seed complete:", res)
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
