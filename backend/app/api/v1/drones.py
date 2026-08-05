from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.repositories import drone_repository
from app.schemas.drone import DroneDetailOut, DroneFilters, DroneRecordOut, PaginatedDronesOut

router = APIRouter(prefix="/drones", tags=["drones"])


@router.get("", response_model=PaginatedDronesOut)
def list_drones(
    filters: Annotated[DroneFilters, Query()],
    db: Annotated[Session, Depends(get_db)],
) -> PaginatedDronesOut:
    items, total = drone_repository.list_drones(db, filters)
    return PaginatedDronesOut(
        items=[DroneRecordOut.model_validate(item) for item in items],
        total=total,
        limit=filters.limit,
        offset=filters.offset,
    )


@router.get("/{drone_id}", response_model=DroneDetailOut)
def get_drone(
    drone_id: str,
    db: Annotated[Session, Depends(get_db)],
) -> DroneDetailOut:
    history = drone_repository.get_drone_by_drone_id(db, drone_id)
    if history is None:
        raise HTTPException(status_code=404, detail=f"Drone '{drone_id}' not found")

    return DroneDetailOut(
        latest=DroneRecordOut.model_validate(history[-1]),
        history=[DroneRecordOut.model_validate(record) for record in history],
        record_count=len(history),
    )
