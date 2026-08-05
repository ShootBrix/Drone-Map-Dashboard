from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field, field_serializer, model_validator

from app.db.models import DroneStatus


def _iso_utc_z(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class DroneRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    drone_id: str
    drone_type: str | None
    operator_id: str | None
    latitude: float
    longitude: float
    altitude_m: float
    speed_kmh: float | None
    battery_percent: float
    timestamp: datetime
    status: DroneStatus
    pipeline_run_id: int | None
    ingested_at: datetime

    @field_serializer("timestamp", "ingested_at", when_used="json")
    def _serialize_timestamp(self, value: datetime) -> str:
        return _iso_utc_z(value)


class DroneDetailOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    latest: DroneRecordOut
    history: list[DroneRecordOut]
    record_count: int


class PaginatedDronesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    items: list[DroneRecordOut]
    total: int
    limit: int
    offset: int


class DroneFilters(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    drone_type: str | None = None
    status: DroneStatus | None = None
    operator_id: str | None = None
    min_battery: float | None = Field(default=None, ge=0, le=100)
    from_ts: datetime | None = Field(default=None, alias="from")
    to_ts: datetime | None = Field(default=None, alias="to")
    latest_only: bool = True
    limit: int = Field(default=500, ge=1, le=2000)
    offset: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _validate_date_range(self) -> DroneFilters:
        if self.from_ts is not None and self.to_ts is not None and self.from_ts > self.to_ts:
            raise ValueError("'from' must be less than or equal to 'to'")
        return self
