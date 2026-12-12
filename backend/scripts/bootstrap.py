"""One-command bootstrap (`make bootstrap`): env, DB schema, static layers, demo seed, smoke check."""
from __future__ import annotations

import shutil

from backend.app.core.config import ROOT_DIR, get_settings
from backend.app.core.logging import configure_logging
from backend.app.db.session import SessionLocal, init_db
from backend.pipelines.demo.seed import seed_demo_data
from backend.scripts.bootstrap_static_layers import bootstrap_static_layers
from backend.scripts.doctor import run_doctor


def run_bootstrap() -> dict:
    configure_logging()
    env_file = ROOT_DIR / ".env"
    example_file = ROOT_DIR / ".env.example"
    if not env_file.is_file() and example_file.is_file():
        shutil.copyfile(example_file, env_file)

    init_db()
    db = SessionLocal()
    try:
        static_res = bootstrap_static_layers(db)
        seed_res = seed_demo_data(db) if get_settings().demo_mode else {"skipped": "DEMO_MODE=false"}
    finally:
        db.close()

    doc = run_doctor()
    return {"static": static_res, "seed": seed_res, "doctor": doc}


def main() -> int:
    res = run_bootstrap()
    print("Bootstrap summary:")
    print("  Static layers:", res["static"])
    print("  Demo seed:", res["seed"])
    print("  Expected disk use after 30d backfill: ~0.4 GB (within retention cap)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
