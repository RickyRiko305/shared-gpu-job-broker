
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import Base, get_db
from app.models import SimulationState
from app.services import scheduler
from app.provider.fake_provider import (
    CapacityUnavailable,
    LaunchResult
)


@pytest.fixture
def client():
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False
    )

    Base.metadata.create_all(bind=test_engine)

    with TestingSessionLocal() as db:
        db.add(
            SimulationState(
                id=1,
                current_time=1700000000
            )
        )
        db.commit()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


def sample_job(key="test-job-001"):
    return {
        "team": "vision",
        "gpus": 4,
        "estimated_minutes": 60,
        "priority": "high",
        "idempotency_key": key
    }


def test_submit_job(client):
    response = client.post(
        "/jobs",
        json=sample_job()
    )

    assert response.status_code == 201

    data = response.json()

    assert data["team"] == "vision"
    assert data["gpus"] == 4
    assert data["status"] == "queued"
    assert data["submitted_at"] == 1700000000


def test_duplicate_submission(client):
    first = client.post(
        "/jobs",
        json=sample_job()
    )

    second = client.post(
        "/jobs",
        json=sample_job()
    )

    assert first.status_code == 201
    assert second.status_code == 200

    assert first.json()["id"] == second.json()["id"]


def test_idempotency_key_payload_conflict(client):
    client.post("/jobs", json=sample_job())

    different_job = sample_job()
    different_job["gpus"] = 2

    response = client.post(
        "/jobs",
        json=different_job
    )

    assert response.status_code == 409


@pytest.mark.parametrize("gpus", [0, 3, 5, 16])
def test_invalid_gpu_request(client, gpus):
    job = sample_job()
    job["gpus"] = gpus

    response = client.post("/jobs", json=job)

    assert response.status_code == 422


def test_invalid_priority(client):
    job = sample_job()
    job["priority"] = "urgent"

    response = client.post("/jobs", json=job)

    assert response.status_code == 422


def test_list_jobs(client):
    client.post("/jobs", json=sample_job("job-1"))
    client.post("/jobs", json=sample_job("job-2"))

    response = client.get("/jobs")

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_get_job(client):
    created = client.post(
        "/jobs",
        json=sample_job()
    )

    job_id = created.json()["id"]

    response = client.get(f"/jobs/{job_id}")

    assert response.status_code == 200
    assert response.json()["id"] == job_id


def test_get_nonexistent_job(client):
    response = client.get("/jobs/999")

    assert response.status_code == 404

##############################################

def test_job_launches_node(client):

    response = client.post(
        "/jobs",
        json={
            "team": "vision",
            "gpus": 4,
            "estimated_minutes": 30,
            "priority": "high",
            "idempotency_key": "scheduler-test-001"
        }
    )

    assert response.status_code == 201
    assert response.json()["status"] == "queued"

    nodes = client.get("/nodes")

    assert nodes.status_code == 200
    assert len(nodes.json()) == 1

    node = nodes.json()[0]

    assert node["node_type"] == "gpu-m"
    assert node["team"] == "vision"
    assert node["status"] == "starting"
    assert node["allocated_gpus"] == 4
    assert node["free_gpus"] == 0


def test_different_teams_get_separate_nodes(client):

    client.post(
        "/jobs",
        json={
            "team": "vision",
            "gpus": 4,
            "estimated_minutes": 30,
            "priority": "high",
            "idempotency_key": "vision-001"
        }
    )

    client.post(
        "/jobs",
        json={
            "team": "speech",
            "gpus": 1,
            "estimated_minutes": 20,
            "priority": "normal",
            "idempotency_key": "speech-001"
        }
    )

    nodes = client.get("/nodes").json()

    assert len(nodes) == 2

    teams = {node["team"] for node in nodes}

    assert teams == {"vision", "speech"}


