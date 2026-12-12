"""NASA FIRMS ingestion adapter with fallback chain and offline demo replay support."""
from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx
from shapely.geometry import Point, shape
from shapely.prepared import PreparedGeometry, prep
from sqlalchemy.orm import Session

from backend.app.core.config import ROOT_DIR, get_configs, get_settings
from backend.app.models.tables import FireDetection
from backend.pipelines.health import call_with_fallback
from backend.pipelines.runner import JobContext
from backend.pipelines.watermarks import get_watermark, set_watermark

DEMO_FIRMS_CSV = ROOT_DIR / "data" / "demo" / "firms_uttarakhand_2024_sample.csv"
UK_BOUNDARY_GEOJSON = ROOT_DIR / "data" / "static" / "uttarakhand_boundary.geojson"


@lru_cache(maxsize=1)
def _prepared_uk_boundary() -> PreparedGeometry | None:
    if not UK_BOUNDARY_GEOJSON.is_file():
        return None
    try:
        data = json.loads(UK_BOUNDARY_GEOJSON.read_text(encoding="utf-8"))
        feats = data.get("features") or []
        if feats and isinstance(feats[0].get("geometry"), dict):
            return prep(shape(feats[0]["geometry"]).buffer(0.015))
    except Exception:
        return None
    return None


def clip_to_uttarakhand(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Filter FIRMS hotspots to the real Uttarakhand ADM1 state polygon (bbox is for API query only)."""
    boundary = _prepared_uk_boundary()
    if boundary is None:
        return records
    return [r for r in records if boundary.contains(Point(float(r["lon"]), float(r["lat"])))]


def parse_firms_timestamp(acq_date: str, acq_time: str) -> datetime:
    hhmm = str(acq_time).strip().zfill(4)
    return datetime.strptime(f"{acq_date.strip()} {hhmm}", "%Y-%m-%d %H%M").replace(tzinfo=timezone.utc)


def parse_firms_csv(csv_text: str, source_name: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    reader = csv.DictReader(io.StringIO(csv_text))
    for rec in reader:
        try:
            # Drop non-vegetation FIRMS type if present (0 = presumed vegetation fire)
            ftype = rec.get("type")
            if ftype is not None and str(ftype).strip() not in ("", "0"):
                continue
            lat = float(rec["latitude"])
            lon = float(rec["longitude"])
            acq_dt = parse_firms_timestamp(rec["acq_date"], rec["acq_time"])
            rows.append(
                {
                    "source": source_name,
                    "satellite": (rec.get("satellite") or source_name).strip(),
                    "acq_time": acq_dt,
                    "lat": lat,
                    "lon": lon,
                    "frp": float(rec["frp"]) if rec.get("frp") not in (None, "") else None,
                    "bright_ti4": float(rec.get("bright_ti4") or rec.get("brightness") or 0) or None,
                    "confidence": str(rec.get("confidence") or "nominal").strip().lower(),
                    "daynight": (rec.get("daynight") or "D").strip()[:1],
                    "scan": float(rec["scan"]) if rec.get("scan") not in (None, "") else None,
                    "track": float(rec["track"]) if rec.get("track") not in (None, "") else None,
                    "landcover": int(rec["landcover"]) if rec.get("landcover") not in (None, "") else None,
                }
            )
        except (KeyError, ValueError):
            continue
    return rows


def upsert_fire_detections(db: Session, records: list[dict[str, Any]]) -> int:
    inserted = 0
    for r in records:
        exists = (
            db.query(FireDetection)
            .filter(
                FireDetection.source == r["source"],
                FireDetection.satellite == r["satellite"],
                FireDetection.acq_time == r["acq_time"],
                FireDetection.lat == r["lat"],
                FireDetection.lon == r["lon"],
            )
            .first()
        )
        if exists:
            continue
        db.add(
            FireDetection(
                **r,
                geom={"type": "Point", "coordinates": [r["lon"], r["lat"]]},
            )
        )
        inserted += 1
    db.commit()
    return inserted


def run_firms_ingest(ctx: JobContext) -> dict[str, Any]:
    settings = get_settings()
    configs = get_configs()
    aoi_bbox = configs.get("aoi", {}).get("region", {}).get("bbox", [77.5, 28.7, 81.1, 31.5])
    firms_cfg = configs.get("sources", {}).get("firms", {})
    fire_cfg = configs.get("fire", {}).get("firms", {})
    day_range = int(fire_cfg.get("day_range", 5))
    chain = list(firms_cfg.get("fallback_chain", ["VIIRS_NOAA20_NRT", "VIIRS_SNPP_NRT", "MODIS_NRT"]))

    if settings.demo_mode or not settings.firms_map_key:
        if DEMO_FIRMS_CSV.is_file():
            records = clip_to_uttarakhand(parse_firms_csv(DEMO_FIRMS_CSV.read_text(encoding="utf-8"), "VIIRS_NOAA20_DEMO"))
            inserted = upsert_fire_detections(ctx.db, records)
            if records:
                latest = max(r["acq_time"] for r in records).isoformat()
                set_watermark(ctx.db, "ingest_firms", "last_acq_time", latest)
            return {"mode": "demo", "parsed": len(records), "inserted": inserted}
        return {"mode": "demo", "parsed": 0, "inserted": 0}

    base_url = firms_cfg.get("base_url", "https://firms.modaps.eosdis.nasa.gov/api/area/csv")
    bbox_str = ",".join(str(x) for x in aoi_bbox)
    timeout = float(firms_cfg.get("timeout_seconds", 20))

    def _fetch(src_name: str) -> list[dict[str, Any]]:
        url = f"{base_url}/{settings.firms_map_key}/{src_name}/{bbox_str}/{day_range}"
        resp = httpx.get(url, timeout=timeout)
        resp.raise_for_status()
        return parse_firms_csv(resp.text, src_name)

    records, used_source, is_stale = call_with_fallback(
        ctx.db,
        chain,
        _fetch,
        cached_fallback=lambda: parse_firms_csv(DEMO_FIRMS_CSV.read_text(encoding="utf-8"), "VIIRS_CACHED")
        if DEMO_FIRMS_CSV.is_file()
        else [],
    )

    records = clip_to_uttarakhand(records)
    last_wm = get_watermark(ctx.db, "ingest_firms", "last_acq_time")
    if last_wm:
        cutoff = datetime.fromisoformat(last_wm) - timedelta(hours=2)
        records = [r for r in records if r["acq_time"] >= cutoff]

    inserted = upsert_fire_detections(ctx.db, records)
    if records:
        set_watermark(ctx.db, "ingest_firms", "last_acq_time", max(r["acq_time"] for r in records).isoformat())
    return {"mode": "live", "source": used_source, "stale": is_stale, "inserted": inserted}
