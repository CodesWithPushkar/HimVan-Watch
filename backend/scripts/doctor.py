"""Diagnostic command (`make doctor`) checking DB, keys, disk, and optional integrations."""
from __future__ import annotations

import os
import platform
import shutil
import sys
from pathlib import Path

from sqlalchemy import text

from backend.app.core.config import ROOT_DIR, get_configs, get_settings
from backend.app.db.session import engine


def run_doctor() -> dict:
    settings = get_settings()
    configs = get_configs()
    checks: list[dict] = []

    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    checks.append({"name": "python", "status": "ok" if sys.version_info >= (3, 10) else "warn", "detail": py_ver})

    # Database check
    db_status = "ok"
    db_detail = engine.url.render_as_string(hide_password=True)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            if engine.dialect.name == "postgresql":
                has_postgis = conn.execute(
                    text("SELECT EXISTS(SELECT 1 FROM pg_extension WHERE extname='postgis')")
                ).scalar()
                if not has_postgis:
                    db_status = "warn"
                    db_detail += " (PostGIS extension not enabled yet)"
    except Exception as exc:
        db_status = "warn" if settings.demo_mode else "error"
        db_detail = f"Unreachable ({exc}). " + (
            "Windows: winget install PostgreSQL.PostgreSQL.16 (and PostGIS via StackBuilder) | "
            "Ubuntu: sudo apt install postgresql-16 postgresql-16-postgis-3"
        )
    checks.append({"name": "database", "status": db_status, "detail": db_detail})

    # Storage & disk budget
    store_path = Path(settings.storage_path)
    store_path.mkdir(parents=True, exist_ok=True)
    usage = shutil.disk_usage(store_path)
    free_gb = round(usage.free / (1024 ** 3), 2)
    cap_gb = configs.get("retention", {}).get("storage", {}).get("max_store_gb", 50.0)
    checks.append({
        "name": "disk_budget",
        "status": "ok" if free_gb >= 2.0 else "warn",
        "detail": f"{free_gb} GB free (retention cap {cap_gb} GB)",
    })

    # Optional keys (graceful degradation)
    optional_keys = [
        ("FIRMS_MAP_KEY", settings.firms_map_key, "Live NASA FIRMS hotspots disabled; demo replay still works"),
        ("TELEGRAM_BOT_TOKEN", settings.telegram_bot_token, "Live Telegram alerts disabled; in-app demo notifications active"),
        ("SMTP_HOST", settings.smtp_host, "SMTP email digests disabled; logged locally"),
    ]
    for env_name, val, disabled_msg in optional_keys:
        if val and not val.startswith("change-me"):
            checks.append({"name": env_name, "status": "ok", "detail": "configured"})
        else:
            checks.append({"name": env_name, "status": "disabled", "detail": disabled_msg})

    return {"os": platform.system(), "demo_mode": settings.demo_mode, "checks": checks}


def main() -> int:
    report = run_doctor()
    print(f"HimVan Watch Doctor ({report['os']}, DEMO_MODE={report['demo_mode']})")
    print("-" * 72)
    has_error = False
    for c in report["checks"]:
        tag = c["status"].upper().ljust(8)
        print(f"[{tag}] {c['name']:20s} {c['detail']}")
        if c["status"] == "error":
            has_error = True
    return 1 if has_error else 0


if __name__ == "__main__":
    raise SystemExit(main())