def test_jobs_start_after_node_becomes_ready(client):

    created = client.post(
        "/jobs",
        json={
            "team": "vision",
            "gpus": 1,
            "estimated_minutes": 30,
            "priority": "normal",
            "idempotency_key": "startup-test-001"
        }
    )

    job_id = created.json()["id"]

    assert created.json()["status"] == "queued"

    advance = client.post(
        "/simulation/advance",
        json={"seconds": 600}
    )

    assert advance.status_code == 200

    job = client.get(
        f"/jobs/{job_id}"
    ).json()

    assert job["status"] == "running"
    assert job["started_at"] is not None



def test_job_completes_during_large_simulation_advance(client):

    # Submit a job
    response = client.post(
        "/jobs",
        json={
            "team": "Vision",
            "gpus": 1,
            "estimated_minutes": 5,
            "priority": "normal",
            "idempotency_key": "event-driven-test-001"
        }
    )

    assert response.status_code == 201

    job_id = response.json()["id"]

    # Advance simulation by 30 minutes
    advance_response = client.post(
        "/simulation/advance",
        json={"seconds": 1800}
    )

    assert advance_response.status_code == 200

    current_simulation_time = (
        advance_response.json()["current_time"]
    )

    # Retrieve updated job
    job_response = client.get(f"/jobs/{job_id}")

    assert job_response.status_code == 200

    job = job_response.json()

    # Validate completion
    assert job["status"] == "succeeded"
    assert job["started_at"] is not None
    assert job["completed_at"] is not None

    assert job["started_at"] < job["completed_at"]

    # Job should complete before the final simulation time
    assert job["completed_at"] < current_simulation_time



def test_idle_node_is_terminated_after_timeout(client):

    response = client.post(
        "/jobs",
        json={
            "team": "Vision",
            "gpus": 1,
            "estimated_minutes": 1,
            "priority": "normal",
            "idempotency_key": "idle-termination-001"
        }
    )

    assert response.status_code == 201

    job_id = response.json()["id"]

    # Advance enough time for startup, execution,
    # and the five-minute idle timeout.
    advance_response = client.post(
        "/simulation/advance",
        json={"seconds": 1800}
    )

    assert advance_response.status_code == 200

    job_response = client.get(f"/jobs/{job_id}")
    job = job_response.json()

    assert job["status"] == "succeeded"

    nodes_response = client.get("/nodes")
    nodes = nodes_response.json()

    assert len(nodes) == 1

    node = nodes[0]

    assert node["status"] == "terminated"
    assert node["terminated_at"] is not None
    assert node["last_idle_at"] is not None

    assert (
        node["terminated_at"] - node["last_idle_at"]
        >= 300
    )



def test_idle_node_is_reused_before_timeout(client):

    first_response = client.post(
        "/jobs",
        json={
            "team": "Vision",
            "gpus": 1,
            "estimated_minutes": 1,
            "priority": "normal",
            "idempotency_key": "idle-reuse-001"
        }
    )

    assert first_response.status_code == 201

    first_job_id = first_response.json()["id"]

    # Get initial node information.
    nodes_response = client.get("/nodes")
    first_node = nodes_response.json()[0]

    # Advance to the first job's completion time.
    current_time = client.get(
        "/simulation/time"
    ).json()["current_time"]

    completion_time = (
        first_node["ready_at"] + 60
    )

    seconds_to_advance = completion_time - current_time

    advance_response = client.post(
        "/simulation/advance",
        json={"seconds": seconds_to_advance}
    )

    assert advance_response.status_code == 200

    first_job = client.get(
        f"/jobs/{first_job_id}"
    ).json()

    assert first_job["status"] == "succeeded"

    # Submit another job immediately.
    second_response = client.post(
        "/jobs",
        json={
            "team": "Vision",
            "gpus": 1,
            "estimated_minutes": 2,
            "priority": "normal",
            "idempotency_key": "idle-reuse-002"
        }
    )

    assert second_response.status_code == 201

    second_job = second_response.json()

    # The second job should use the original node.
    assert second_job["node_id"] == first_job["node_id"]

    nodes_response = client.get("/nodes")
    nodes = nodes_response.json()

    assert len(nodes) == 1
    assert nodes[0]["status"] == "ready"
    assert nodes[0]["last_idle_at"] is None


