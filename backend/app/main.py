from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.v1 import drones, pipeline, stats
from app.core.config import get_settings
from app.db.session import SessionLocal


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="Drone Activity Map Dashboard API",
        version="0.1.0",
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
