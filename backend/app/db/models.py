from __future__ import annotations

from datetime import datetime
from enum import Enum as PyEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class DroneStatus(str, PyEnum):
    active = "active"
    landed = "landed"
    lost_signal = "lost_signal"


class PipelineRunStatus(str, PyEnum):
    started = "started"
    completed = "completed"
    failed = "failed"


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[PipelineRunStatus] = mapped_column(
        SAEnum(
            PipelineRunStatus,
            name="pipeline_run_status",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        default=PipelineRunStatus.started,
    )
    total_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    valid_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    invalid_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str | None] = mapped_column(String(255), nullable=True)

    drone_records: Mapped[list[DroneRecord]] = relationship(
        back_populates="pipeline_run",
    )

    @property
    def duration_seconds(self) -> float | None:
        if self.finished_at is None:
            return None
        return (self.finished_at - self.started_at).total_seconds()


class DroneRecord(Base):
    __tablename__ = "drone_records"
    __table_args__ = (
        UniqueConstraint("drone_id", "timestamp", name="uq_drone_records_drone_id_timestamp"),
        Index(
            "ix_drone_records_drone_id_timestamp_desc",
            "drone_id",
            text("timestamp DESC"),
        ),
        CheckConstraint("latitude >= -90 AND latitude <= 90", name="ck_drone_records_latitude_range"),
        CheckConstraint("longitude >= -180 AND longitude <= 180", name="ck_drone_records_longitude_range"),
        CheckConstraint("altitude_m >= 0", name="ck_drone_records_altitude_m_nonnegative"),
        CheckConstraint(
            "battery_percent >= 0 AND battery_percent <= 100",
            name="ck_drone_records_battery_percent_range",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    drone_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    drone_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    operator_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    altitude_m: Mapped[float] = mapped_column(Float, nullable=False)
    speed_kmh: Mapped[float | None] = mapped_column(Float, nullable=True)
    battery_percent: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    status: Mapped[DroneStatus] = mapped_column(
        SAEnum(
            DroneStatus,
            name="drone_status",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        index=True,
    )
    pipeline_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("pipeline_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    pipeline_run: Mapped[PipelineRun | None] = relationship(
        back_populates="drone_records",
    )
