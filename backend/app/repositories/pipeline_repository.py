from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import PipelineRun


def list_runs(session: Session, limit: int = 20) -> list[PipelineRun]:
    stmt = select(PipelineRun).order_by(PipelineRun.started_at.desc()).limit(limit)
    return list(session.execute(stmt).scalars().all())


def get_run(session: Session, run_id: int) -> PipelineRun | None:
    return session.get(PipelineRun, run_id)
