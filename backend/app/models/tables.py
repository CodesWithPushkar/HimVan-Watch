"""SQLAlchemy ORM models matching section 7 PostGIS schema."""
from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.db.session import Base, GeoJSONType


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AdminUnit(Base):
    __tablename__ = "admin_units"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    level: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    parent_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    geom: Mapped[dict | None] = mapped_column(GeoJSONType, nullable=True)


class ProtectedArea(Base):
    __tablename__ = "protected_areas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    geom: Mapped[dict | None] = mapped_column(GeoJSONType, nullable=True)


class FireDetection(Base):
    __tablename__ = "fire_detections"
    __table_args__ = (
        UniqueConstraint("source", "satellite", "acq_time", "lat", "lon", name="uq_fire_det_natural"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    satellite: Mapped[str] = mapped_column(String(64), nullable=False)
    acq_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    frp: Mapped[float | None] = mapped_column(Float, nullable=True)
    bright_ti4: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence: Mapped[str | None] = mapped_column(String(16), nullable=True)
    daynight: Mapped[str | None] = mapped_column(String(1), nullable=True)
    scan: Mapped[float | None] = mapped_column(Float, nullable=True)
    track: Mapped[float | None] = mapped_column(Float, nullable=True)
    landcover: Mapped[int | None] = mapped_column(Integer, nullable=True)
    forest_likelihood: Mapped[float | None] = mapped_column(Float, nullable=True)
    geom: Mapped[dict | None] = mapped_column(GeoJSONType, nullable=True)


class FireEvent(Base):
    __tablename__ = "fire_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    hotspot_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    max_frp: Mapped[float | None] = mapped_column(Float, nullable=True)
    forest_likelihood: Mapped[float | None] = mapped_column(Float, nullable=True)
    size_class: Mapped[str] = mapped_column(String(16), nullable=False, default="small")
    burned_area_ha: Mapped[float | None] = mapped_column(Float, nullable=True, default=0.0)
    severity: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    geom: Mapped[dict | None] = mapped_column(GeoJSONType, nullable=True)
    centroid: Mapped[dict | None] = mapped_column(GeoJSONType, nullable=True)


class FireSpreadForecast(Base):
    __tablename__ = "fire_spread_forecasts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("fire_events.id", ondelete="CASCADE"), nullable=False, index=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    horizon_h: Mapped[int] = mapped_column(Integer, nullable=False)
    geom: Mapped[dict | None] = mapped_column(GeoJSONType, nullable=True)
    assumptions: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class FireRiskCell(Base):
    __tablename__ = "fire_risk_cells"

    cell_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    valid_date: Mapped[date] = mapped_column(Date, primary_key=True)
    horizon_d: Mapped[int] = mapped_column(Integer, primary_key=True)
    risk: Mapped[float] = mapped_column(Float, nullable=False)
    uncertainty: Mapped[float | None] = mapped_column(Float, nullable=True)
    top_factors: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    geom: Mapped[dict | None] = mapped_column(GeoJSONType, nullable=True)


class Disturbance(Base):
    __tablename__ = "disturbances"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    first_detected: Mapped[date] = mapped_column(Date, nullable=False)
    last_confirmed: Mapped[date] = mapped_column(Date, nullable=False)
    area_ha: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[str] = mapped_column(String(24), nullable=False)
    conf_score: Mapped[float] = mapped_column(Float, nullable=False)
    sources: Mapped[list | None] = mapped_column(JSON, nullable=True)
    cause: Mapped[str] = mapped_column(String(32), nullable=False)
    cause_probs: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    uncertainty: Mapped[float | None] = mapped_column(Float, nullable=True)
    scene_ids: Mapped[list | None] = mapped_column(JSON, nullable=True)
    evidence: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    geom: Mapped[dict | None] = mapped_column(GeoJSONType, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="candidate")


class RegenSite(Base):
    __tablename__ = "regen_sites"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    disturbance_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    geom: Mapped[dict | None] = mapped_column(GeoJSONType, nullable=True)
    baseline: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class RegenStatus(Base):
    __tablename__ = "regen_status"

    site_id: Mapped[int] = mapped_column(ForeignKey("regen_sites.id", ondelete="CASCADE"), primary_key=True)
    as_of: Mapped[date] = mapped_column(Date, primary_key=True)
    recovery_fraction: Mapped[float] = mapped_column(Float, nullable=False)
    relative_to_control: Mapped[float] = mapped_column(Float, nullable=False)
    trend: Mapped[float] = mapped_column(Float, nullable=False)
    cls: Mapped[str] = mapped_column("class", String(32), nullable=False)
    series: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    ref_table: Mapped[str] = mapped_column(String(48), nullable=False)
    ref_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    division_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    priority_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0, index=True)
    reasons: Mapped[list | dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="new", index=True)
    assigned_to: Mapped[int | None] = mapped_column(Integer, nullable=True)
    escalation_level: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    dedupe_key: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    evidence_urls: Mapped[list | None] = mapped_column(JSON, nullable=True)
    evidence_sha256: Mapped[str | None] = mapped_column(String(128), nullable=True)
    geom: Mapped[dict | None] = mapped_column(GeoJSONType, nullable=True)


class AlertEvent(Base):
    __tablename__ = "alert_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alert_id: Mapped[int] = mapped_column(ForeignKey("alerts.id", ondelete="CASCADE"), nullable=False, index=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    actor: Mapped[str] = mapped_column(String(128), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    detail: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class SuppressionZone(Base):
    __tablename__ = "suppression_zones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_from_alert: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    approved_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    geom: Mapped[dict | None] = mapped_column(GeoJSONType, nullable=True)
    expires_at: Mapped[date | None] = mapped_column(Date, nullable=True)


class FieldReport(Base):
    __tablename__ = "field_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alert_id: Mapped[int] = mapped_column(ForeignKey("alerts.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    verdict: Mapped[str] = mapped_column(String(32), nullable=False)
    cause: Mapped[str | None] = mapped_column(String(64), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    photos: Mapped[list | None] = mapped_column(JSON, nullable=True)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    division_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    telegram_chat_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    email: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    language: Mapped[str] = mapped_column(String(8), nullable=False, default="en")
    pw_hash: Mapped[str] = mapped_column(String(256), nullable=False)


class CameraNode(Base):
    __tablename__ = "camera_nodes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    heading_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    fov_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_detection: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class DroneMission(Base):
    __tablename__ = "drone_missions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alert_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ortho_cog_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    dsm_cog_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class Raster(Base):
    __tablename__ = "rasters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(64), nullable=False)
    scene_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    acquired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    path: Mapped[str] = mapped_column(Text, nullable=False)
    meta: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class JobRun(Base):
    __tablename__ = "job_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job: Mapped[str] = mapped_column(String(96), nullable=False, index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    stats: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    git_sha: Mapped[str | None] = mapped_column(String(32), nullable=True)


class JobWatermark(Base):
    __tablename__ = "job_watermarks"

    job: Mapped[str] = mapped_column(String(96), primary_key=True)
    key: Mapped[str] = mapped_column(String(96), primary_key=True)
    last_value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class SourceHealth(Base):
    __tablename__ = "source_health"

    source: Mapped[str] = mapped_column(String(64), primary_key=True)
    last_success: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    consecutive_failures: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="healthy")
    cooldown_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ModelRegistry(Base):
    __tablename__ = "model_registry"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    metrics: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    artifact_url: Mapped[str] = mapped_column(Text, nullable=False)


class ThresholdProposal(Base):
    __tablename__ = "threshold_proposals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    params: Mapped[dict] = mapped_column(JSON, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    decided_by: Mapped[int | None] = mapped_column(Integer, nullable=True)


class NotificationLog(Base):
    __tablename__ = "notifications_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    recipient: Mapped[str | None] = mapped_column(String(160), nullable=True)
    alert_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    language: Mapped[str] = mapped_column(String(8), nullable=False, default="en")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    meta: Mapped[dict | None] = mapped_column(JSON, nullable=True)
