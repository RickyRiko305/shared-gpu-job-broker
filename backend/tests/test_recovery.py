import pytest

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Job, Node, SimulationState
from app.schemas import JobCreate

from app.services.job_service import submit_job
from app.services.scheduler import schedule_jobs
from app.services.simulation_service import advance_simulation
from app.services.recovery_service import recover_application_state
from app.services.billing_service import get_cost_summary

from app.provider.fake_provider import CapacityUnavailable
from app.services import scheduler


START_TIME = 1700000000


@pytest.fixture
def database_factory(tmp_path):

    database_path = tmp_path / "recovery_test.db"

    database_url = f"sqlite:///{database_path}"

    def open_database():

        engine = create_engine(
            database_url,
            connect_args={
                "check_same_thread": False
            }
        )

        Base.metadata.create_all(bind=engine)

        SessionFactory = sessionmaker(
            bind=engine,
            autoflush=False,
            expire_on_commit=False
        )

        return engine, SessionFactory

    return open_database


def initialize_test_state(db):

    state = SimulationState(
        id=1,
        current_time=START_TIME,
        provider_attempts=0,
        next_provider_retry_at=0,
        launch_backoff_seconds=30,
        last_scheduled_team=None
    )

    db.add(state)
    db.commit()


def create_test_job(
    db,
    key,
    team="Vision",
    gpus=1,
    estimated_minutes=10
):

    job_data = JobCreate(
        team=team,
        gpus=gpus,
        estimated_minutes=estimated_minutes,
        priority="normal",
        idempotency_key=key
    )

    job, created = submit_job(
        db,
        job_data
    )

    schedule_jobs(db)

    return job


def test_simulation_clock_survives_restart(
    database_factory
):

    engine, SessionFactory = database_factory()

    with SessionFactory() as db:

        initialize_test_state(db)

        advance_simulation(db, 1200)

    engine.dispose()

    # Simulate application restart.
    engine, SessionFactory = database_factory()

    with SessionFactory() as db:

        summary = recover_application_state(db)

        assert summary["current_time"] == (
            START_TIME + 1200
        )

        state = db.get(SimulationState, 1)

        assert state.current_time == (
            START_TIME + 1200
        )

    engine.dispose()


def test_starting_node_survives_restart(
    database_factory
):

    engine, SessionFactory = database_factory()

    with SessionFactory() as db:

        initialize_test_state(db)

        job = create_test_job(
            db,
            key="restart-starting-001"
        )

        job_id = job.id
        node_id = job.node_id

        node = db.get(Node, node_id)

        assert node.status == "starting"
        assert job.status == "queued"

        ready_at = node.ready_at

    engine.dispose()

    # Simulate application restart.
    engine, SessionFactory = database_factory()

    with SessionFactory() as db:

        recover_application_state(db)

        job = db.get(Job, job_id)
        node = db.get(Node, node_id)

        assert job.status == "queued"
        assert job.node_id == node_id

        assert node.status == "starting"
        assert node.ready_at == ready_at

        advance_simulation(
            db,
            ready_at - START_TIME
        )

        db.refresh(job)
        db.refresh(node)

        assert node.status == "ready"
        assert job.status == "running"
        assert job.started_at == ready_at

        nodes = db.scalars(select(Node)).all()

        # Recovery must not launch a duplicate node.
        assert len(nodes) == 1

    engine.dispose()



def test_running_job_survives_restart(
    database_factory
):

    engine, SessionFactory = database_factory()

    with SessionFactory() as db:

        initialize_test_state(db)

        job = create_test_job(
            db,
            key="restart-running-001",
            estimated_minutes=10
        )

        job_id = job.id
        node_id = job.node_id

        advance_simulation(db, 600)

        db.refresh(job)

        assert job.status == "running"

        started_at = job.started_at

        expected_completion = (
            started_at + 600
        )

    engine.dispose()

    # Simulate application restart.
    engine, SessionFactory = database_factory()

    with SessionFactory() as db:

        summary = recover_application_state(db)

        assert summary["running_jobs"] == 1

        job = db.get(Job, job_id)

        assert job.status == "running"
        assert job.node_id == node_id
        assert job.started_at == started_at

        state = db.get(SimulationState, 1)

        remaining_seconds = (
            expected_completion - state.current_time
        )

        advance_simulation(
            db,
            remaining_seconds
        )

        db.refresh(job)

        assert job.status == "succeeded"

        assert job.completed_at == (
            expected_completion
        )

        nodes = db.scalars(select(Node)).all()

        assert len(nodes) == 1

    engine.dispose()



