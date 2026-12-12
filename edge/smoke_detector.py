"""Phase 6 optional edge smoke-camera client (Pyronear-compatible env & API push)."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

import httpx


def push_smoke_detection(
    api_url: str | None = None,
    api_key: str | None = None,
    lat: float | None = None,
    lon: float | None = None,
    confidence: float = 0.82,
    camera_name: str = "Lansdowne Edge Cam",
) -> dict[str, Any]:
    url = (api_url or os.getenv("API_URL", "http://localhost:8000/api/v1")).rstrip("/") + "/camera/detections"
    key = api_key or os.getenv("CAMERA_API_KEY", "dev-camera-key")
    payload = {
        "camera_name": camera_name,
        "lat": lat if lat is not None else float(os.getenv("LAT", "29.837")),
        "lon": lon if lon is not None else float(os.getenv("LON", "78.681")),
        "confidence": confidence,
        "label": "smoke",
        "detected_at": datetime.now(timezone.utc).isoformat(),
    }
    r = httpx.post(url, json=payload, headers={"X-Camera-Key": key}, timeout=10.0)
    r.raise_for_status()
    return r.json()
