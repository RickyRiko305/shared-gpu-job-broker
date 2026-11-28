from itertools import groupby

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models import Job, Node, SimulationState
from app.schemas import JobCreate

from app.core.clock import get_current_time

from app.services.job_service import submit_job
from app.services.scheduler import schedule_jobs

from app.services.simulation_service import (
    advance_simulation,
    get_next_event_time
)

from app.services.metrics_service import (
    get_performance_summary
)

from app.replay.trace_loader import TraceJob


MAX_DRAIN_SECONDS = 30 * 24 * 3600


def initialize_replay(
    db: Session,
    start_time: int
) -> None:

    existing_jobs = db.scalar(
        select(func.count(Job.id))
    )

    existing_nodes = db.scalar(
        select(func.count(Node.id))
    )

    if existing_jobs or existing_nodes:

        raise ValueError(
            "Replay requires an empty database"
        )

    state = db.get(SimulationState, 1)

    if state is None:

        state = SimulationState(id=1)

        db.add(state)

    state.current_time = start_time
    state.provider_attempts = 0
    state.next_provider_retry_at = 0
    state.launch_backoff_seconds = 30
    state.last_scheduled_team = None

    db.commit()


def submit_trace_job(
    db: Session,
    trace_job: TraceJob
) -> Job:

    job_data = JobCreate(
        team=trace_job.team,
        gpus=trace_job.gpus,
        estimated_minutes=trace_job.estimated_minutes,
        priority=trace_job.priority,
        idempotency_key=trace_job.idempotency_key
    )

    job, created = submit_job(
        db,
        job_data
    )

    if not created:
        raise RuntimeError(
            f"Duplicate trace key: "
            f"{trace_job.idempotency_key}"
        )

    job.actual_minutes = (
        trace_job.actual_minutes
    )

    job.simulated_outcome = (
        trace_job.outcome
    )

    db.commit()

    return job



def drain_workload(
    db: Session,
    max_drain_seconds: int = MAX_DRAIN_SECONDS
) -> None:

    deadline = (
        get_current_time(db)
        + max_drain_seconds
    )

    while True:

        schedule_jobs(db)

        current_time = get_current_time(db)

        active_jobs = db.scalar(
            select(func.count(Job.id)).where(
                Job.status.in_([
                    "queued",
                    "running"
                ])
            )
        )

        alive_nodes = db.scalar(
            select(func.count(Node.id)).where(
                Node.status.in_([
                    "starting",
                    "ready"
                ])
            )
        )

        if active_jobs == 0 and alive_nodes == 0:

            return

        if current_time >= deadline:

            raise RuntimeError(
                "Replay exceeded maximum drain duration"
            )

        next_event = get_next_event_time(
            db=db,
            current_time=current_time,
            target_time=deadline
        )

        if next_event is None:

            raise RuntimeError(
                "Replay cannot progress: "
                f"{active_jobs} active jobs, "
                f"{alive_nodes} alive nodes, "
                "but no future simulation event"
            )

        advance_simulation(
            db,
            next_event - current_time
        )



def run_trace_replay(
    db: Session,
    trace_jobs: list[TraceJob]
) -> dict:

    if not trace_jobs:

        raise ValueError(
            "No valid jobs available for replay"
        )

    trace_jobs = sorted(
        trace_jobs,
        key=lambda job: (
            job.submitted_at,
            job.row_number
        )
    )

    start_time = trace_jobs[0].submitted_at

    initialize_replay(
        db,
        start_time
    )

    submitted_count = 0

    for submitted_at, group in groupby(
        trace_jobs,
        key=lambda job: job.submitted_at
    ):

        current_time = get_current_time(db)

        seconds_to_advance = (
            submitted_at - current_time
        )

        if seconds_to_advance > 0:

            advance_simulation(
                db,
                seconds_to_advance
            )

        # Submit all jobs arriving at this timestamp.
        for trace_job in group:

            submit_trace_job(
                db,
                trace_job
            )

            submitted_count += 1

            if submitted_count % 50 == 0:

                print(
                    f"Submitted "
                    f"{submitted_count}/"
                    f"{len(trace_jobs)} jobs"
                )

        schedule_jobs(db)

    last_submission_time = (
        trace_jobs[-1].submitted_at
    )

    print("All trace jobs submitted.")
    print("Draining remaining workload...")

    drain_workload(db)

    end_time = get_current_time(db)

    performance = get_performance_summary(db)

    return {
        "replay": {
            "submitted_jobs": submitted_count,
            "start_time": start_time,
            "last_submission_time": last_submission_time,
            "end_time": end_time,
            "trace_duration_seconds": (
                last_submission_time - start_time
            ),
            "simulation_duration_seconds": (
                end_time - start_time
            ),
            "drain_duration_seconds": (
                end_time - last_submission_time
            )
        },
        "performance": performance
    }
