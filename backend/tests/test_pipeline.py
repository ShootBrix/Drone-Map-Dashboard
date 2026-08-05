from __future__ import annotations

from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import DroneRecord, PipelineRunStatus
from app.pipeline.runner import run_pipeline
from app.pipeline.sources.json_file import JsonFileSource

SAMPLE_PATH = Path(__file__).resolve().parents[1] / "data" / "sample_drones.json"


def _row_count(session: Session) -> int:
    return session.execute(select(func.count()).select_from(DroneRecord)).scalar_one()


def test_full_run_against_sample_file_has_expected_counts(db_session: Session) -> None:
    source = JsonFileSource(SAMPLE_PATH)

    result = run_pipeline(db_session, source)

    run = result.run
    assert run.status == PipelineRunStatus.completed
    assert run.total_records == 50
    assert run.valid_records == 42
    assert run.invalid_records == 8
    assert len(result.rejections) >= 8
    assert run.finished_at is not None
    assert run.error_message is None


def test_pipeline_is_idempotent_on_repeated_runs(db_session: Session) -> None:
    source = JsonFileSource(SAMPLE_PATH)

    first_result = run_pipeline(db_session, source)
    first_row_count = _row_count(db_session)

    second_result = run_pipeline(db_session, source)
    second_row_count = _row_count(db_session)

    assert first_result.run.status == PipelineRunStatus.completed
    assert second_result.run.status == PipelineRunStatus.completed
    assert first_row_count == second_row_count
    assert second_row_count == first_result.run.valid_records


def test_run_with_missing_file_marks_run_failed(db_session: Session) -> None:
    source = JsonFileSource("data/does_not_exist.json")

    result = run_pipeline(db_session, source)

    run = result.run
    assert run.status == PipelineRunStatus.failed
    assert run.finished_at is not None
    assert run.error_message is not None
    assert "does_not_exist.json" in run.error_message
    assert result.rejections == []
