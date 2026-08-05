from __future__ import annotations

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.db.models import DroneRecord
from app.pipeline.validation import RawDroneRecord

_MUTABLE_COLUMNS = (
    "drone_type",
    "operator_id",
    "latitude",
    "longitude",
    "altitude_m",
    "speed_kmh",
    "battery_percent",
    "status",
    "pipeline_run_id",
)


def upsert_records(
    session: Session,
    records: list[RawDroneRecord],
    pipeline_run_id: int,
) -> int:
    """Upsert validated records keyed on (drone_id, timestamp).

    Uses a single batched INSERT ... ON CONFLICT DO UPDATE statement so that
    re-running the pipeline on the same input is idempotent - it refreshes the
    mutable telemetry columns in place rather than inserting duplicates.
    """
    if not records:
        return 0

    values = [
        {
            "drone_id": record.drone_id,
            "drone_type": record.drone_type,
            "operator_id": record.operator_id,
            "latitude": record.latitude,
            "longitude": record.longitude,
            "altitude_m": record.altitude_m,
            "speed_kmh": record.speed_kmh,
            "battery_percent": record.battery_percent,
            "timestamp": record.timestamp,
            "status": record.status,
            "pipeline_run_id": pipeline_run_id,
        }
        for record in records
    ]

    stmt = pg_insert(DroneRecord).values(values)
    stmt = stmt.on_conflict_do_update(
        index_elements=[DroneRecord.drone_id, DroneRecord.timestamp],
        set_={column: getattr(stmt.excluded, column) for column in _MUTABLE_COLUMNS},
    )
    result = session.execute(stmt)
    return result.rowcount if result.rowcount is not None else 0
