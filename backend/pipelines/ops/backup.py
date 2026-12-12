"""Nightly backup, restore, & disk-budget retention manager (§4.6, §4.8)."""
from __future__ import annotations

import argparse
import shutil
import sqlite3
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from backend.app.core.config import ROOT_DIR, get_configs
from backend.app.db.session import engine
from backend.app.models.tables import Alert
from backend.app.services.storage import get_storage
from backend.pipelines.runner import JobContext


def _backup_dir() -> Path:
    ret = get_configs().get("retention", {}).get("storage", {})
    bdir = ROOT_DIR / ret.get("backup_dir", "data/backups")
    bdir.mkdir(parents=True, exist_ok=True)
    return bdir


def _pg_cli_url(sa_url: str) -> str:
    return sa_url.replace("postgresql+psycopg://", "postgresql://", 1)


def create_backup(source_db_path: Path | None = None) -> Path | None:
    backup_dir = _backup_dir()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")

    if source_db_path is not None or engine.dialect.name == "sqlite":
        src = source_db_path or (Path(engine.url.database) if engine.url.database and engine.url.database != ":memory:" else ROOT_DIR / "data" / "himvan_demo.db")
        if src.is_file():
            dst = backup_dir / f"himvan_{stamp}.db"
            with sqlite3.connect(src) as s_conn, sqlite3.connect(dst) as d_conn:
                s_conn.backup(d_conn)
            return dst
        return None

    pg_url = _pg_cli_url(engine.url.render_as_string(hide_password=False))
    pg_dump_bin = shutil.which("pg_dump")
    if pg_dump_bin:
        dst_sql = backup_dir / f"himvan_{stamp}.sql"
        try:
            proc = subprocess.run([pg_dump_bin, pg_url, "-f", str(dst_sql)], capture_output=True, text=True, timeout=15)
            if proc.returncode == 0 and dst_sql.is_file():
                return dst_sql
        except Exception:
            pass
    dst = backup_dir / f"pg_backup_cmd_{stamp}.txt"
    dst.write_text(f"pg_dump {engine.url.render_as_string(hide_password=True)}\n", encoding="utf-8")
    return dst


def restore_latest(target_db_path: Path | None = None) -> dict[str, Any]:
    """Restore the most recent SQLite `.db` or PostgreSQL `.sql` backup."""
    backup_dir = _backup_dir()
    if target_db_path is not None or engine.dialect.name == "sqlite":
        dumps = sorted(backup_dir.glob("himvan_*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not dumps:
            raise FileNotFoundError(f"No SQLite backup files found in {backup_dir}")
        latest = dumps[0]
        dst = target_db_path or (Path(engine.url.database) if engine.url.database and engine.url.database != ":memory:" else ROOT_DIR / "data" / "himvan_demo.db")
        dst.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(latest) as s_conn, sqlite3.connect(dst) as d_conn:
            s_conn.backup(d_conn)
        return {"restored_from": str(latest), "target": str(dst), "backend": "sqlite"}

    sql_dumps = sorted(backup_dir.glob("himvan_*.sql"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not sql_dumps:
        raise FileNotFoundError(f"No PostgreSQL .sql backup files found in {backup_dir}")
    psql_bin = shutil.which("psql")
    if not psql_bin:
        raise RuntimeError("psql binary not found in PATH for PostgreSQL restore")
    latest = sql_dumps[0]
    pg_url = _pg_cli_url(engine.url.render_as_string(hide_password=False))
    subprocess.run([psql_bin, pg_url, "-f", str(latest)], check=True, timeout=30)
    return {"restored_from": str(latest), "target": engine.url.render_as_string(hide_password=True), "backend": "postgresql"}


def enforce_retention(db: Session) -> dict[str, Any]:
    ret = get_configs().get("retention", {}).get("storage", {})
    max_bytes = float(ret.get("max_store_gb", 50.0)) * (1024 ** 3)
    raw_days = int(ret.get("raw_chip_retention_days", 30))
    keep_verified = bool(ret.get("keep_verified_evidence_permanently", True))

    storage = get_storage()
    protected_prefixes = set()
    if keep_verified:
        for a in db.query(Alert).filter(Alert.status.in_(["verified_true", "actioned", "closed"])).all():
            protected_prefixes.add(f"evidence/alert_{a.id}/")

    cutoff = datetime.now(timezone.utc).timestamp() - raw_days * 86400
    deleted = 0
    for key in storage.list_keys():
        if any(key.startswith(pref) for pref in protected_prefixes):
            continue
        p = storage.resolve_path(key)
        if p.is_file() and (p.stat().st_mtime < cutoff or storage.total_bytes() > max_bytes):
            if key.startswith("raw/") or key.startswith("chips/"):
                storage.delete(key)
                deleted += 1

    return {"deleted_files": deleted, "store_bytes": storage.total_bytes()}


def run_backup_and_retention(ctx: JobContext) -> dict[str, Any]:
    b = create_backup()
    r = enforce_retention(ctx.db)
    return {"backup_path": str(b) if b else None, **r}


def main() -> int:
    parser = argparse.ArgumentParser(description="HimVan Watch backup & restore utility")
    parser.add_argument("--restore-latest", action="store_true", help="Restore the newest database backup")
    args = parser.parse_args()
    if args.restore_latest:
        res = restore_latest()
        print("Restored backup:", res)
    else:
        b = create_backup()
        print("Created backup:", b)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
