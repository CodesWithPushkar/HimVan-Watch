"""Sentinel-1 RTC STAC ingestion (Planetary Computer primary, CDSE optional fallback)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from backend.app.core.config import get_configs, get_settings
from backend.pipelines.health import call_with_fallback


def search_sentinel1_rtc_scenes(db, bbox: list[float], days_back: int = 18) -> tuple[list[dict[str, Any]], str, bool]:
    settings = get_settings()
    s1_cfg = get_configs().get("sources", {}).get("sentinel1", {})

    if settings.demo_mode:
        now = datetime.now(timezone.utc)
        return (
            [
                {
                    "scene_id": f"S1A_IW_GRDH_1SDV_{now.strftime('%Y%m%d')}T004512_RTC",
                    "datetime": now.isoformat(),
                    "orbit_state": "descending",
                    "relative_orbit": 107,
                    "source": "demo",
                }
            ],
            "demo",
            False,
        )

    end_dt = datetime.now(timezone.utc)
    start_dt = end_dt - timedelta(days=days_back)
    dt_range = f"{start_dt.strftime('%Y-%m-%dT%H:%M:%SZ')}/{end_dt.strftime('%Y-%m-%dT%H:%M:%SZ')}"

    def _query(_src_name: str) -> list[dict[str, Any]]:
        resp = httpx.post(
            f"{s1_cfg['primary_stac'].rstrip('/')}/search",
            json={
                "collections": [s1_cfg.get("primary_collection", "sentinel-1-rtc")],
                "bbox": bbox,
                "datetime": dt_range,
                "limit": 20,
            },
            timeout=float(s1_cfg.get("timeout_seconds", 30)),
        )
        resp.raise_for_status()
        feats = resp.json().get("features", [])
        return [
            {
                "scene_id": f.get("id"),
                "datetime": f.get("properties", {}).get("datetime"),
                "orbit_state": f.get("properties", {}).get("sat:orbit_state"),
                "relative_orbit": f.get("properties", {}).get("sat:relative_orbit"),
                "source": "sentinel-1-rtc",
            }
            for f in feats
        ]

    return call_with_fallback(db, ["sentinel-1-rtc"], _query, cached_fallback=lambda: [])
