"""FastAPI application entrypoint for HimVan Watch."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.v1 import admin, alerts, auth, degradation, edge_drone, field, fires, health, layers, regen, stats
from backend.app.core.logging import configure_logging
from backend.app.db.session import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging()
    init_db()
    yield


app = FastAPI(
    title="HimVan Watch API",
    version="0.1.0",
    description="Autonomous Forest Health & Fire Intelligence for Uttarakhand",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API_PREFIX = "/api/v1"
app.include_router(health.router, prefix=API_PREFIX)
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(alerts.router, prefix=API_PREFIX)
app.include_router(fires.router, prefix=API_PREFIX)
app.include_router(degradation.router, prefix=API_PREFIX)
app.include_router(regen.router, prefix=API_PREFIX)
app.include_router(field.router, prefix=API_PREFIX)
app.include_router(edge_drone.router, prefix=API_PREFIX)
app.include_router(layers.router, prefix=API_PREFIX)
app.include_router(stats.router, prefix=API_PREFIX)
app.include_router(admin.router, prefix=API_PREFIX)
