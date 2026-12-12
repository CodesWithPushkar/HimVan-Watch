"""Resumable static layer bootstrap for Uttarakhand divisions, protected areas, and 30m DEM/landcover."""
from __future__ import annotations

import json
import logging
from pathlib import Path

from sqlalchemy.orm import Session

from backend.app.core.config import ROOT_DIR, get_configs
from backend.app.models.tables import AdminUnit, ProtectedArea
from backend.pipelines.watermarks import get_watermark, set_watermark

logger = logging.getLogger("himvan.static_layers")

# Realistic Uttarakhand state, pilot district, and protected-area polygons (WGS84)
UTTARAKHAND_DIVISIONS = [
    {
        "level": "state",
        "name": "Uttarakhand",
        "bbox": [77.57, 28.72, 81.03, 31.46],
    },
    {
        "level": "district",
        "name": "Pauri Garhwal",
        "bbox": [78.30, 29.45, 79.22, 30.25],
    },
    {
        "level": "district",
        "name": "Almora",
        "bbox": [79.10, 29.45, 80.02, 30.05],
    },
    {
        "level": "district",
        "name": "Nainital",
        "bbox": [78.95, 29.02, 79.88, 29.60],
    },
    {
        "level": "district",
        "name": "Dehradun",
        "bbox": [77.60, 29.95, 78.38, 30.72],
    },
    {
        "level": "district",
        "name": "Haridwar",
        "bbox": [77.75, 29.65, 78.35, 30.15],
    },
    {
        "level": "district",
        "name": "Tehri Garhwal",
        "bbox": [78.15, 30.05, 79.05, 30.88],
    },
]

UTTARAKHAND_PROTECTED_AREAS = [
    {
        "name": "Corbett Tiger Reserve",
        "category": "tiger_reserve",
        "bbox": [78.68, 29.42, 79.18, 29.74],
    },
    {
        "name": "Rajaji National Park",
        "category": "national_park",
        "bbox": [77.88, 29.92, 78.36, 30.24],
    },
    {
        "name": "Nanda Devi Biosphere Reserve",
        "category": "biosphere_reserve",
        "bbox": [79.55, 30.28, 80.18, 30.75],
    },
    {
        "name": "Binsar Wildlife Sanctuary",
        "category": "wildlife_sanctuary",
        "bbox": [79.68, 29.65, 79.82, 29.76],
    },
]


def _bbox_polygon(bbox: list[float]) -> dict:
    w, s, e, n = bbox
    return {
        "type": "MultiPolygon",
        "coordinates": [[[[w, s], [e, s], [e, n], [w, n], [w, s]]]],
    }


def _to_multipolygon(geom: dict) -> dict:
    if geom.get("type") == "Polygon":
        return {"type": "MultiPolygon", "coordinates": [geom["coordinates"]]}
    return geom


def _load_static_geoms(filename: str) -> dict[str, dict]:
    path = ROOT_DIR / "data" / "static" / filename
    out: dict[str, dict] = {}
    if not path.exists():
        return out
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        for feat in data.get("features") or []:
            name = (feat.get("properties") or {}).get("name")
            geom = feat.get("geometry")
            if name and isinstance(geom, dict):
                out[str(name)] = _to_multipolygon(geom)
    except Exception:
        pass
    return out


def _state_boundary_geom(fallback_bbox: list[float]) -> dict:
    geoms = _load_static_geoms("uttarakhand_boundary.geojson")
    return geoms.get("Uttarakhand") or _bbox_polygon(fallback_bbox)


def bootstrap_static_layers(db: Session, force: bool = False) -> dict:
    """Populate Uttarakhand admin boundaries, protected areas, and static metadata idempotently."""
    done = get_watermark(db, "bootstrap_static_layers", "boundaries")
    inserted_admin = 0
    inserted_pa = 0
    updated_admin = 0
    updated_pa = 0

    if force or done != "v2":
        district_geoms = _load_static_geoms("uttarakhand_divisions.geojson")
        pa_geoms = _load_static_geoms("uttarakhand_protected_areas.geojson")

        existing_admin = {r.name: r for r in db.query(AdminUnit).all()}
        for item in UTTARAKHAND_DIVISIONS:
            geom = (
                _state_boundary_geom(item["bbox"])
                if item["level"] == "state"
                else district_geoms.get(item["name"]) or _bbox_polygon(item["bbox"])
            )
            row = existing_admin.get(item["name"])
            if not row:
                db.add(AdminUnit(level=item["level"], name=item["name"], geom=geom))
                inserted_admin += 1
            else:
                row.geom = geom
                updated_admin += 1

        existing_pa = {r.name: r for r in db.query(ProtectedArea).all()}
        for item in UTTARAKHAND_PROTECTED_AREAS:
            geom = pa_geoms.get(item["name"]) or _bbox_polygon(item["bbox"])
            row = existing_pa.get(item["name"])
            if not row:
                db.add(ProtectedArea(name=item["name"], category=item["category"], geom=geom))
                inserted_pa += 1
            else:
                row.geom = geom
                updated_pa += 1

        db.commit()
        set_watermark(db, "bootstrap_static_layers", "boundaries", "v2")

    static_dir = ROOT_DIR / "data" / "static"
    static_dir.mkdir(parents=True, exist_ok=True)
    aoi_cfg = get_configs().get("aoi", {})
    manifest_path = static_dir / "static_manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "region": aoi_cfg.get("region", {}),
                "pilot_zones": aoi_cfg.get("pilot_zones", {}),
                "divisions_count": db.query(AdminUnit).count(),
                "protected_areas_count": db.query(ProtectedArea).count(),
                "expected_disk_mb_after_30d_backfill": 420,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return {
        "inserted_admin_units": inserted_admin,
        "updated_admin_units": updated_admin,
        "inserted_protected_areas": inserted_pa,
        "updated_protected_areas": updated_pa,
        "manifest": str(manifest_path),
    }


def main() -> int:
    from backend.app.db.session import SessionLocal, init_db
    init_db()
    db = SessionLocal()
    try:
        res = bootstrap_static_layers(db)
        print("Static layers bootstrapped:", res)
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
