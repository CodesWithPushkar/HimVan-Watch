"""Sentinel-2 L2A STAC ingestion (Earth Search primary, Planetary Computer fallback, demo offline)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from backend.app.core.config import get_configs, get_settings
from backend.pipelines.health import call_with_fallback


def search_sentinel2_scenes(
    db,
    bbox: list[float],
    days_back: int = 14,
    max_cloud: float | None = None,
) -> tuple[list[dict[str, Any]], str, bool]:
    settings = get_settings()
    configs = get_configs()
    s2_cfg = configs.get("sources", {}).get("sentinel2", {})
    prep_cfg = configs.get("degradation", {}).get("preprocessing", {})
    cloud_lt = max_cloud if max_cloud is not None else float(prep_cfg.get("s2_max_cloud_cover_pct", 80))

    if settings.demo_mode:
        now = datetime.now(timezone.utc)
        return (
            [
                {
                    "scene_id": f"S2A_MSIL2A_{now.strftime('%Y%m%d')}T052641_N0510_R105_T44RLU",
                    "datetime": now.isoformat(),
                    "cloud_cover": 8.4,
                    "source": "demo",
                }
            ],
            "demo",
            False,
        )

    end_dt = datetime.now(timezone.utc)
    start_dt = end_dt - timedelta(days=days_back)
    dt_range = f"{start_dt.strftime('%Y-%m-%dT%H:%M:%SZ')}/{end_dt.strftime('%Y-%m-%dT%H:%M:%SZ')}"

    def _query(src_name: str) -> list[dict[str, Any]]:
        url = s2_cfg["primary_stac"] if src_name == "sentinel-2-l2a" else s2_cfg["fallback_stac"]
        resp = httpx.post(
            f"{url.rstrip('/')}/search",
            json={
                "collections": ["sentinel-2-l2a"],
                "bbox": bbox,
                "datetime": dt_range,
                "query": {"eo:cloud_cover": {"lt": cloud_lt}},
                "limit": 20,
            },
            timeout=float(s2_cfg.get("timeout_seconds", 30)),
        )
        resp.raise_for_status()
        feats = resp.json().get("features", [])
        return [
            {
                "scene_id": f.get("id"),
                "datetime": f.get("properties", {}).get("datetime"),
                "cloud_cover": f.get("properties", {}).get("eo:cloud_cover"),
                "source": src_name,
            }
            for f in feats
        ]

    return call_with_fallback(
        db,
        ["sentinel-2-l2a", "sentinel-2-pc"],
        _query,
        cached_fallback=lambda: [],
    )
