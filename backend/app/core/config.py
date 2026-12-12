"""Configuration loader for HimVan Watch (.env + config/*.yaml)."""
from __future__ import annotations

import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]
CONFIG_DIR = ROOT_DIR / "config"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = f"sqlite:///{(ROOT_DIR / 'data' / 'himvan_demo.db').as_posix()}"
    storage_backend: str = "local"
    storage_path: str = str(ROOT_DIR / "data" / "store")
    run_mode: str = "autopilot"
    redis_url: str = "redis://localhost:6379/0"
    titiler_url: str = "http://localhost:8001"

    firms_map_key: str = ""
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_pass: str = ""
    smtp_from: str = "himvan-watch@local"
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""
    camera_api_key: str = "dev-camera-key"

    demo_mode: bool = True
    auto_demo_fallback: bool = True
    backfill_days: int = 30
    jwt_secret: str = "himvan-dev-secret-change-in-prod-32chars"


YAML_NAMES = (
    "aoi",
    "fire",
    "degradation",
    "priority",
    "schedule",
    "retention",
    "automation",
    "sources",
)


def load_yaml_configs(config_dir: Path = CONFIG_DIR) -> dict[str, dict[str, Any]]:
    configs: dict[str, dict[str, Any]] = {}
    for name in YAML_NAMES:
        path = config_dir / f"{name}.yaml"
        if path.is_file():
            with path.open("r", encoding="utf-8") as fh:
                configs[name] = yaml.safe_load(fh) or {}
        else:
            configs[name] = {}
    return configs


def compute_config_hash(configs: dict[str, dict[str, Any]]) -> str:
    canonical = json.dumps(configs, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


@lru_cache(maxsize=1)
def get_configs() -> dict[str, dict[str, Any]]:
    return load_yaml_configs()


def get_config_hash() -> str:
    return compute_config_hash(get_configs())
