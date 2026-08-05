from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.pipeline.runner import PipelineRunResult, run_pipeline
from app.pipeline.sources.csv_file import CsvFileSource
from app.pipeline.sources.json_file import JsonFileSource
from app.repositories import pipeline_repository
from app.schemas.pipeline import PipelineRunDetailOut, PipelineRunOut, RejectionOut

router = APIRouter(prefix="/pipeline", tags=["pipeline"])


def _to_run_detail(result: PipelineRunResult) -> PipelineRunDetailOut:
    run = result.run
    return PipelineRunDetailOut(
        id=run.id,
        started_at=run.started_at,
        finished_at=run.finished_at,
        status=run.status,
        total_records=run.total_records,
        valid_records=run.valid_records,
        invalid_records=run.invalid_records,
        error_message=run.error_message,
        source=run.source,
        duration_seconds=run.duration_seconds,
        rejections=[RejectionOut.model_validate(rejection) for rejection in result.rejections],
    )


@router.post("/run", response_model=PipelineRunDetailOut)
def trigger_pipeline_run(
    db: Annotated[Session, Depends(get_db)],
    source: Annotated[Literal["json", "csv"], Query()] = "json",
) -> PipelineRunDetailOut:
    settings = get_settings()
    sample_path = Path(settings.sample_data_path)

    record_source = (
        CsvFileSource(sample_path.with_suffix(".csv"))
        if source == "csv"
        else JsonFileSource(sample_path)
    )

    result = run_pipeline(db, record_source)
    return _to_run_detail(result)


@router.get("/runs", response_model=list[PipelineRunOut])
def list_pipeline_runs(
    db: Annotated[Session, Depends(get_db)],
) -> list[PipelineRunOut]:
    runs = pipeline_repository.list_runs(db)
    return [PipelineRunOut.model_validate(run) for run in runs]
