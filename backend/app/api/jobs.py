
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Job
from app.schemas import JobCreate, JobResponse
from app.services.job_service import (
    submit_job,
    IdempotencyConflict,
)
from app.services.scheduler import schedule_jobs

router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.post(
    "",
    response_model=JobResponse,
    status_code=201
)
@router.post(
    "",
    response_model=JobResponse,
    status_code=201
)
def create_job(
    job_data: JobCreate,
    response: Response,
    db: Session = Depends(get_db)
):
    try:
        job, created = submit_job(db, job_data)

        if created:
            schedule_jobs(db)
            db.refresh(job)
        else:
            response.status_code = 200

        return job

    except IdempotencyConflict as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc)
        )


@router.get("", response_model=list[JobResponse])
def list_jobs(
    db: Session = Depends(get_db)
):
    query = (
        select(Job)
        .order_by(Job.submitted_at, Job.id)
    )

    return db.scalars(query).all()


@router.get("/{job_id}", response_model=JobResponse)
def get_job(
    job_id: int,
    db: Session = Depends(get_db)
):
    job = db.get(Job, job_id)

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Job not found"
        )

    return job
