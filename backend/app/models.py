
from sqlalchemy import (
    String,
    Integer,
    Float,
    BigInteger,
    UniqueConstraint,
    CheckConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Job(Base):
    __tablename__ = "jobs"

    __table_args__ = (
        UniqueConstraint(
            "idempotency_key",
            name="uq_job_idempotency_key"
        ),
        CheckConstraint(
            "gpus IN (1, 2, 4, 8)",
            name="ck_job_valid_gpus"
        ),
        CheckConstraint(
            "estimated_minutes > 0",
            name="ck_job_positive_estimate"
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )

    team: Mapped[str] = mapped_column(
        String(100), nullable=False, index=True
    )

    gpus: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    estimated_minutes: Mapped[float] = mapped_column(
        Float, nullable=False
    )

    priority: Mapped[str] = mapped_column(
        String(20), nullable=False, default="normal"
    )

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="queued", index=True
    )

    idempotency_key: Mapped[str] = mapped_column(
        String(255), nullable=False
    )

    submitted_at: Mapped[int] = mapped_column(
        BigInteger, nullable=False
    )

    started_at: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )

    completed_at: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )

    node_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )

    error_message: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )

    actual_minutes: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )

    simulated_outcome: Mapped[str | None] = mapped_column(
        String(20), nullable=True
    )


class Node(Base):
    __tablename__ = "nodes"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )

    provider_node_id: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False
    )

    node_type: Mapped[str] = mapped_column(
        String(20), nullable=False
    )

    total_gpus: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    team: Mapped[str] = mapped_column(
        String(100), nullable=False, index=True
    )

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="starting"
    )

    launched_at: Mapped[int] = mapped_column(
        BigInteger, nullable=False
    )

    ready_at: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )

    terminated_at: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )

    last_idle_at: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )

    provider_failure_at: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )


class SimulationState(Base):
    __tablename__ = "simulation_state"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    current_time: Mapped[int] = mapped_column(
        BigInteger, nullable=False
    )

    provider_attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )

    next_provider_retry_at: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0
    )

    launch_backoff_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, default=30
    )

    last_scheduled_team: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )
