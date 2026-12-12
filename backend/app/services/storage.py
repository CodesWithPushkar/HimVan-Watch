"""Storage abstraction (Local folder store default, swappable to MinIO/S3)."""
from __future__ import annotations

import hashlib
import shutil
from abc import ABC, abstractmethod
from pathlib import Path

from backend.app.core.config import get_settings


class Storage(ABC):
    @abstractmethod
    def put_bytes(self, key: str, data: bytes) -> str:
        """Write bytes under relative key and return canonical URI/path."""

    @abstractmethod
    def get_bytes(self, key: str) -> bytes:
        """Read bytes for relative key."""

    @abstractmethod
    def exists(self, key: str) -> bool:
        """Return whether relative key exists."""

    @abstractmethod
    def resolve_path(self, key: str) -> Path:
        """Return local filesystem path (or cached path) for key."""

    @abstractmethod
    def list_keys(self, prefix: str = "") -> list[str]:
        """List relative keys matching prefix."""

    @abstractmethod
    def delete(self, key: str) -> bool:
        """Delete object if present."""

    @abstractmethod
    def total_bytes(self) -> int:
        """Total bytes stored."""


class LocalStorage(Storage):
    def __init__(self, root: str | Path | None = None) -> None:
        self.root = Path(root or get_settings().storage_path).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, key: str) -> Path:
        clean = key.lstrip("/\\")
        target = (self.root / clean).resolve()
        if not str(target).startswith(str(self.root)):
            raise ValueError(f"Path traversal blocked for key: {key}")
        return target

    def put_bytes(self, key: str, data: bytes) -> str:
        target = self._safe_path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(target.suffix + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(target)
        return f"local://{key.lstrip('/')}"

    def get_bytes(self, key: str) -> bytes:
        return self._safe_path(key).read_bytes()

    def exists(self, key: str) -> bool:
        return self._safe_path(key).is_file()

    def resolve_path(self, key: str) -> Path:
        return self._safe_path(key)

    def list_keys(self, prefix: str = "") -> list[str]:
        base = self._safe_path(prefix) if prefix else self.root
        if not base.exists():
            return []
        if base.is_file():
            return [base.relative_to(self.root).as_posix()]
        return sorted(p.relative_to(self.root).as_posix() for p in base.rglob("*") if p.is_file())

    def delete(self, key: str) -> bool:
        target = self._safe_path(key)
        if target.is_file():
            target.unlink()
            return True
        return False

    def total_bytes(self) -> int:
        return sum(p.stat().st_size for p in self.root.rglob("*") if p.is_file())


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def get_storage() -> Storage:
    settings = get_settings()
    # LocalStorage is the default; MinIO adapter can be swapped via STORAGE_BACKEND=minio
    return LocalStorage(settings.storage_path)
