from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select, text

from app.api.v1 import drones, pipeline, stats
from app.core.config import get_settings
from app.db.models import DroneRecord
from app.db.session import SessionLocal
from app.pipeline.runner import run_pipeline
from app.pipeline.sources.json_file import JsonFileSource


def _seed_if_empty() -> None:
    """Run the ingestion pipeline against the bundled sample data on first
    boot, so a reviewer sees drones on the map right away instead of an
    empty one. Only fires when drone_records has zero rows, so restarts
    against a populated database never re-run it.
    """
    with SessionLocal() as session:
        has_records = session.execute(select(DroneRecord.drone_id).limit(1)).first() is not None
        if has_records:
            return

        settings = get_settings()
        result = run_pipeline(session, JsonFileSource(settings.sample_data_path))
        run = result.run
        print(
            f"Startup seed: run #{run.id} [{run.status.value}] "
            f"total={run.total_records} valid={run.valid_records} invalid={run.invalid_records}"
        )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    _seed_if_empty()
    yield


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="Drone Activity Map Dashboard API",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(drones.router, prefix="/api")
    app.include_router(pipeline.router, prefix="/api")
    app.include_router(stats.router, prefix="/api")

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content={"detail": str(exc), "type": type(exc).__name__},
        )

    @app.get("/health")
    def health() -> dict[str, str]:
        try:
            with SessionLocal() as db:
                db.execute(text("SELECT 1"))
            database_status = "ok"
        except Exception:
            database_status = "unavailable"

        return {"status": "ok", "database": database_status}

    return app


app = create_app()
