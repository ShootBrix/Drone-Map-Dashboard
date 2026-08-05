from __future__ import annotations

from pathlib import Path

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import DroneRecord
from app.pipeline.runner import run_pipeline
from app.pipeline.sources.json_file import JsonFileSource

SAMPLE_PATH = Path(__file__).resolve().parents[1] / "data" / "sample_drones.json"


def _row_count(session: Session) -> int:
    return session.execute(select(func.count()).select_from(DroneRecord)).scalar_one()


@pytest.fixture
async def seeded_client(db_session: Session, async_client: AsyncClient) -> AsyncClient:
    run_pipeline(db_session, JsonFileSource(SAMPLE_PATH))
    return async_client


# --- GET /api/drones ---------------------------------------------------------


async def test_list_drones_default_returns_latest_per_drone(seeded_client: AsyncClient) -> None:
    response = await seeded_client.get("/api/drones")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 12
    assert len(body["items"]) == 12
    assert len({item["drone_id"] for item in body["items"]}) == 12


async def test_list_drones_latest_only_false_returns_all_history(
    seeded_client: AsyncClient,
) -> None:
    response = await seeded_client.get("/api/drones", params={"latest_only": "false"})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 42
    assert len(body["items"]) == 42


async def test_filter_by_drone_type(seeded_client: AsyncClient) -> None:
    response = await seeded_client.get("/api/drones", params={"drone_type": "Quadcopter"})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 4
    assert all(item["drone_type"] == "Quadcopter" for item in body["items"])


async def test_filter_by_operator_id(seeded_client: AsyncClient) -> None:
    response = await seeded_client.get("/api/drones", params={"operator_id": "OP-123"})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert all(item["operator_id"] == "OP-123" for item in body["items"])


async def test_filter_by_status_lost_signal(seeded_client: AsyncClient) -> None:
    response = await seeded_client.get("/api/drones", params={"status": "lost_signal"})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["drone_id"] == "DRONE-06"
    assert body["items"][0]["status"] == "lost_signal"


async def test_filter_by_status_landed_returns_latest_landed_per_drone(
    seeded_client: AsyncClient,
) -> None:
    """DRONE-02's newest record is 'active', but an earlier record was
    'landed'. Filtering by status=landed must apply the filter before the
    DISTINCT ON, so DRONE-02 still appears with its latest *landed* record
    rather than being dropped because its overall-newest record differs.
    """
    response = await seeded_client.get("/api/drones", params={"status": "landed"})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 7
    assert all(item["status"] == "landed" for item in body["items"])

    drone_02 = next(item for item in body["items"] if item["drone_id"] == "DRONE-02")
    assert drone_02["timestamp"] == "2026-08-01T08:08:00Z"


async def test_filter_by_min_battery_is_inclusive(seeded_client: AsyncClient) -> None:
    """Like status, min_battery is applied before DISTINCT ON: a drone with
    any historical record >= threshold appears with its latest *qualifying*
    record, not necessarily its overall latest reading. DRONE-03/04/09 each
    only cleared 80% on an earlier record (not their current one) and
    DRONE-04's qualifying record sits exactly on the inclusive boundary.
    """
    response = await seeded_client.get("/api/drones", params={"min_battery": 80})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 6
    assert {item["drone_id"] for item in body["items"]} == {
        "DRONE-01",
        "DRONE-03",
        "DRONE-04",
        "DRONE-05",
        "DRONE-09",
        "DRONE-10",
    }
    assert all(item["battery_percent"] >= 80 for item in body["items"])

    drone_04 = next(item for item in body["items"] if item["drone_id"] == "DRONE-04")
    assert drone_04["battery_percent"] == 80.0


