from collections import Counter
from math import ceil
from statistics import mean, median

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Job, Node
from app.core.clock import get_current_time

from app.services.billing_service import (
    calculate_node_lifetime,
    get_cost_summary
)


TERMINAL_JOB_STATUSES = {
    "succeeded",
    "failed",
    "cancelled"
}


def calculate_percentile(
    values: list[int],
    percentile: float
) -> int | None:

    if not 0 < percentile <= 100:
        raise ValueError(
            "Percentile must be between 0 and 100"
        )

    if not values:
        return None

    sorted_values = sorted(values)

    rank = ceil(
        percentile / 100 * len(sorted_values)
    )

    return sorted_values[rank - 1]

def calculate_wait_statistics(
    jobs: list[Job]
) -> dict:

    wait_times = [
        job.started_at - job.submitted_at
        for job in jobs
        if job.started_at is not None
    ]

    if not wait_times:

        return {
            "sample_count": 0,
            "average_seconds": None,
            "p50_seconds": None,
            "p95_seconds": None,
            "max_seconds": None
        }

    return {
        "sample_count": len(wait_times),

        "average_seconds": round(
            mean(wait_times), 2
        ),

        "p50_seconds": median(wait_times),

        "p95_seconds": calculate_percentile(
            wait_times, 95
        ),

        "max_seconds": max(wait_times)
    }

def calculate_queue_backlog(
    jobs: list[Job],
    current_time: int
) -> dict:

    queued_jobs = [
        job for job in jobs
        if job.status == "queued"
    ]

    waiting_times = [
        max(0, current_time - job.submitted_at)
        for job in queued_jobs
    ]

    return {
        "queued_jobs": len(queued_jobs),

        "unassigned_jobs": sum(
            job.node_id is None
            for job in queued_jobs
        ),

        "reserved_jobs": sum(
            job.node_id is not None
            for job in queued_jobs
        ),

        "average_wait_seconds": (
            round(mean(waiting_times), 2)
            if waiting_times else None
        ),

        "max_wait_seconds": (
            max(waiting_times)
            if waiting_times else None
        )
    }


def calculate_turnaround_statistics(
    jobs: list[Job]
) -> dict:

    turnaround_times = [
        job.completed_at - job.submitted_at
        for job in jobs
        if (
            job.status in TERMINAL_JOB_STATUSES
            and job.completed_at is not None
        )
    ]

    if not turnaround_times:

        return {
            "sample_count": 0,
            "average_seconds": None,
            "p95_seconds": None,
            "max_seconds": None
        }

    return {
        "sample_count": len(turnaround_times),

        "average_seconds": round(
            mean(turnaround_times), 2
        ),

        "p95_seconds": calculate_percentile(
            turnaround_times, 95
        ),

        "max_seconds": max(turnaround_times)
    }

def calculate_gpu_utilization(
    jobs: list[Job],
    nodes: list[Node],
    current_time: int
) -> dict:

    provisioned_gpu_seconds = 0
    used_gpu_seconds = 0

    for node in nodes:

        lifetime = calculate_node_lifetime(
            node,
            current_time
        )

        provisioned_gpu_seconds += (
            node.total_gpus * lifetime
        )

    for job in jobs:

        if job.started_at is None:
            continue

        end_time = (
            job.completed_at
            if job.completed_at is not None
            else current_time
        )

        execution_seconds = max(
            0,
            end_time - job.started_at
        )

        used_gpu_seconds += (
            job.gpus * execution_seconds
        )

    utilization = (
        used_gpu_seconds
        / provisioned_gpu_seconds
        * 100
        if provisioned_gpu_seconds > 0
        else 0
    )

    return {
        "provisioned_gpu_seconds":
            provisioned_gpu_seconds,

        "used_gpu_seconds":
            used_gpu_seconds,

        "unused_gpu_seconds":
            provisioned_gpu_seconds - used_gpu_seconds,

        "utilization_percentage":
            round(utilization, 2)
    }

def calculate_job_statistics(
    jobs: list[Job]
) -> dict:

    counts = Counter(
        job.status for job in jobs
    )

    terminal_jobs = sum(
        counts[status]
        for status in TERMINAL_JOB_STATUSES
    )

    success_rate = (
        counts["succeeded"] / terminal_jobs * 100
        if terminal_jobs > 0
        else None
    )

    return {
        "total": len(jobs),
        "queued": counts["queued"],
        "running": counts["running"],
        "succeeded": counts["succeeded"],
        "failed": counts["failed"],
        "cancelled": counts["cancelled"],
        "terminal": terminal_jobs,

        "success_rate_percentage": (
            round(success_rate, 2)
            if success_rate is not None
            else None
        )
    }

