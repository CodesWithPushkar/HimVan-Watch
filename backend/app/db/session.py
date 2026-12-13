"""Database session, engine, and schema initialization (PostGIS + SQLite fallback)."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.types import Text, TypeDecorator

from backend.app.core.config import get_settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


class GeoJSONType(TypeDecorator):
    """Stores GeoJSON dict/string cleanly in SQLite Text or PostgreSQL/PostGIS.

    On PostgreSQL with PostGIS, DDL uses geometry(..., 4326) via schema.sql;
    when ORM operates across both SQLite (demo/test) and Postgres, storing/reading
    GeoJSON dicts uniformly avoids binary WKB driver divergence while preserving
    full spatial schema compatibility.
    """

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Any) -> str | None:
        if value is None:
            return None
        if isinstance(value, str):
            return value
        return json.dumps(value)

    def process_result_value(self, value: Any, dialect: Any) -> dict[str, Any] | None:
        if value is None:
            return None
        if isinstance(value, dict):
            return value
        try:
            return json.loads(value)
        except Exception:
            return None


def normalize_database_url(url: str) -> str:
    """Ensure standard Neon/Postgres URLs use the installed psycopg v3 driver."""
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    return cleaned


def _build_engine(database_url: str | None = None):
    settings = get_settings()
    url = normalize_database_url(database_url or settings.database_url)
    if url.startswith("postgresql") and settings.demo_mode and database_url is None:
        # Check whether Postgres is reachable; in demo_mode fall back to local SQLite
        try:
            probe = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 5})
            with probe.connect() as conn:
                conn.execute(text("SELECT 1"))
            probe.dispose()
        except Exception:
            fallback_path = (Path(__file__).resolve().parents[3] / "data" / "himvan_demo.db").as_posix()
            url = f"sqlite:///{fallback_path}"
    connect_args: dict[str, Any] = {}
    engine_kwargs: dict[str, Any] = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        db_path = url.replace("sqlite:///", "", 1)
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        connect_args = {"check_same_thread": False}
    elif url.startswith("postgresql"):
        # Recycle idle TLS connections before Neon/cloud serverless suspends them
        engine_kwargs["pool_recycle"] = 300
    engine = create_engine(url, connect_args=connect_args, **engine_kwargs)
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_conn, _conn_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.close()
    return engine


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db(target_engine=None) -> None:
    eng = target_engine or engine
    # Ensure models are imported before create_all
    from backend.app.models import tables  # noqa: F401

    if eng.dialect.name == "postgresql":
        try:
            with eng.begin() as conn:
                conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis;"))
        except Exception as exc:
            logger.warning("Could not enable PostGIS extension (continuing with GeoJSON Text columns): %s", exc)
    Base.metadata.create_all(bind=eng)