##############################################


def test_empty_cost_summary(client):

    response = client.get("/metrics/cost")

    assert response.status_code == 200

    data = response.json()

    assert data["currency"] == "USD"
    assert data["total_cost"] == 0
    assert data["total_nodes"] == 0
    assert data["team_costs"] == {}
    assert data["node_costs"] == []



def test_team_cost_aggregation(client):

    jobs = [
        {
            "team": "Vision",
            "gpus": 4,
            "estimated_minutes": 20,
            "priority": "normal",
            "idempotency_key": "team-cost-001"
        },
        {
            "team": "Vision",
            "gpus": 1,
            "estimated_minutes": 20,
            "priority": "normal",
            "idempotency_key": "team-cost-002"
        },
        {
            "team": "NLP",
            "gpus": 8,
            "estimated_minutes": 20,
            "priority": "normal",
            "idempotency_key": "team-cost-003"
        }
    ]

    for job in jobs:

        response = client.post(
            "/jobs",
            json=job
        )

        assert response.status_code == 201

    response = client.get("/metrics/cost")

    assert response.status_code == 200

    data = response.json()

    assert data["total_nodes"] == 3

    # Vision owns one gpu-m and one gpu-s.
    assert data["team_costs"]["Vision"] == pytest.approx(
        0.75 + (1.00 / 6),
        abs=0.000001
    )

    # NLP owns one gpu-l.
    assert data["team_costs"]["NLP"] == pytest.approx(
        8.50 / 6,
        abs=0.000001
    )

    expected_total = (
        (4.50 / 6)
        + (1.00 / 6)
        + (8.50 / 6)
    )

    assert data["total_cost"] == pytest.approx(
        expected_total,
        abs=0.000001
    )



def test_historical_cost_remains_unchanged(client):

    response = client.post(
        "/jobs",
        json={
            "team": "Vision",
            "gpus": 4,
            "estimated_minutes": 5,
            "priority": "normal",
            "idempotency_key": "historical-cost-001"
        }
    )

    assert response.status_code == 201

    # Complete the job and terminate its node.
    response = client.post(
        "/simulation/advance",
        json={"seconds": 3600}
    )

    assert response.status_code == 200

    first_summary = client.get(
        "/metrics/cost"
    ).json()

    assert first_summary["total_nodes"] == 1

    assert (
        first_summary["node_costs"][0]["status"]
        == "terminated"
    )

    first_cost = first_summary["total_cost"]

    assert first_cost > 0

    # Advance another hour.
    response = client.post(
        "/simulation/advance",
        json={"seconds": 3600}
    )

    assert response.status_code == 200

    second_summary = client.get(
        "/metrics/cost"
    ).json()

    assert second_summary["total_cost"] == first_cost

    assert (
        second_summary["team_costs"]
        == first_summary["team_costs"]
    )

    assert (
        second_summary["node_costs"]
        == first_summary["node_costs"]
    )



def test_active_node_cost_increases(client):

    response = client.post(
        "/jobs",
        json={
            "team": "Vision",
            "gpus": 4,
            "estimated_minutes": 120,
            "priority": "normal",
            "idempotency_key": "active-cost-001"
        }
    )

    assert response.status_code == 201

    initial_summary = client.get(
        "/metrics/cost"
    ).json()

    assert initial_summary["total_cost"] == 0.75

    response = client.post(
        "/simulation/advance",
        json={"seconds": 1800}
    )

    assert response.status_code == 200

    updated_summary = client.get(
        "/metrics/cost"
    ).json()

    assert updated_summary["total_nodes"] == 1

    assert (
        updated_summary["node_costs"][0]["status"]
        == "ready"
    )

    assert (
        updated_summary["node_costs"][0]["billable_seconds"]
        == 1800
    )

    assert updated_summary["total_cost"] == 2.25

    assert (
        updated_summary["total_cost"]
        > initial_summary["total_cost"]
    )


