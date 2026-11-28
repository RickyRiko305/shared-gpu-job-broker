from math import ceil

from app.models import Job


def get_job_duration_seconds(job: Job) -> int:

    duration = (
        job.actual_minutes
        if job.actual_minutes is not None
        else job.estimated_minutes
    )

    return max(1, ceil(duration * 60))