from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, field_serializer

from app.db.models import PipelineRunStatus


def _iso_utc_z(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class RejectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    row_index: int
    field: str
    reason: str


class PipelineRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    started_at: datetime
    finished_at: datetime | None
    status: PipelineRunStatus
    total_records: int
    valid_records: int
    invalid_records: int
    error_message: str | None
    source: str | None
    duration_seconds: float | None

    @field_serializer("started_at", "finished_at", when_used="json")
    def _serialize_timestamps(self, value: datetime | None) -> str | None:
        if value is None:
            return None
        return _iso_utc_z(value)


class PipelineRunDetailOut(PipelineRunOut):
    rejections: list[RejectionOut]
