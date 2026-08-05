from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, field_serializer

from app.schemas.pipeline import PipelineRunOut


class StatsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    total_records: int
    unique_drones: int
    by_status: dict[str, int]
    by_drone_type: dict[str, int]
    low_battery_count: int
    average_battery: float | None
    latest_timestamp: datetime | None
    last_run: PipelineRunOut | None

    @field_serializer("latest_timestamp", when_used="json")
    def _serialize_latest_timestamp(self, value: datetime | None) -> str | None:
        if value is None:
            return None
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
