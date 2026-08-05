from __future__ import annotations

from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, aliased

from app.db.models import DroneRecord, PipelineRun
from app.schemas.drone import DroneFilters


def _apply_filters(stmt: Select[Any], filters: DroneFilters) -> Select[Any]:
    if filters.drone_type is not None:
        stmt = stmt.where(DroneRecord.drone_type == filters.drone_type)
    if filters.status is not None:
        stmt = stmt.where(DroneRecord.status == filters.status)
    if filters.operator_id is not None:
        stmt = stmt.where(DroneRecord.operator_id == filters.operator_id)
    if filters.min_battery is not None:
        stmt = stmt.where(DroneRecord.battery_percent >= filters.min_battery)
    if filters.from_ts is not None:
        stmt = stmt.where(DroneRecord.timestamp >= filters.from_ts)
    if filters.to_ts is not None:
        stmt = stmt.where(DroneRecord.timestamp <= filters.to_ts)
    return stmt


def list_drones(session: Session, filters: DroneFilters) -> tuple[list[DroneRecord], int]:
    filtered_stmt = _apply_filters(select(DroneRecord), filters)

    if filters.latest_only:
        # Filters are applied before DISTINCT ON so that, e.g., status=landed
        # returns each drone's latest *landed* record rather than dropping
        # drones whose overall newest record has a different status.
        latest_subquery = (
            filtered_stmt.distinct(DroneRecord.drone_id)
            .order_by(DroneRecord.drone_id, DroneRecord.timestamp.desc())
            .subquery()
        )
        latest_drone = aliased(DroneRecord, latest_subquery)

        items_stmt = (
            select(latest_drone)
            .order_by(latest_drone.timestamp.desc())
            .limit(filters.limit)
            .offset(filters.offset)
        )
        count_stmt = select(func.count()).select_from(latest_subquery)
    else:
        items_stmt = (
            filtered_stmt.order_by(DroneRecord.timestamp.desc())
            .limit(filters.limit)
            .offset(filters.offset)
        )
        count_stmt = select(func.count()).select_from(filtered_stmt.subquery())

    total = session.execute(count_stmt).scalar_one()
    items = session.execute(items_stmt).scalars().all()
    return list(items), total


def get_drone_by_drone_id(session: Session, drone_id: str) -> list[DroneRecord] | None:
    normalized = drone_id.strip().upper()
    stmt = (
        select(DroneRecord)
        .where(DroneRecord.drone_id == normalized)
        .order_by(DroneRecord.timestamp.asc())
    )
    records = list(session.execute(stmt).scalars().all())
    return records or None


def get_stats(session: Session) -> dict[str, Any]:
    total_records = session.execute(select(func.count()).select_from(DroneRecord)).scalar_one()
    unique_drones = session.execute(
        select(func.count(func.distinct(DroneRecord.drone_id)))
    ).scalar_one()
    latest_timestamp = session.execute(select(func.max(DroneRecord.timestamp))).scalar_one()

    # "Current fleet" breakdown stats are scoped to each drone's latest
    # position, matching the /api/drones default (latest_only=True).
    latest_subquery = (
        select(DroneRecord)
        .distinct(DroneRecord.drone_id)
        .order_by(DroneRecord.drone_id, DroneRecord.timestamp.desc())
        .subquery()
    )
    latest_drone = aliased(DroneRecord, latest_subquery)

    status_rows = session.execute(
        select(latest_drone.status, func.count()).group_by(latest_drone.status)
    ).all()
    by_status = {status.value: count for status, count in status_rows}

    drone_type_rows = session.execute(
        select(latest_drone.drone_type, func.count()).group_by(latest_drone.drone_type)
    ).all()
    by_drone_type = {
        drone_type: count for drone_type, count in drone_type_rows if drone_type is not None
    }

    low_battery_count = session.execute(
        select(func.count()).select_from(latest_drone).where(latest_drone.battery_percent < 20)
    ).scalar_one()

    average_battery = session.execute(select(func.avg(latest_drone.battery_percent))).scalar_one()

    last_run = session.execute(
        select(PipelineRun).order_by(PipelineRun.started_at.desc()).limit(1)
    ).scalars().first()

    return {
        "total_records": total_records,
        "unique_drones": unique_drones,
        "by_status": by_status,
        "by_drone_type": by_drone_type,
        "low_battery_count": low_battery_count,
        "average_battery": round(average_battery, 2) if average_battery is not None else None,
        "latest_timestamp": latest_timestamp,
        "last_run": last_run,
    }
