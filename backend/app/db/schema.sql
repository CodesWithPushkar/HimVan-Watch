-- HimVan Watch PostGIS Schema (SRID 4326)
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS admin_units (
  id serial PRIMARY KEY,
  level text NOT NULL,
  name text NOT NULL,
  parent_id int NULL,
  geom geometry(MultiPolygon, 4326)
);

CREATE TABLE IF NOT EXISTS protected_areas (
  id serial PRIMARY KEY,
  name text NOT NULL,
  category text NOT NULL,
  geom geometry(MultiPolygon, 4326)
);

CREATE TABLE IF NOT EXISTS fire_detections (
  id bigserial PRIMARY KEY,
  source text NOT NULL,
  satellite text NOT NULL,
  acq_time timestamptz NOT NULL,
  lat double precision NOT NULL,
  lon double precision NOT NULL,
  frp real,
  bright_ti4 real,
  confidence text,
  daynight char(1),
  scan real,
  track real,
  landcover int,
  forest_likelihood real,
  geom geometry(Point, 4326),
  UNIQUE (source, satellite, acq_time, lat, lon)
);

CREATE TABLE IF NOT EXISTS fire_events (
  id bigserial PRIMARY KEY,
  first_seen timestamptz NOT NULL,
  last_seen timestamptz NOT NULL,
  status text NOT NULL, -- active|contained|extinct
  hotspot_count int NOT NULL DEFAULT 1,
  max_frp real,
  forest_likelihood real,
  size_class text NOT NULL DEFAULT 'small', -- small|large
  burned_area_ha real DEFAULT 0,
  severity jsonb,
  geom geometry(MultiPolygon, 4326),
  centroid geometry(Point, 4326)
);

CREATE TABLE IF NOT EXISTS fire_spread_forecasts (
  id bigserial PRIMARY KEY,
  event_id bigint REFERENCES fire_events(id) ON DELETE CASCADE,
  issued_at timestamptz NOT NULL,
  horizon_h int NOT NULL,
  geom geometry(MultiPolygon, 4326),
  assumptions jsonb
);

CREATE TABLE IF NOT EXISTS fire_risk_cells (
  cell_id bigint NOT NULL,
  valid_date date NOT NULL,
  horizon_d int NOT NULL,
  risk real NOT NULL,
  uncertainty real,
  top_factors jsonb,
  geom geometry(Polygon, 4326),
  PRIMARY KEY (cell_id, valid_date, horizon_d)
);

CREATE TABLE IF NOT EXISTS disturbances (
  id bigserial PRIMARY KEY,
  first_detected date NOT NULL,
  last_confirmed date NOT NULL,
  area_ha real NOT NULL,
  confidence text NOT NULL,
  conf_score real NOT NULL,
  sources text[],
  cause text NOT NULL,
  cause_probs jsonb,
  uncertainty real,
  scene_ids text[],
  evidence jsonb,
  geom geometry(MultiPolygon, 4326),
  status text NOT NULL DEFAULT 'candidate'
);

CREATE TABLE IF NOT EXISTS regen_sites (
  id bigserial PRIMARY KEY,
  disturbance_id bigint NULL,
  name text NOT NULL,
  geom geometry(MultiPolygon, 4326),
  baseline jsonb
);

CREATE TABLE IF NOT EXISTS regen_status (
  site_id bigint REFERENCES regen_sites(id) ON DELETE CASCADE,
  as_of date NOT NULL,
  recovery_fraction real NOT NULL,
  relative_to_control real NOT NULL,
  trend real NOT NULL,
  class text NOT NULL,
  series jsonb,
  PRIMARY KEY (site_id, as_of)
);

CREATE TABLE IF NOT EXISTS alerts (
  id bigserial PRIMARY KEY,
  type text NOT NULL,
  ref_table text NOT NULL,
  ref_id bigint NOT NULL,
  division_id int NULL,
  priority_score real NOT NULL DEFAULT 0,
  reasons jsonb,
  status text NOT NULL DEFAULT 'new', -- new|assigned|verified_true|verified_false|actioned|closed
  assigned_to int NULL,
  escalation_level int NOT NULL DEFAULT 0,
  acknowledged_at timestamptz,
  dedupe_key text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  evidence_urls text[],
  evidence_sha256 text,
  geom geometry(Geometry, 4326)
);

