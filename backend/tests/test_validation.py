from __future__ import annotations

import copy
from datetime import timezone
from typing import Any

from app.db.models import DroneStatus
from app.pipeline.validation import validate_record

BASE_RECORD: dict[str, Any] = {
    "drone_id": "d1",
    "drone_type": "Quadcopter",
    "operator_id": "op-1",
    "latitude": 32.0,
    "longitude": 34.8,
    "altitude_m": 100.0,
    "speed_kmh": 20.0,
    "battery_percent": 50.0,
    "timestamp": "2026-08-01T08:00:00Z",
    "status": "active",
}


def _record(**overrides: Any) -> dict[str, Any]:
    record = copy.deepcopy(BASE_RECORD)
    record.update(overrides)
    return record


# --- drone_id: non-empty after strip ---------------------------------------


def test_drone_id_valid_minimal() -> None:
    record, rejections = validate_record(0, _record(drone_id="d"))
    assert rejections == []
    assert record is not None
    assert record.drone_id == "D"


def test_drone_id_empty_is_rejected() -> None:
    record, rejections = validate_record(0, _record(drone_id=""))
    assert record is None
    assert len(rejections) == 1
    assert rejections[0].field == "drone_id"


def test_drone_id_whitespace_only_is_rejected() -> None:
    record, rejections = validate_record(0, _record(drone_id="   "))
    assert record is None
    assert len(rejections) == 1
    assert rejections[0].field == "drone_id"


# --- latitude: -90..90 -------------------------------------------------------


def test_latitude_boundary_min_valid() -> None:
    record, rejections = validate_record(0, _record(latitude=-90))
    assert rejections == []
    assert record is not None
    assert record.latitude == -90.0


def test_latitude_boundary_max_valid() -> None:
    record, rejections = validate_record(0, _record(latitude=90))
    assert rejections == []
    assert record is not None
    assert record.latitude == 90.0


def test_latitude_below_min_is_rejected() -> None:
    record, rejections = validate_record(0, _record(latitude=-90.0001))
    assert record is None
    assert len(rejections) == 1
    assert rejections[0].field == "latitude"


def test_latitude_above_max_is_rejected() -> None:
    record, rejections = validate_record(0, _record(latitude=200))
    assert record is None
    assert len(rejections) == 1
    assert rejections[0].field == "latitude"


# --- longitude: -180..180 ----------------------------------------------------


def test_longitude_boundary_min_valid() -> None:
    record, rejections = validate_record(0, _record(longitude=-180))
    assert rejections == []
    assert record is not None
    assert record.longitude == -180.0


def test_longitude_boundary_max_valid() -> None:
    record, rejections = validate_record(0, _record(longitude=180))
    assert rejections == []
    assert record is not None
    assert record.longitude == 180.0


def test_longitude_below_min_is_rejected() -> None:
    record, rejections = validate_record(0, _record(longitude=-400))
    assert record is None
    assert len(rejections) == 1
    assert rejections[0].field == "longitude"


def test_longitude_above_max_is_rejected() -> None:
    record, rejections = validate_record(0, _record(longitude=400))
    assert record is None
    assert len(rejections) == 1
    assert rejections[0].field == "longitude"


# --- altitude_m: >= 0 --------------------------------------------------------


def test_altitude_boundary_zero_valid() -> None:
    record, rejections = validate_record(0, _record(altitude_m=0))
    assert rejections == []
    assert record is not None
    assert record.altitude_m == 0.0


def test_altitude_negative_is_rejected() -> None:
    record, rejections = validate_record(0, _record(altitude_m=-50))
    assert record is None
    assert len(rejections) == 1
    assert rejections[0].field == "altitude_m"


# --- battery_percent: 0..100 --------------------------------------------------


def test_battery_boundary_min_valid() -> None:
    record, rejections = validate_record(0, _record(battery_percent=0))
    assert rejections == []
    assert record is not None
    assert record.battery_percent == 0.0


def test_battery_boundary_max_valid() -> None:
    record, rejections = validate_record(0, _record(battery_percent=100))
    assert rejections == []
    assert record is not None
    assert record.battery_percent == 100.0


def test_battery_below_min_is_rejected() -> None:
    record, rejections = validate_record(0, _record(battery_percent=-5))
    assert record is None
    assert len(rejections) == 1
    assert rejections[0].field == "battery_percent"


