from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.db.models import DroneStatus


class RawDroneRecord(BaseModel):
    """A single drone telemetry record after validation and normalization."""

    model_config = ConfigDict(str_strip_whitespace=False)

    drone_id: str
    drone_type: str | None = None
    operator_id: str | None = None
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    altitude_m: float = Field(ge=0)
    speed_kmh: float | None = None
    battery_percent: float = Field(ge=0, le=100)
    timestamp: datetime
    status: DroneStatus

    @field_validator("drone_id", mode="after")
    @classmethod
    def _normalize_drone_id(cls, value: str) -> str:
        normalized = value.strip().upper()
        if not normalized:
            raise ValueError("drone_id must not be empty")
        return normalized

    @field_validator("operator_id", mode="after")
    @classmethod
    def _normalize_operator_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().upper()
        return normalized or None

    @field_validator("status", mode="before")
    @classmethod
    def _normalize_status(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("timestamp", mode="after")
    @classmethod
    def _normalize_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    @field_validator("latitude", "longitude", mode="after")
    @classmethod
    def _round_coordinate(cls, value: float) -> float:
        return round(value, 6)

    @field_validator("altitude_m", "speed_kmh", "battery_percent", mode="after")
    @classmethod
    def _round_measurement(cls, value: float | None) -> float | None:
        if value is None:
            return None
        return round(value, 2)


@dataclass
class RecordRejection:
    row_index: int
    field: str
    reason: str


def validate_record(index: int, raw: dict[str, Any]) -> tuple[RawDroneRecord | None, list[RecordRejection]]:
    """Validate and normalize a raw record.

    Returns the normalized model on success, or a list of rejections (one per
    failed field) on failure. A record that fails N rules yields N rejections
    but the caller counts it once toward invalid_records.
    """
    try:
        record = RawDroneRecord.model_validate(raw)
    except ValidationError as exc:
        rejections = [
            RecordRejection(
                row_index=index,
                field=".".join(str(part) for part in error["loc"]) or "__root__",
                reason=error["msg"],
            )
            for error in exc.errors()
        ]
        return None, rejections
    return record, []
