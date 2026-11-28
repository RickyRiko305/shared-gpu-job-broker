import pytest

from app.models import Job, Node

from app.services.metrics_service import (
    calculate_percentile,
    calculate_wait_statistics,
    calculate_queue_backlog,
    calculate_turnaround_statistics,
    calculate_gpu_utilization,
    calculate_job_statistics,
    calculate_throughput
)


@pytest.mark.parametrize(
    "values, percentile, expected",
    [
        ([], 95, None),
        ([100], 95, 100),
        ([10, 20, 30, 40, 50], 50, 30),
        ([10, 20, 30, 40, 50], 95, 50),
        (list(range(1, 101)), 95, 95),
        ([30, 10, 20], 100, 30)
    ]
)
def test_calculate_percentile(
    values,
    percentile,
    expected
):

    assert calculate_percentile(
        values,
        percentile
    ) == expected


def test_queue_wait_statistics():

    jobs = [
        Job(
            submitted_at=1000,
            started_at=1100
        ),
        Job(
            submitted_at=1000,
            started_at=1200
        ),
        Job(
            submitted_at=1000,
            started_at=1300
        ),
        Job(
            submitted_at=1000,
            started_at=None
        )
    ]

    result = calculate_wait_statistics(jobs)

    assert result["sample_count"] == 3
    assert result["average_seconds"] == 200
    assert result["p50_seconds"] == 200
    assert result["p95_seconds"] == 300
    assert result["max_seconds"] == 300

def test_empty_queue_wait_statistics():

    result = calculate_wait_statistics([])

    assert result["sample_count"] == 0
    assert result["average_seconds"] is None
    assert result["p95_seconds"] is None


def test_queue_backlog_statistics():

    jobs = [
        Job(
            status="queued",
            submitted_at=1000,
            node_id=None
        ),
        Job(
            status="queued",
            submitted_at=1100,
            node_id=1
        ),
        Job(
            status="running",
            submitted_at=1000,
            node_id=2
        )
    ]

    result = calculate_queue_backlog(
        jobs,
        current_time=1300
    )

    assert result["queued_jobs"] == 2
    assert result["unassigned_jobs"] == 1
    assert result["reserved_jobs"] == 1
    assert result["average_wait_seconds"] == 250
    assert result["max_wait_seconds"] == 300


def test_turnaround_statistics():

    jobs = [
        Job(
            status="succeeded",
            submitted_at=1000,
            completed_at=1600
        ),
        Job(
            status="failed",
            submitted_at=1000,
            completed_at=1900
        ),
        Job(
            status="running",
            submitted_at=1000,
            completed_at=None
        )
    ]

    result = calculate_turnaround_statistics(
        jobs
    )

    assert result["sample_count"] == 2
    assert result["average_seconds"] == 750
    assert result["p95_seconds"] == 900
    assert result["max_seconds"] == 900



def test_gpu_utilization():

    nodes = [
        Node(
            id=1,
            node_type="gpu-m",
            total_gpus=4,
            launched_at=1000,
            terminated_at=2800,
            status="terminated"
        )
    ]

    jobs = [
        Job(
            node_id=1,
            gpus=2,
            status="succeeded",
            started_at=1300,
            completed_at=2500
        )
    ]

    result = calculate_gpu_utilization(
        jobs,
        nodes,
        current_time=2800
    )

    assert result[
        "provisioned_gpu_seconds"
    ] == 7200

    assert result[
        "used_gpu_seconds"
    ] == 2400

    assert result[
        "unused_gpu_seconds"
    ] == 4800

    assert result[
        "utilization_percentage"
    ] == pytest.approx(33.33)


def test_running_job_gpu_utilization():

    nodes = [
        Node(
            id=1,
            node_type="gpu-m",
            total_gpus=4,
            launched_at=1000,
            status="ready"
        )
    ]

    jobs = [
        Job(
            node_id=1,
            gpus=4,
            status="running",
            started_at=1300,
            completed_at=None
        )
    ]

    result = calculate_gpu_utilization(
        jobs,
        nodes,
        current_time=1600
    )

    assert result["provisioned_gpu_seconds"] == 2400
    assert result["used_gpu_seconds"] == 1200
    assert result["utilization_percentage"] == 50

def test_empty_gpu_utilization():

    result = calculate_gpu_utilization(
        [],
        [],
        current_time=1000
    )

    assert result["provisioned_gpu_seconds"] == 0
    assert result["used_gpu_seconds"] == 0
    assert result["utilization_percentage"] == 0


def test_job_statistics():

    jobs = [
        Job(status="queued"),
        Job(status="running"),
        Job(status="succeeded"),
        Job(status="succeeded"),
        Job(status="failed"),
        Job(status="cancelled")
    ]

    result = calculate_job_statistics(jobs)

    assert result["total"] == 6
    assert result["queued"] == 1
    assert result["running"] == 1
    assert result["succeeded"] == 2
    assert result["failed"] == 1
    assert result["cancelled"] == 1
    assert result["terminal"] == 4
    assert result["success_rate_percentage"] == 50


def test_throughput():

    jobs = [
        Job(
            status="succeeded",
            submitted_at=1000
        ),
        Job(
            status="succeeded",
            submitted_at=1200
        ),
        Job(
            status="failed",
            submitted_at=1400
        )
    ]

    result = calculate_throughput(
        jobs,
        current_time=4600
    )

    assert result["observation_seconds"] == 3600
    assert result["completed_jobs_per_hour"] == 3
    assert result["successful_jobs_per_hour"] == 2