def test_battery_above_max_is_rejected() -> None:
    record, rejections = validate_record(0, _record(battery_percent=150))
    assert record is None
    assert len(rejections) == 1
    assert rejections[0].field == "battery_percent"


# --- timestamp: parseable -----------------------------------------------------


def test_timestamp_valid_iso_string() -> None:
    record, rejections = validate_record(0, _record(timestamp="2026-08-01T08:00:00Z"))
    assert rejections == []
    assert record is not None


def test_timestamp_unparseable_is_rejected() -> None:
    record, rejections = validate_record(0, _record(timestamp="invalid-date"))
    assert record is None
    assert len(rejections) == 1
    assert rejections[0].field == "timestamp"


# --- status: enum -------------------------------------------------------------


def test_status_valid_active() -> None:
    record, rejections = validate_record(0, _record(status="active"))
    assert rejections == []
    assert record is not None
    assert record.status == DroneStatus.active


def test_status_valid_landed() -> None:
    record, rejections = validate_record(0, _record(status="landed"))
    assert rejections == []
    assert record is not None
    assert record.status == DroneStatus.landed


def test_status_valid_lost_signal() -> None:
    record, rejections = validate_record(0, _record(status="lost_signal"))
    assert rejections == []
    assert record is not None
    assert record.status == DroneStatus.lost_signal


def test_status_invalid_value_is_rejected() -> None:
    record, rejections = validate_record(0, _record(status="flying"))
    assert record is None
    assert len(rejections) == 1
    assert rejections[0].field == "status"


# --- optional/nullable fields: never a rejection cause ------------------------


def test_optional_fields_missing_never_rejected() -> None:
    record_dict = _record()
    del record_dict["speed_kmh"]
    record_dict["operator_id"] = None
    record_dict["drone_type"] = None
    record, rejections = validate_record(0, record_dict)
    assert rejections == []
    assert record is not None
    assert record.speed_kmh is None
    assert record.operator_id is None
    assert record.drone_type is None


# --- normalization -------------------------------------------------------------


def test_normalize_drone_id_and_operator_id_strip_and_uppercase() -> None:
    record, rejections = validate_record(
        0, _record(drone_id="  drone-05  ", operator_id="  op-321  ")
    )
    assert rejections == []
    assert record is not None
    assert record.drone_id == "DRONE-05"
    assert record.operator_id == "OP-321"


def test_normalize_operator_id_blank_after_strip_becomes_none() -> None:
    record, rejections = validate_record(0, _record(operator_id="   "))
    assert rejections == []
    assert record is not None
    assert record.operator_id is None


def test_normalize_status_strip_and_lowercase() -> None:
    record, rejections = validate_record(0, _record(status="  ACTIVE  "))
    assert rejections == []
    assert record is not None
    assert record.status == DroneStatus.active


def test_normalize_naive_timestamp_assumed_utc() -> None:
    record, rejections = validate_record(0, _record(timestamp="2026-08-01T08:15:00"))
    assert rejections == []
    assert record is not None
    assert record.timestamp.tzinfo == timezone.utc
    assert record.timestamp.hour == 8
    assert record.timestamp.minute == 15


def test_normalize_aware_timestamp_coerced_to_utc() -> None:
    record, rejections = validate_record(0, _record(timestamp="2026-08-01T10:00:00+02:00"))
    assert rejections == []
    assert record is not None
    assert record.timestamp.tzinfo == timezone.utc
    assert record.timestamp.hour == 8


def test_normalize_rounds_lat_lon_to_six_decimal_places() -> None:
    record, rejections = validate_record(
        0, _record(latitude=32.1234567891, longitude=34.9876543219)
    )
    assert rejections == []
    assert record is not None
    assert record.latitude == 32.123457
    assert record.longitude == 34.987654


def test_normalize_rounds_altitude_speed_battery_to_two_decimal_places() -> None:
    record, rejections = validate_record(
        0,
        _record(altitude_m=100.005, speed_kmh=20.005, battery_percent=50.006),
    )
    assert rejections == []
    assert record is not None
    assert record.altitude_m == 100.0
    assert record.speed_kmh == 20.0
    assert record.battery_percent == 50.01


# --- multi-failure record --------------------------------------------------


def test_record_failing_multiple_rules_yields_multiple_rejections() -> None:
    record, rejections = validate_record(
        0,
        _record(latitude=200, status="flying", battery_percent=-5),
    )
    assert record is None
    assert len(rejections) == 3
    fields = {r.field for r in rejections}
    assert fields == {"latitude", "status", "battery_percent"}
