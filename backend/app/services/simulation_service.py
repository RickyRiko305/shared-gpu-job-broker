
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Job, Node, SimulationState
from app.core.clock import get_current_time, advance_clock
from app.services.scheduler import (
    schedule_jobs,
    IDLE_TIMEOUT_SECONDS
)
from app.core.duration import get_job_duration_seconds


def get_next_event_time(
    db: Session,
    current_time: int,
    target_time: int
) -> int | None:
    """
    Find the earliest scheduled event between current_time
    and target_time.

    Events:
    - Node becomes ready.
    - Node startup fails.
    - Running job completes.
    - Provider retry becomes available.
    """

    event_times = []

    # 1. Node startup events
    starting_nodes = db.scalars(
        select(Node).where(Node.status == "starting")
    ).all()

    for node in starting_nodes:
        if node.ready_at is not None:
            event_times.append(node.ready_at)

        if node.provider_failure_at is not None:
            event_times.append(node.provider_failure_at)

    # 2. Running job completion events
    running_jobs = db.scalars(
        select(Job).where(Job.status == "running")
    ).all()

    for job in running_jobs:
        duration = (
            job.actual_minutes
            if job.actual_minutes is not None
            else job.estimated_minutes
        )

        # finish_at = job.started_at + int(duration * 60)
        finish_at = (
            job.started_at
            + get_job_duration_seconds(job)
        )

        event_times.append(finish_at)

    # 3. Provider retry event
    state = db.get(SimulationState, 1)

    has_unassigned_jobs = db.scalar(
        select(Job.id)
        .where(
            Job.status == "queued",
            Job.node_id.is_(None)
        )
        .limit(1)
    ) is not None

    if (
        has_unassigned_jobs
        and state is not None
        and state.next_provider_retry_at > current_time
    ):
        event_times.append(state.next_provider_retry_at)
    

        # 4. Node idle timeout events
    idle_nodes = db.scalars(
        select(Node).where(
            Node.status == "ready",
            Node.last_idle_at.is_not(None)
        )
    ).all()

    for node in idle_nodes:

        active_job = db.scalar(
            select(Job.id).where(
                Job.node_id == node.id,
                Job.status.in_(["queued", "running"])
            ).limit(1)
        )

        if active_job is None:
            idle_expiry = (
                node.last_idle_at + IDLE_TIMEOUT_SECONDS
            )

            event_times.append(idle_expiry)

    # Only consider future events within the requested interval
    valid_events = [
        event_time
        for event_time in event_times
        if current_time < event_time <= target_time
    ]

    return min(valid_events) if valid_events else None


def advance_simulation(db: Session, seconds: int) -> int:
    """
    Advance simulation time while processing every event
    at its correct simulated timestamp.
    """

    if seconds < 0:
        raise ValueError("Simulation cannot move backwards")

    start_time = get_current_time(db)
    target_time = start_time + seconds

    # Process any events already due at the current time.
    schedule_jobs(db)

    while True:
        current_time = get_current_time(db)

        next_event = get_next_event_time(
            db=db,
            current_time=current_time,
            target_time=target_time
        )

        if next_event is None:
            break

        # Advance only to the next event.
        advance_clock(db, next_event - current_time)

        # Process the event and schedule any newly eligible jobs.
        schedule_jobs(db)

    # Advance any remaining time after the final event.
    current_time = get_current_time(db)

    if current_time < target_time:
        advance_clock(db, target_time - current_time)

    # Process events and scheduling at the target timestamp.
    schedule_jobs(db)

    return get_current_time(db)
