from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.db.models import PipelineRun, PipelineRunStatus
from app.pipeline.sink import upsert_records
from app.pipeline.sources.base import DroneRecordSource
from app.pipeline.validation import RawDroneRecord, RecordRejection, validate_record

_ERROR_MESSAGE_MAX_LENGTH = 4000


@dataclass
class PipelineRunResult:
    run: PipelineRun
    rejections: list[RecordRejection] = field(default_factory=list)


def run_pipeline(session: Session, source: DroneRecordSource) -> PipelineRunResult:
    """Read, validate, and upsert records from `source`.

    Always returns a PipelineRunResult - failures are captured on the run row
    (status=failed, error_message set) rather than raised, so callers (CLI,
    HTTP endpoint, scheduler) never see an unhandled exception.
    """
    run = PipelineRun(
        started_at=datetime.now(timezone.utc),
        status=PipelineRunStatus.started,
        source=source.name,
    )
    session.add(run)
    session.commit()

    rejections: list[RecordRejection] = []

    try:
        valid_records: list[RawDroneRecord] = []
        total_records = 0

        for index, raw in enumerate(source.read()):
            total_records += 1
            record, record_rejections = validate_record(index, raw)
            if record is None:
                rejections.extend(record_rejections)
            else:
                valid_records.append(record)

        upsert_records(session, valid_records, run.id)

        run.total_records = total_records
        run.valid_records = len(valid_records)
        run.invalid_records = total_records - len(valid_records)
        run.status = PipelineRunStatus.completed
        run.finished_at = datetime.now(timezone.utc)
        session.commit()
    except Exception as exc:
        session.rollback()
        run.status = PipelineRunStatus.failed
        run.error_message = f"{type(exc).__name__}: {exc}"[:_ERROR_MESSAGE_MAX_LENGTH]
        run.finished_at = datetime.now(timezone.utc)
        session.commit()

    return PipelineRunResult(run=run, rejections=rejections)