####################################################



def test_provider_capacity_retry(client, monkeypatch):

    original_launch = scheduler.provider.launch_node

    attempts = []

    def mock_launch_node(
        node_type,
        current_time,
        attempt
    ):

        attempts.append(current_time)

        # Fail the first two attempts.
        if len(attempts) <= 2:
            raise CapacityUnavailable(
                "Temporary capacity shortage"
            )

        return original_launch(
            node_type=node_type,
            current_time=current_time,
            attempt=attempt
        )

    monkeypatch.setattr(
        scheduler.provider,
        "launch_node",
        mock_launch_node
    )

    start_time = client.get(
        "/simulation/time"
    ).json()["current_time"]

    response = client.post(
        "/jobs",
        json={
            "team": "Vision",
            "gpus": 1,
            "estimated_minutes": 10,
            "priority": "normal",
            "idempotency_key": "capacity-retry-001"
        }
    )

    assert response.status_code == 201

    job = response.json()
    job_id = job["id"]

    assert job["status"] == "queued"
    assert job["node_id"] is None
    assert len(attempts) == 1

    # No retry before the 30-second backoff.
    response = client.post(
        "/simulation/advance",
        json={"seconds": 29}
    )

    assert response.status_code == 200
    assert len(attempts) == 1

    # First retry after 30 seconds.
    response = client.post(
        "/simulation/advance",
        json={"seconds": 1}
    )

    assert response.status_code == 200
    assert len(attempts) == 2

    # Second retry after another 60 seconds.
    response = client.post(
        "/simulation/advance",
        json={"seconds": 60}
    )

    assert response.status_code == 200
    assert len(attempts) == 3

    assert attempts == [
        start_time,
        start_time + 30,
        start_time + 90
    ]

    job = client.get(
        f"/jobs/{job_id}"
    ).json()

    assert job["node_id"] is not None
    assert job["status"] == "queued"

    nodes = client.get("/nodes").json()

    assert len(nodes) == 1
    assert nodes[0]["status"] == "starting"

    # Rejected provisioning requests are not billed.
    cost = client.get("/metrics/cost").json()

    assert cost["total_nodes"] == 1

    assert cost["total_cost"] == pytest.approx(
        1.00 / 6,
        abs=0.000001
    )




def test_node_startup_failure_recovery(
    client,
    monkeypatch
):

    original_launch = scheduler.provider.launch_node

    attempts = []

    def mock_launch_node(
        node_type,
        current_time,
        attempt
    ):

        attempts.append(attempt)

        # Force the first node to fail.
        if len(attempts) == 1:

            return LaunchResult(
                provider_node_id=f"fake-node-{attempt:05d}",
                ready_at=None,
                failure_at=current_time + 900
            )

        # Subsequent launches behave normally.
        return original_launch(
            node_type=node_type,
            current_time=current_time,
            attempt=attempt
        )

    monkeypatch.setattr(
        scheduler.provider,
        "launch_node",
        mock_launch_node
    )

    response = client.post(
        "/jobs",
        json={
            "team": "Vision",
            "gpus": 1,
            "estimated_minutes": 5,
            "priority": "normal",
            "idempotency_key": "startup-failure-001"
        }
    )

    assert response.status_code == 201

    job = response.json()

    job_id = job["id"]
    first_node_id = job["node_id"]

    assert first_node_id is not None

    # Provider reports failure after 15 minutes.
    response = client.post(
        "/simulation/advance",
        json={"seconds": 900}
    )

    assert response.status_code == 200

    nodes = client.get("/nodes").json()

    assert len(nodes) == 2

    failed_node = next(
        node for node in nodes
        if node["id"] == first_node_id
    )

    replacement_node = next(
        node for node in nodes
        if node["id"] != first_node_id
    )

    assert failed_node["status"] == "failed"

    assert failed_node["terminated_at"] == (
        failed_node["launched_at"] + 900
    )

    assert replacement_node["status"] == "starting"

    job = client.get(
        f"/jobs/{job_id}"
    ).json()

    assert job["status"] == "queued"

    assert job["node_id"] == replacement_node["id"]

    # Allow the replacement node to start
    # and the job to complete.
    response = client.post(
        "/simulation/advance",
        json={"seconds": 1800}
    )

    assert response.status_code == 200

    job = client.get(
        f"/jobs/{job_id}"
    ).json()

    assert job["status"] == "succeeded"
    assert job["started_at"] is not None
    assert job["completed_at"] is not None

    # Verify the failed node's historical cost.
    summary = client.get("/metrics/cost").json()

    failed_node_cost = next(
        node for node in summary["node_costs"]
        if node["node_id"] == first_node_id
    )

    assert failed_node_cost["billable_seconds"] == 900
    assert failed_node_cost["cost"] == 0.25



