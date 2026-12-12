"""Optional Phase 6 Landsat C2 L2 / HLS secondary optical source (30m baseline revisit boost)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from backend.app.core.config import get_settings


def search_landsat_scenes(bbox: list[float], days_back: int = 16) -> list[dict[str, Any]]:
    if get_settings().demo_mode:
        return [
            {
                "scene_id": "LC09_L2SP_146039_20240510_02_T1",
                "datetime": datetime.now(timezone.utc).isoformat(),
                "cloud_cover": 12.0,
                "resolution_m": 30,
                "source": "landsat-c2-l2-demo",
            }
        ]
    end_dt = datetime.now(timezone.utc)
    start_dt = end_dt - timedelta(days=days_back)
    resp = httpx.post(
        "https://planetarycomputer.microsoft.com/api/stac/v1/search",
        json={
            "collections": ["landsat-c2-l2"],
            "bbox": bbox,
            "datetime": f"{start_dt.strftime('%Y-%m-%dT%H:%M:%SZ')}/{end_dt.strftime('%Y-%m-%dT%H:%M:%SZ')}",
            "query": {"eo:cloud_cover": {"lt": 70}},
            "limit": 10,
        },
        timeout=25.0,
    )
    resp.raise_for_status()
    return [
        {
            "scene_id": f.get("id"),
            "datetime": f.get("properties", {}).get("datetime"),
            "cloud_cover": f.get("properties", {}).get("eo:cloud_cover"),
            "resolution_m": 30,
            "source": "landsat-c2-l2",
        }
        for f in resp.json().get("features", [])
    ]