def test_billing_survives_restart(
    database_factory
):

    engine, SessionFactory = database_factory()

    with SessionFactory() as db:

        initialize_test_state(db)

        create_test_job(
            db,
            key="restart-billing-001",
            gpus=4,
            estimated_minutes=5
        )

        advance_simulation(db, 3600)

        cost_before = get_cost_summary(db)

        assert cost_before["total_cost"] > 0

        assert (
            cost_before["node_costs"][0]["status"]
            == "terminated"
        )

    engine.dispose()

    # Simulate application restart.
    engine, SessionFactory = database_factory()

    with SessionFactory() as db:

        recover_application_state(db)

        cost_after = get_cost_summary(db)

        assert cost_after == cost_before

        advance_simulation(db, 3600)

        final_cost = get_cost_summary(db)

        assert (
            final_cost["total_cost"]
            == cost_before["total_cost"]
        )

        assert (
            final_cost["team_costs"]
            == cost_before["team_costs"]
        )

    engine.dispose()



def test_provider_backoff_survives_restart(
    database_factory,
    monkeypatch
):

    original_launch = scheduler.provider.launch_node

    attempts = []

    def mock_launch_node(
        node_type,
        current_time,
        attempt
    ):

        attempts.append(current_time)

        if len(attempts) == 1:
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

    engine, SessionFactory = database_factory()

    with SessionFactory() as db:

        initialize_test_state(db)

        job = create_test_job(
            db,
            key="restart-backoff-001"
        )

        job_id = job.id

        assert job.node_id is None
        assert len(attempts) == 1

        state = db.get(SimulationState, 1)

        assert state.provider_attempts == 1

        assert state.next_provider_retry_at == (
            START_TIME + 30
        )

        assert state.launch_backoff_seconds == 60

    engine.dispose()

    # Simulate application restart.
    engine, SessionFactory = database_factory()

    with SessionFactory() as db:

        recover_application_state(db)

        # Restart must not bypass provider backoff.
        assert len(attempts) == 1

        state = db.get(SimulationState, 1)

        assert state.provider_attempts == 1

        assert state.next_provider_retry_at == (
            START_TIME + 30
        )

        assert state.launch_backoff_seconds == 60

        advance_simulation(db, 29)

        assert len(attempts) == 1

        advance_simulation(db, 1)

        assert len(attempts) == 2

        job = db.get(Job, job_id)

        assert job.node_id is not None

        state = db.get(SimulationState, 1)

        assert state.provider_attempts == 2
        assert state.next_provider_retry_at == 0
        assert state.launch_backoff_seconds == 30

    engine.dispose()



def test_idempotency_survives_restart(
    database_factory
):

    engine, SessionFactory = database_factory()

    job_data = JobCreate(
        team="Vision",
        gpus=1,
        estimated_minutes=10,
        priority="normal",
        idempotency_key="restart-idempotency-001"
    )

    with SessionFactory() as db:

        initialize_test_state(db)

        job, created = submit_job(
            db,
            job_data
        )

        assert created is True

        job_id = job.id

        schedule_jobs(db)

    engine.dispose()

    # Simulate application restart.
    engine, SessionFactory = database_factory()

    with SessionFactory() as db:

        recover_application_state(db)

        job, created = submit_job(
            db,
            job_data
        )

        assert created is False
        assert job.id == job_id

        jobs = db.scalars(select(Job)).all()
        nodes = db.scalars(select(Node)).all()

        assert len(jobs) == 1
        assert len(nodes) == 1

    engine.dispose()