def test_maximum_nodes_and_capacity_release(
    client,
    monkeypatch
):

    def mock_launch_node(
        node_type,
        current_time,
        attempt
    ):

        return LaunchResult(
            provider_node_id=f"fake-node-{attempt:05d}",
            ready_at=current_time + 300,
            failure_at=None
        )

    monkeypatch.setattr(
        scheduler.provider,
        "launch_node",
        mock_launch_node
    )

    start_time = client.get(
        "/simulation/time"
    ).json()["current_time"]

    job_ids = []

    # Submit 11 jobs belonging to different teams.
    # Team isolation requires separate nodes.
    for index in range(11):

        response = client.post(
            "/jobs",
            json={
                "team": f"Team-{index}",
                "gpus": 1,
                "estimated_minutes": 1,
                "priority": "normal",
                "idempotency_key": f"max-node-{index}"
            }
        )

        assert response.status_code == 201

        job_ids.append(response.json()["id"])

    nodes = client.get("/nodes").json()

    alive_nodes = [
        node for node in nodes
        if node["status"] in ["starting", "ready"]
    ]

    assert len(alive_nodes) == 10

    waiting_job_id = job_ids[-1]

    waiting_job = client.get(
        f"/jobs/{waiting_job_id}"
    ).json()

    assert waiting_job["status"] == "queued"
    assert waiting_job["node_id"] is None

    # Startup: 300 seconds
    # Execution: 60 seconds
    # Idle timeout: 300 seconds
    # Total: 660 seconds

    response = client.post(
        "/simulation/advance",
        json={"seconds": 659}
    )

    assert response.status_code == 200

    waiting_job = client.get(
        f"/jobs/{waiting_job_id}"
    ).json()

    assert waiting_job["node_id"] is None

    # Nodes reach their idle timeout.
    response = client.post(
        "/simulation/advance",
        json={"seconds": 1}
    )

    assert response.status_code == 200

    waiting_job = client.get(
        f"/jobs/{waiting_job_id}"
    ).json()

    # The scheduler must allocate immediately
    # when capacity becomes available.
    assert waiting_job["node_id"] is not None

    nodes = client.get("/nodes").json()

    alive_nodes = [
        node for node in nodes
        if node["status"] in ["starting", "ready"]
    ]

    terminated_nodes = [
        node for node in nodes
        if node["status"] == "terminated"
    ]

    assert len(nodes) == 11
    assert len(terminated_nodes) == 10
    assert len(alive_nodes) == 1

    replacement_node = alive_nodes[0]

    assert replacement_node["team"] == "Team-10"

    assert replacement_node["launched_at"] == (
        start_time + 660
    )

    assert replacement_node["status"] == "starting"

    # Complete the final job.
    response = client.post(
        "/simulation/advance",
        json={"seconds": 360}
    )

    assert response.status_code == 200

    waiting_job = client.get(
        f"/jobs/{waiting_job_id}"
    ).json()

    assert waiting_job["status"] == "succeeded"