async def test_filter_by_date_range_is_inclusive(seeded_client: AsyncClient) -> None:
    response = await seeded_client.get(
        "/api/drones",
        params={
            "from": "2026-08-01T08:00:00Z",
            "to": "2026-08-01T08:03:00Z",
            "latest_only": "false",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    timestamps = {item["timestamp"] for item in body["items"]}
    assert timestamps == {"2026-08-01T08:00:00Z", "2026-08-01T08:03:00Z"}


async def test_invalid_date_range_returns_422(seeded_client: AsyncClient) -> None:
    response = await seeded_client.get(
        "/api/drones",
        params={"from": "2026-08-01T09:00:00Z", "to": "2026-08-01T08:00:00Z"},
    )

    assert response.status_code == 422


async def test_pagination_returns_distinct_non_overlapping_pages(
    seeded_client: AsyncClient,
) -> None:
    page1 = await seeded_client.get("/api/drones", params={"limit": 5, "offset": 0})
    page2 = await seeded_client.get("/api/drones", params={"limit": 5, "offset": 5})

    assert page1.status_code == 200
    assert page2.status_code == 200
    page1_items = page1.json()["items"]
    page2_items = page2.json()["items"]
    assert len(page1_items) == 5
    assert len(page2_items) == 5

    page1_ids = {item["id"] for item in page1_items}
    page2_ids = {item["id"] for item in page2_items}
    assert page1_ids.isdisjoint(page2_ids)


# --- GET /api/drones/{drone_id} -----------------------------------------------


async def test_get_drone_detail_returns_latest_and_ascending_history(
    seeded_client: AsyncClient,
) -> None:
    response = await seeded_client.get("/api/drones/DRONE-01")

    assert response.status_code == 200
    body = response.json()
    assert body["record_count"] == 4
    assert len(body["history"]) == 4

    timestamps = [record["timestamp"] for record in body["history"]]
    assert timestamps == sorted(timestamps)
    assert body["latest"] == body["history"][-1]


async def test_get_drone_detail_is_case_insensitive(seeded_client: AsyncClient) -> None:
    response = await seeded_client.get("/api/drones/drone-01")

    assert response.status_code == 200
    assert response.json()["latest"]["drone_id"] == "DRONE-01"


async def test_get_drone_detail_unknown_id_returns_404(seeded_client: AsyncClient) -> None:
    response = await seeded_client.get("/api/drones/NOT-A-DRONE")

    assert response.status_code == 404
    assert "NOT-A-DRONE" in response.json()["detail"]


# --- POST /api/pipeline/run ---------------------------------------------------


async def test_pipeline_run_endpoint_returns_completed_run_with_rejections(
    db_session: Session, async_client: AsyncClient
) -> None:
    response = await async_client.post("/api/pipeline/run")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["total_records"] == 50
    assert body["valid_records"] == 42
    assert body["invalid_records"] == 8
    assert len(body["rejections"]) > 0
    assert all({"row_index", "field", "reason"} <= rejection.keys() for rejection in body["rejections"])


async def test_pipeline_run_endpoint_is_idempotent_on_drone_row_count(
    db_session: Session, async_client: AsyncClient
) -> None:
    first = await async_client.post("/api/pipeline/run")
    assert first.status_code == 200
    first_row_count = _row_count(db_session)

    second = await async_client.post("/api/pipeline/run")
    assert second.status_code == 200
    second_row_count = _row_count(db_session)

    assert first_row_count == second_row_count == 42


async def test_list_pipeline_runs(seeded_client: AsyncClient) -> None:
    response = await seeded_client.get("/api/pipeline/runs")

    assert response.status_code == 200
    runs = response.json()
    assert len(runs) >= 1
    assert runs[0]["status"] in {"completed", "failed", "started"}
    if len(runs) > 1:
        assert runs[0]["started_at"] >= runs[1]["started_at"]


# --- GET /api/stats ------------------------------------------------------------


async def test_stats_returns_coherent_aggregates(seeded_client: AsyncClient) -> None:
    response = await seeded_client.get("/api/stats")

    assert response.status_code == 200
    body = response.json()

    assert body["total_records"] == 42
    assert body["unique_drones"] == 12
    assert sum(body["by_status"].values()) == 12
    assert sum(body["by_drone_type"].values()) == 12
    assert body["low_battery_count"] == 2
    assert 0 <= body["average_battery"] <= 100
    assert body["latest_timestamp"] == "2026-08-01T08:43:00Z"
    assert body["last_run"] is not None
    assert body["last_run"]["status"] == "completed"
