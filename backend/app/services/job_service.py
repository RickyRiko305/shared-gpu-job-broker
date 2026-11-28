
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models import Job
from app.schemas import JobCreate
from app.core.clock import get_current_time


class IdempotencyConflict(Exception):
    pass


def submit_job(
    db: Session,
    job_data: JobCreate
) -> tuple[Job, bool]:

    existing_job = db.scalar(
        select(Job).where(
            Job.idempotency_key == job_data.idempotency_key
        )
    )

    if existing_job:
        same_request = (
            existing_job.team == job_data.team
            and existing_job.gpus == job_data.gpus
            and existing_job.estimated_minutes
                == job_data.estimated_minutes
            and existing_job.priority == job_data.priority
        )

        if not same_request:
            raise IdempotencyConflict(
                "Idempotency key already used with different data"
            )

        return existing_job, False

    job = Job(
        team=job_data.team,
        gpus=job_data.gpus,
        estimated_minutes=job_data.estimated_minutes,
        priority=job_data.priority,
        idempotency_key=job_data.idempotency_key,
        status="queued",
        submitted_at=get_current_time(db)
    )

    try:
        db.add(job)
        db.commit()
        db.refresh(job)

        return job, True

    except IntegrityError:
        db.rollback()

        # Another request may have inserted the same key
        # between our initial lookup and database commit.
        existing_job = db.scalar(
            select(Job).where(
                Job.idempotency_key
                == job_data.idempotency_key
            )
        )

        if existing_job:
            same_request = (
                existing_job.team == job_data.team
                and existing_job.gpus == job_data.gpus
                and existing_job.estimated_minutes
                    == job_data.estimated_minutes
                and existing_job.priority == job_data.priority
            )

            if same_request:
                return existing_job, False

            raise IdempotencyConflict(
                "Idempotency key already used with different data"
            )

        raise