CREATE TABLE IF NOT EXISTS alert_events (
  id bigserial PRIMARY KEY,
  alert_id bigint REFERENCES alerts(id) ON DELETE CASCADE,
  at timestamptz NOT NULL DEFAULT now(),
  actor text NOT NULL,
  action text NOT NULL,
  detail jsonb
);

CREATE TABLE IF NOT EXISTS suppression_zones (
  id serial PRIMARY KEY,
  reason text NOT NULL,
  created_from_alert bigint NULL,
  approved_by int NULL,
  geom geometry(MultiPolygon, 4326),
  expires_at date
);

CREATE TABLE IF NOT EXISTS field_reports (
  id bigserial PRIMARY KEY,
  alert_id bigint REFERENCES alerts(id) ON DELETE CASCADE,
  user_id int NULL,
  verdict text NOT NULL,
  cause text,
  notes text,
  photos text[],
  lat double precision,
  lon double precision,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS users (
  id serial PRIMARY KEY,
  name text NOT NULL,
  role text NOT NULL,
  division_id int NULL,
  telegram_chat_id text,
  email text UNIQUE NOT NULL,
  language text NOT NULL DEFAULT 'en',
  pw_hash text NOT NULL
);

CREATE TABLE IF NOT EXISTS camera_nodes (
  id serial PRIMARY KEY,
  name text NOT NULL,
  lat double precision NOT NULL,
  lon double precision NOT NULL,
  heading_deg real,
  fov_deg real
);

CREATE TABLE IF NOT EXISTS drone_missions (
  id serial PRIMARY KEY,
  alert_id bigint NULL,
  captured_at timestamptz NOT NULL,
  ortho_cog_url text,
  dsm_cog_url text,
  notes text
);

CREATE TABLE IF NOT EXISTS rasters (
  id serial PRIMARY KEY,
  kind text NOT NULL,
  scene_id text,
  acquired_at timestamptz,
  path text NOT NULL,
  meta jsonb
);

CREATE TABLE IF NOT EXISTS job_runs (
  id serial PRIMARY KEY,
  job text NOT NULL,
  started_at timestamptz NOT NULL,
  finished_at timestamptz,
  status text NOT NULL,
  stats jsonb,
  git_sha text
);

CREATE TABLE IF NOT EXISTS job_watermarks (
  job text NOT NULL,
  key text NOT NULL,
  last_value text NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (job, key)
);

CREATE TABLE IF NOT EXISTS source_health (
  source text PRIMARY KEY,
  last_success timestamptz,
  last_error text,
  consecutive_failures int NOT NULL DEFAULT 0,
  status text NOT NULL DEFAULT 'healthy',
  cooldown_until timestamptz
);

CREATE TABLE IF NOT EXISTS model_registry (
  id serial PRIMARY KEY,
  name text NOT NULL,
  version text NOT NULL,
  trained_at timestamptz NOT NULL DEFAULT now(),
  metrics jsonb,
  status text NOT NULL, -- champion|challenger|retired
  artifact_url text NOT NULL
);

CREATE TABLE IF NOT EXISTS threshold_proposals (
  id serial PRIMARY KEY,
  created_at timestamptz NOT NULL DEFAULT now(),
  params jsonb NOT NULL,
  rationale text NOT NULL,
  status text NOT NULL DEFAULT 'pending',
  decided_by int NULL
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_admin_units_geom ON admin_units USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_protected_areas_geom ON protected_areas USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_fire_detections_geom ON fire_detections USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_fire_detections_time ON fire_detections (acq_time);
CREATE INDEX IF NOT EXISTS idx_fire_events_geom ON fire_events USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_fire_events_time ON fire_events (last_seen);
CREATE INDEX IF NOT EXISTS idx_fire_spread_geom ON fire_spread_forecasts USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_fire_risk_geom ON fire_risk_cells USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_disturbances_geom ON disturbances USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_regen_sites_geom ON regen_sites USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_alerts_geom ON alerts USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_alerts_dedupe ON alerts (dedupe_key);
CREATE INDEX IF NOT EXISTS idx_alerts_created ON alerts (created_at);
CREATE INDEX IF NOT EXISTS idx_suppression_geom ON suppression_zones USING GIST (geom);
