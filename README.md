# HimVan Watch — AI Forest Health & Fire Intelligence for Uttarakhand

Autonomous satellite, GIS, weather, and field-verification platform for Uttarakhand (`77.5, 28.7, 81.1, 31.5`).

## Architecture & Implemented Phases

- **Phase 1 — Foundation & Automation Core:** PostgreSQL/PostGIS + SQLite fallback ORM (`backend/app/models/tables.py`), YAML config store (`config/*.yaml`), JWT + RBAC (`viewer` coarse redaction for unverified felling), DAG `PipelineRunner` with locks/watermarks/exponential retries, `source_health` circuit breakers, single-process APScheduler (`autopilot.py`), `/api/v1/health/deep`.
- **Phase 2 — 3D Command Frontend (`frontend/`):** Next.js 16 + MapLibre GL JS 6.7.0 3D Terrarium DEM terrain (`1.0×–3.0×` exaggeration, `37°` default dark cartographic relief), 466-vertex OpenStreetMap Uttarakhand boundary + soft outer vignette, stream-ordered glowing rivers with flow shimmer, multi-tier pine canopy tints, glass cluster badges, heatmap + pulsing confidence fire cores + spread cones + `2 km` village buffers, decluttered 2-line glass-pill alert callouts, compact left/right 54px icon rails, collapsible bottom time scrubber, Twilio-ready alert/voice dispatch modal, Field PWA (`/field`), Analytics (`/analytics`), Admin (`/admin`), and Credits (`/credits`).
- **Phase 3 — Fire Intelligence (M1, M2, M3):** FIRMS NRT/archive ingestion + fallback chain, `forest_likelihood` filtering, DBSCAN haversine clustering & event lifecycle, `dNBR` burn-scar classification, Numba-accelerated Dijkstra fire spread nowcast (`+1/+3/+6 h`), Open-Meteo + Canadian FWI, LightGBM 1 km fire-risk model + isotonic calibration + split-conformal uncertainty + model card (`backend/ml/model_cards/fire_risk.md`).
- **Phase 4 — Illegal Felling / Degradation & Field Loop (M4):** Sentinel-2 L2A & Sentinel-1 RTC preprocessing (SCL, `cos_i` topographic illumination, NDVI/NBR/NDMI/BSI, 3-yr DOY MAD baseline, S1 speckle & slope weighting), optical+radar Stage 1 fusion & morphological polygonization, transparent Stage 2a cause rules + Stage 2b LightGBM, SHA-256 hashed PNG/PDF evidence packs, auto-assignment with daily ranger budget, escalation ladder, bilingual EN/HI notifications & daily brief, `/field` offline PWA + multipart photo upload.
- **Phase 5 — Regeneration, Priority & Self-Improvement (M5 + Ops):** Matched-control regeneration tracking + Theil–Sen trend + `regen_stagnant` alerts, 7-factor weighted priority engine, weekly active learning selection, champion/challenger retraining gate + rollback, PSI/KS drift monitor, guard-railed threshold proposals (Admin approval required), backup/retention, and `backend/scripts/evaluate.py`.
- **Phase 6 — Optional Advanced Modules:** Stage 1b PyTorch/Prithvi-EO-2.0 promotion gate (`backend/pipelines/degradation/segmentation_optional/`), Landsat C2 L2 adapter, Drone CHM (`DSM - DTM`), and edge smoke-camera API (`POST /api/v1/camera/detections`).

## Quickstart (Offline Demo Mode)

```powershell
# 1. Backend bootstrap (copies .env, creates DB, seeds Uttarakhand fire/felling/regen demo bundle)
.\.venv\Scripts\python.exe -m backend.scripts.bootstrap

# 2. Run API server
.\.venv\Scripts\uvicorn.exe backend.app.main:app --reload --port 8000

# 3. Optional: Run autonomous scheduler loop
.\.venv\Scripts\python.exe -m backend.pipelines.autopilot

# 4. Run frontend
cd frontend
npm run dev
```

## Validation & Evaluation

```powershell
# Backend tests (all phases)
.\.venv\Scripts\python.exe -m pytest backend/tests -v

# Generate evaluation report (backend/ml/eval/evaluation_report.md)
.\.venv\Scripts\python.exe -m backend.scripts.evaluate

# Frontend checks
cd frontend
npm test
npx tsc --noEmit
npm run build
npm run test:e2e
```

## Demo Credentials
- `admin@demo` / `demo1234` (Admin)
- `officer@demo` / `demo1234` (Divisional Officer — Pauri Garhwal)
- `ranger@demo` / `demo1234` (Beat Ranger — Hindi default)
- `viewer@demo` / `demo1234` (Viewer — unverified felling locations coarsened)

## Known Limitations
- Satellite fire detection (375 m / 1 km) is coarse; small pine-litter ground fires can be missed.
- Optical degradation detection is cloud-limited during monsoon; Sentinel-1 radar is noisier on steep slopes (>45°).
- All felling alerts and cause classifications are **estimates until ranger-verified**; automated systems never auto-close an alert as `verified_true`.
- Spread forecasts are heuristic scenario estimates until calibrated on ≥ 10 local extinct fires.
- Demo evaluation metrics reflect replayed/seeded Uttarakhand data until live satellite + ranger field verdicts accumulate.