##############################################

def test_empty_performance_summary(client):

    response = client.get("/metrics/summary")

    assert response.status_code == 200

    data = response.json()

    assert data["jobs"]["total"] == 0
    assert data["nodes"]["total"] == 0
    assert data["cost"]["total_cost"] == 0

    assert (
        data["cost"]["cost_per_successful_job"]
        is None
    )

    assert (
        data["gpu_utilization"]["utilization_percentage"]
        == 0
    )

    assert data["teams"] == {}



def test_completed_job_performance_metrics(client):

    response = client.post(
        "/jobs",
        json={
            "team": "Vision",
            "gpus": 1,
            "estimated_minutes": 5,
            "priority": "normal",
            "idempotency_key": "metrics-completed-001"
        }
    )

    assert response.status_code == 201

    job_id = response.json()["id"]

    response = client.post(
        "/simulation/advance",
        json={"seconds": 1800}
    )

    assert response.status_code == 200

    job = client.get(
        f"/jobs/{job_id}"
    ).json()

    node = client.get("/nodes").json()[0]

    response = client.get("/metrics/summary")

    assert response.status_code == 200

    data = response.json()

    assert data["jobs"]["total"] == 1
    assert data["jobs"]["succeeded"] == 1
    assert data["jobs"]["running"] == 0

    assert data["nodes"]["terminated"] == 1

    expected_wait = (
        job["started_at"] - job["submitted_at"]
    )

    expected_turnaround = (
        job["completed_at"] - job["submitted_at"]
    )

    expected_lifetime = (
        node["terminated_at"] - node["launched_at"]
    )

    assert data["queue_wait"][
        "average_seconds"
    ] == expected_wait

    assert data["turnaround"][
        "average_seconds"
    ] == expected_turnaround

    assert data["gpu_utilization"][
        "used_gpu_seconds"
    ] == 300

    assert data["gpu_utilization"][
        "provisioned_gpu_seconds"
    ] == expected_lifetime

    assert data["gpu_utilization"][
        "utilization_percentage"
    ] == pytest.approx(
        round(300 / expected_lifetime * 100, 2)
    )

    assert data["cost"][
        "cost_per_successful_job"
    ] == data["cost"]["total_cost"]



def test_per_team_performance_metrics(client):

    jobs = [
        {
            "team": "Vision",
            "gpus": 4,
            "estimated_minutes": 5,
            "priority": "normal",
            "idempotency_key": "metrics-team-001"
        },
        {
            "team": "NLP",
            "gpus": 1,
            "estimated_minutes": 10,
            "priority": "normal",
            "idempotency_key": "metrics-team-002"
        }
    ]

    for job in jobs:

        response = client.post(
            "/jobs",
            json=job
        )

        assert response.status_code == 201

    response = client.post(
        "/simulation/advance",
        json={"seconds": 3600}
    )

    assert response.status_code == 200

    response = client.get("/metrics/summary")

    assert response.status_code == 200

    data = response.json()

    assert data["jobs"]["succeeded"] == 2

    assert set(data["teams"]) == {
        "Vision",
        "NLP"
    }

    vision = data["teams"]["Vision"]
    nlp = data["teams"]["NLP"]

    assert vision["jobs"]["succeeded"] == 1
    assert nlp["jobs"]["succeeded"] == 1

    # Vision: 4 GPUs * 300 seconds.
    assert vision["gpu_utilization"][
        "used_gpu_seconds"
    ] == 1200

    # NLP: 1 GPU * 600 seconds.
    assert nlp["gpu_utilization"][
        "used_gpu_seconds"
    ] == 600

    assert data["gpu_utilization"][
        "used_gpu_seconds"
    ] == 1800

    assert data["cost"]["total_cost"] == pytest.approx(
        vision["total_cost"] + nlp["total_cost"],
        abs=0.000002
    )

    assert vision["total_cost"] > 0
    assert nlp["total_cost"] > 0