def calculate_throughput(
    jobs: list[Job],
    current_time: int
) -> dict:

    if not jobs:

        return {
            "observation_seconds": 0,
            "completed_jobs_per_hour": 0,
            "successful_jobs_per_hour": 0
        }

    first_submission = min(
        job.submitted_at for job in jobs
    )

    observation_seconds = max(
        0,
        current_time - first_submission
    )

    terminal_jobs = sum(
        job.status in TERMINAL_JOB_STATUSES
        for job in jobs
    )

    successful_jobs = sum(
        job.status == "succeeded"
        for job in jobs
    )

    observation_hours = (
        observation_seconds / 3600
    )

    return {
        "observation_seconds":
            observation_seconds,

        "completed_jobs_per_hour": (
            round(
                terminal_jobs / observation_hours,
                2
            )
            if observation_hours > 0 else 0
        ),

        "successful_jobs_per_hour": (
            round(
                successful_jobs / observation_hours,
                2
            )
            if observation_hours > 0 else 0
        )
    }


def calculate_team_metrics(
    jobs: list[Job],
    nodes: list[Node],
    team_costs: dict,
    current_time: int
) -> dict:

    teams = sorted(
        {job.team for job in jobs}
        | {node.team for node in nodes}
    )

    result = {}

    for team in teams:

        team_jobs = [
            job for job in jobs
            if job.team == team
        ]

        team_nodes = [
            node for node in nodes
            if node.team == team
        ]

        job_statistics = calculate_job_statistics(
            team_jobs
        )

        cost = team_costs.get(team, 0)

        successful_jobs = job_statistics[
            "succeeded"
        ]

        result[team] = {

            "jobs": job_statistics,

            "queue_wait": calculate_wait_statistics(
                team_jobs
            ),

            "queue_backlog": calculate_queue_backlog(
                team_jobs,
                current_time
            ),

            "turnaround":
                calculate_turnaround_statistics(
                    team_jobs
                ),

            "gpu_utilization":
                calculate_gpu_utilization(
                    team_jobs,
                    team_nodes,
                    current_time
                ),

            "total_nodes": len(team_nodes),

            "total_cost": cost,

            "cost_per_successful_job": (
                round(cost / successful_jobs, 6)
                if successful_jobs > 0
                else None
            )
        }

    return result



def get_performance_summary(
    db: Session
) -> dict:

    current_time = get_current_time(db)

    jobs = db.scalars(
        select(Job).order_by(Job.id)
    ).all()

    nodes = db.scalars(
        select(Node).order_by(Node.id)
    ).all()

    job_statistics = calculate_job_statistics(
        jobs
    )

    cost_summary = get_cost_summary(db)

    total_cost = cost_summary["total_cost"]

    successful_jobs = job_statistics["succeeded"]

    node_counts = Counter(
        node.status for node in nodes
    )

    return {

        "current_time": current_time,

        "jobs": job_statistics,

        "nodes": {
            "total": len(nodes),

            "alive": (
                node_counts["starting"]
                + node_counts["ready"]
            ),

            "starting": node_counts["starting"],
            "ready": node_counts["ready"],
            "terminated": node_counts["terminated"],
            "failed": node_counts["failed"]
        },

        "queue_wait": calculate_wait_statistics(
            jobs
        ),

        "queue_backlog": calculate_queue_backlog(
            jobs,
            current_time
        ),

        "turnaround":
            calculate_turnaround_statistics(jobs),

        "throughput": calculate_throughput(
            jobs,
            current_time
        ),

        "gpu_utilization":
            calculate_gpu_utilization(
                jobs,
                nodes,
                current_time
            ),

        "cost": {

            "currency": "USD",

            "total_cost": total_cost,

            "cost_per_successful_job": (
                round(
                    total_cost / successful_jobs,
                    6
                )
                if successful_jobs > 0
                else None
            )
        },

        "teams": calculate_team_metrics(
            jobs,
            nodes,
            cost_summary["team_costs"],
            current_time
        )
    }
