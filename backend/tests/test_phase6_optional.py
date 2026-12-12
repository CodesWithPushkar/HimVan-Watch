"""Phase 6 acceptance tests: optional Stage 1b gate, CHM, Landsat demo, camera detection, drone mission."""
from __future__ import annotations

import numpy as np

from backend.app.core.config import get_settings
from backend.pipelines.degradation.segmentation_optional.unet_prithvi import (
    compute_dice_focal_loss_np,
    evaluate_stage1b_vs_stage1,
)
from backend.pipelines.ingest.drone import compute_canopy_height_model
from backend.pipelines.ingest.landsat_hls import search_landsat_scenes


def test_phase6_optional_modules(client):
    gate_fail = evaluate_stage1b_vs_stage1(0.68, 0.64)
    assert gate_fail["should_ship"] is False
    gate_pass = evaluate_stage1b_vs_stage1(0.68, 0.74)
    assert gate_pass["should_ship"] is True

    loss = compute_dice_focal_loss_np(np.array([[0.9, 0.1]]), np.array([[1.0, 0.0]]))
    assert 0.0 <= loss < 0.5

    chm = compute_canopy_height_model(np.full((4, 4), 1012.0), np.full((4, 4), 1000.0))
    assert chm["mean_canopy_m"] == 12.0
    assert chm["canopy_cover_gt2m_pct"] == 100.0

    scenes = search_landsat_scenes([78.0, 29.5, 79.0, 30.5])
    assert len(scenes) >= 1

    # Camera detection endpoint
    key = get_settings().camera_api_key
    r_bad = client.post("/api/v1/camera/detections", json={"lat": 29.8, "lon": 78.6, "confidence": 0.8}, headers={"X-Camera-Key": "wrong"})
    assert r_bad.status_code == 401

    r_ok = client.post(
        "/api/v1/camera/detections",
        json={"camera_name": "Lansdowne Cam", "lat": 29.837, "lon": 78.681, "confidence": 0.85, "label": "smoke"},
        headers={"X-Camera-Key": key},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["status"] == "recorded"

    # Drone mission endpoint
    tok = client.post("/api/v1/auth/login", json={"email": "officer@demo", "password": "demo1234"}).json()["access_token"]
    d_ok = client.post(
        "/api/v1/drone/missions",
        json={"ortho_cog_url": "/data/demo/ortho.tif", "dsm_cog_url": "/data/demo/dsm.tif", "notes": "Test UAV"},
        headers={"Authorization": f"Bearer {tok}"},
    )
    assert d_ok.status_code == 200

    # Edge smoke-camera script adapter -> routes through FastAPI client cleanly
    import edge.smoke_detector as smoke_mod

    class _Resp:
        def __init__(self, inner):
            self._inner = inner

        def raise_for_status(self):
            assert self._inner.status_code < 400

        def json(self):
            return self._inner.json()

    orig_post = smoke_mod.httpx.post
    smoke_mod.httpx.post = lambda url, json, headers, timeout: _Resp(
        client.post("/api/v1/camera/detections", json=json, headers=headers)
    )
    try:
        pushed = smoke_mod.push_smoke_detection(api_key=key, lat=29.85, lon=78.70, confidence=0.91)
        assert pushed["status"] == "recorded"
    finally:
        smoke_mod.httpx.post = orig_post
