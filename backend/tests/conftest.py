"""Pytest fixtures for HimVan Watch backend tests."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from backend.app.db.session import Base, _build_engine, get_db
from backend.app.main import app
from backend.pipelines.demo.seed import seed_demo_data


@pytest.fixture()
def db_session(tmp_path):
    db_file = tmp_path / "test_himvan.db"
    eng = _build_engine(f"sqlite:///{db_file.as_posix()}")
    from backend.app.models import tables  # noqa: F401
    Base.metadata.create_all(bind=eng)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    db = TestingSessionLocal()
    seed_demo_data(db, full_bundle=False)
    try:
        yield db
    finally:
        db.close()
        eng.dispose()


@pytest.fixture()
def client(db_session):
    def _override_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()
