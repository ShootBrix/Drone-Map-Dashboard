from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.repositories import drone_repository
from app.schemas.pipeline import PipelineRunOut
from app.schemas.stats import StatsOut

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("", response_model=StatsOut)
def get_stats(db: Annotated[Session, Depends(get_db)]) -> StatsOut:
    stats = drone_repository.get_stats(db)
    last_run = stats["last_run"]

    return StatsOut(
        total_records=stats["total_records"],
        unique_drones=stats["unique_drones"],
        by_status=stats["by_status"],
        by_drone_type=stats["by_drone_type"],
        low_battery_count=stats["low_battery_count"],
        average_battery=stats["average_battery"],
        latest_timestamp=stats["latest_timestamp"],
        last_run=PipelineRunOut.model_validate(last_run) if last_run is not None else None,
    )
